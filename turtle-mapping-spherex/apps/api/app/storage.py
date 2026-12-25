"""Private dataset storage with filesystem fallback or S3-compatible object storage."""
from __future__ import annotations

import os
from pathlib import Path


def put_file(local_path: Path, key: str) -> str:
    """Store a file without silently creating buckets or masking permission errors.

    Bucket provisioning belongs to deployment setup (for example, object-store-init in
    Compose). Upload failures should surface to the caller instead of being
    converted into an attempted bucket-creation operation.
    """
    endpoint = os.getenv("S3_ENDPOINT_URL")
    bucket = os.getenv("S3_BUCKET", "turtle-private")
    if not endpoint:
        return str(local_path)

    import boto3
    from botocore.config import Config

    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=os.getenv("S3_ACCESS_KEY"),
        aws_secret_access_key=os.getenv("S3_SECRET_KEY"),
        region_name=os.getenv("S3_REGION", "us-east-1"),
        config=Config(s3={"addressing_style": "path"}),
    )
    extra_args = {"ServerSideEncryption": "AES256"} if "amazonaws.com" in endpoint else {}
    client.upload_file(str(local_path), bucket, key, ExtraArgs=extra_args)
    return f"s3://{bucket}/{key}"


def delete_file(reference: str) -> None:
    """Delete an object-storage upload when its database record was not committed."""
    if not reference.startswith("s3://"):
        Path(reference).unlink(missing_ok=True)
        return

    import boto3
    from botocore.config import Config

    _, rest = reference.split("s3://", 1)
    bucket, key = rest.split("/", 1)
    client = boto3.client(
        "s3",
        endpoint_url=os.getenv("S3_ENDPOINT_URL"),
        aws_access_key_id=os.getenv("S3_ACCESS_KEY"),
        aws_secret_access_key=os.getenv("S3_SECRET_KEY"),
        region_name=os.getenv("S3_REGION", "us-east-1"),
        config=Config(s3={"addressing_style": "path"}),
    )
    client.delete_object(Bucket=bucket, Key=key)


def read_file(reference: str) -> bytes:
    if reference.startswith("s3://"):
        import boto3
        from botocore.config import Config

        _, rest = reference.split("s3://", 1)
        bucket, key = rest.split("/", 1)
        client = boto3.client(
            "s3",
            endpoint_url=os.getenv("S3_ENDPOINT_URL"),
            aws_access_key_id=os.getenv("S3_ACCESS_KEY"),
            aws_secret_access_key=os.getenv("S3_SECRET_KEY"),
            region_name=os.getenv("S3_REGION", "us-east-1"),
            config=Config(s3={"addressing_style": "path"}),
        )
        return client.get_object(Bucket=bucket, Key=key)["Body"].read()
    return Path(reference).read_bytes()
