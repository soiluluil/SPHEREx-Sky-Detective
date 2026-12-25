"""Create a dated PostgreSQL plus local-data backup with integrity metadata."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import tarfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _encrypt_with_age(archive: Path, recipient: str) -> Path:
    """Encrypt an archive with age; remove plaintext only after verified output exists."""
    if not recipient.strip():
        raise ValueError("An age recipient is required for encrypted backups.")
    executable = shutil.which("age")
    if not executable:
        raise RuntimeError("The age CLI is required for --age-recipient. Install age and retry.")
    encrypted = archive.with_name(archive.name + ".age")
    try:
        subprocess.run(
            [executable, "--encrypt", "--recipient", recipient, "--output", str(encrypted), str(archive)],
            check=True,
        )
        if not encrypted.is_file() or encrypted.stat().st_size == 0:
            raise RuntimeError("age did not produce a non-empty encrypted archive.")
        archive.unlink()
        return encrypted
    except Exception:
        encrypted.unlink(missing_ok=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--age-recipient",
        help="Encrypt the completed archive to this age public recipient; plaintext archive is deleted after successful encryption.",
    )
    args = parser.parse_args()

    root = Path(os.getenv("TURTLE_DATA_DIR", Path(__file__).resolve().parents[1] / "apps" / "api" / "data"))
    target = args.output.expanduser().resolve()
    target.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    stage = target / f"turtle-backup-{stamp}"
    stage.mkdir(mode=0o700)

    try:
        url = os.getenv("DATABASE_URL", "")
        if url.startswith(("postgres://", "postgresql://")):
            parsed = urlsplit(url)
            env = os.environ.copy()
            env.update({
                "PGHOST": parsed.hostname or "localhost",
                "PGPORT": str(parsed.port or 5432),
                "PGUSER": parsed.username or "",
                "PGDATABASE": parsed.path.lstrip("/"),
                "PGPASSWORD": parsed.password or "",
            })
            subprocess.run(
                ["pg_dump", "--format=custom", "--file", str(stage / "postgres.dump")],
                env=env,
                check=True,
            )

        for name in ("admin.sqlite3", "jobs.sqlite3", "public.sqlite3"):
            source = root / name
            if source.exists():
                destination = stage / name
                with sqlite3.connect(source) as source_db, sqlite3.connect(destination) as destination_db:
                    source_db.backup(destination_db)

        uploads = root / "uploads"
        if uploads.exists():
            shutil.copytree(uploads, stage / "uploads", dirs_exist_ok=True)

        s3_endpoint = os.getenv("S3_ENDPOINT_URL")
        s3_bucket = os.getenv("S3_BUCKET", "turtle-private")
        s3_object_count = 0
        if s3_endpoint:
            import boto3
            from botocore.config import Config

            client = boto3.client(
                "s3",
                endpoint_url=s3_endpoint,
                aws_access_key_id=os.getenv("S3_ACCESS_KEY"),
                aws_secret_access_key=os.getenv("S3_SECRET_KEY"),
                region_name=os.getenv("S3_REGION", "us-east-1"),
                config=Config(s3={"addressing_style": "path"}),
            )
            object_root = stage / "object-storage"
            paginator = client.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=s3_bucket):
                for item in page.get("Contents", []):
                    key = item["Key"]
                    relative = PurePosixPath(key)
                    if relative.is_absolute() or ".." in relative.parts:
                        raise ValueError(f"Unsafe object-storage key cannot be backed up: {key!r}")
                    destination = object_root.joinpath(*relative.parts)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    client.download_file(s3_bucket, key, str(destination))
                    s3_object_count += 1

        manifest = {
            "schema_version": 1,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "object_storage": {
                "configured": bool(s3_endpoint),
                "bucket": s3_bucket if s3_endpoint else None,
                "object_count": s3_object_count,
            },
            "files": [
                {
                    "path": path.relative_to(stage).as_posix(),
                    "size_bytes": path.stat().st_size,
                    "sha256": _sha256(path),
                }
                for path in sorted(stage.rglob("*"))
                if path.is_file()
            ],
        }
        (stage / "manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n",
            encoding="utf-8",
        )

        archive = target / f"turtle-backup-{stamp}.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(stage, arcname=stage.name)
        if args.age_recipient:
            archive = _encrypt_with_age(archive, args.age_recipient)
        checksum = _sha256(archive)
        checksum_file = archive.with_suffix(archive.suffix + ".sha256")
        checksum_file.write_text(f"{checksum}  {archive.name}\n", encoding="ascii")
        print(f"Backup written: {archive}")
        print(f"Encrypted: {'yes (age)' if archive.suffix == '.age' else 'no'}")
        print(f"SHA-256: {checksum}")
        print(f"Checksum written: {checksum_file}")
    finally:
        shutil.rmtree(stage, ignore_errors=True)


if __name__ == "__main__":
    main()
