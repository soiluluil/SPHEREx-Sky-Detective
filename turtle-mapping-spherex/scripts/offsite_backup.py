#!/usr/bin/env python3
"""Create an encrypted application backup and verify its upload to S3-compatible off-site storage.

Run on the application host (or a runner with access to its database and data volume).
The destination bucket must be separate from the application's primary object store.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import boto3
from botocore.config import Config


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(f"Required environment variable is missing: {name}")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--age-recipient", default=os.getenv("BACKUP_AGE_RECIPIENT"))
    args = parser.parse_args()

    endpoint = required("BACKUP_S3_ENDPOINT_URL")
    bucket = required("BACKUP_S3_BUCKET")
    access_key = required("BACKUP_S3_ACCESS_KEY")
    secret_key = required("BACKUP_S3_SECRET_KEY")
    recipient = (args.age_recipient or "").strip()
    if not recipient:
        raise SystemExit("Provide BACKUP_AGE_RECIPIENT (age public recipient); plaintext off-site backups are refused.")

    args.output.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable, str(Path(__file__).with_name("backup.py")),
        "--output", str(args.output.resolve()), "--age-recipient", recipient,
    ]
    subprocess.run(command, check=True)

    archives = sorted(args.output.glob("turtle-backup-*.tar.gz.age"), key=lambda p: p.stat().st_mtime)
    if not archives:
        raise SystemExit("Encrypted backup archive was not produced.")
    archive = archives[-1]
    digest = sha256(archive)
    key = f"turtle-mapping/{datetime.now(timezone.utc):%Y/%m/%d}/{archive.name}"

    client = boto3.client(
        "s3", endpoint_url=endpoint, aws_access_key_id=access_key,
        aws_secret_access_key=secret_key, region_name=os.getenv("BACKUP_S3_REGION", "auto"),
        config=Config(s3={"addressing_style": "path"}),
    )
    client.upload_file(
        str(archive), bucket, key,
        ExtraArgs={"ContentType": "application/octet-stream", "Metadata": {"sha256": digest, "encrypted": "age"}},
    )
    head = client.head_object(Bucket=bucket, Key=key)
    if head.get("ContentLength") != archive.stat().st_size:
        raise RuntimeError("Remote backup size does not match local encrypted archive.")
    if head.get("Metadata", {}).get("sha256") != digest or head.get("Metadata", {}).get("encrypted") != "age":
        raise RuntimeError("Remote backup metadata verification failed.")

    # Verify the stored bytes themselves; object metadata alone is not an integrity check.
    with tempfile.TemporaryDirectory(prefix="spherex-offsite-verify-") as temp_dir:
        downloaded = Path(temp_dir) / archive.name
        client.download_file(bucket, key, str(downloaded))
        remote_digest = sha256(downloaded)
        if downloaded.stat().st_size != archive.stat().st_size or remote_digest != digest:
            raise RuntimeError("Downloaded remote backup does not match the local encrypted archive.")

    print(f"Encrypted off-site backup uploaded and read-back verified: s3://{bucket}/{key}")
    print(f"Size: {archive.stat().st_size} bytes; SHA-256: {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
