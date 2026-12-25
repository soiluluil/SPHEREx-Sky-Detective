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
from pathlib import Path
from urllib.parse import urlsplit


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    root = Path(os.getenv("TURTLE_DATA_DIR", Path(__file__).resolve().parents[1] / "apps" / "api" / "data"))
    target = args.output.expanduser().resolve()
    target.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    stage = target / f"turtle-backup-{stamp}"
    stage.mkdir()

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

        manifest = {
            "schema_version": 1,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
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
        checksum = _sha256(archive)
        checksum_file = archive.with_suffix(archive.suffix + ".sha256")
        checksum_file.write_text(f"{checksum}  {archive.name}\n", encoding="ascii")
        print(f"Backup written: {archive}")
        print(f"SHA-256: {checksum}")
        print(f"Checksum written: {checksum_file}")
    finally:
        shutil.rmtree(stage, ignore_errors=True)


if __name__ == "__main__":
    main()
