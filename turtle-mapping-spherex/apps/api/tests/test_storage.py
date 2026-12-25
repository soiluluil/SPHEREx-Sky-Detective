import asyncio
import sys
import types
from unittest.mock import Mock

import pytest

from app import storage
from app.main import health


def test_filesystem_storage_round_trip_without_s3(monkeypatch, tmp_path):
    monkeypatch.delenv("S3_ENDPOINT_URL", raising=False)
    source = tmp_path / "source.fits"
    source.write_bytes(b"fits-data")

    reference = storage.put_file(source, "uploads/test/source.fits")

    assert reference == str(source)
    assert storage.read_file(reference) == b"fits-data"
    storage.delete_file(reference)
    assert not source.exists()


def test_s3_storage_upload_read_and_delete(monkeypatch, tmp_path):
    client = Mock()
    client.get_object.return_value = {"Body": types.SimpleNamespace(read=lambda: b"remote-data")}
    boto3 = types.SimpleNamespace(client=Mock(return_value=client))
    monkeypatch.setitem(sys.modules, "boto3", boto3)
    monkeypatch.setenv("S3_ENDPOINT_URL", "http://minio:9000")
    monkeypatch.setenv("S3_BUCKET", "private-test")
    source = tmp_path / "source.fits"
    source.write_bytes(b"fits-data")

    reference = storage.put_file(source, "uploads/test/source.fits")

    assert reference == "s3://private-test/uploads/test/source.fits"
    for call in boto3.client.call_args_list:
        assert call.kwargs["config"].s3["addressing_style"] == "path"
    client.upload_file.assert_called_once_with(str(source), "private-test", "uploads/test/source.fits", ExtraArgs={})
    assert storage.read_file(reference) == b"remote-data"
    storage.delete_file(reference)
    client.delete_object.assert_called_once_with(Bucket="private-test", Key="uploads/test/source.fits")


def test_s3_permission_errors_are_not_hidden_or_converted_to_bucket_creation(monkeypatch, tmp_path):
    client = Mock()
    client.upload_file.side_effect = PermissionError("access denied")
    boto3 = types.SimpleNamespace(client=Mock(return_value=client))
    monkeypatch.setitem(sys.modules, "boto3", boto3)
    monkeypatch.setenv("S3_ENDPOINT_URL", "http://minio:9000")
    source = tmp_path / "source.fits"
    source.write_bytes(b"fits-data")

    with pytest.raises(PermissionError, match="access denied"):
        storage.put_file(source, "uploads/test/source.fits")

    client.create_bucket.assert_not_called()


def test_health_check_uses_path_style_for_s3(monkeypatch):
    client = Mock()
    boto3 = types.SimpleNamespace(client=Mock(return_value=client))
    monkeypatch.setitem(sys.modules, "boto3", boto3)
    monkeypatch.setenv("S3_ENDPOINT_URL", "http://rustfs:9000")
    monkeypatch.setenv("S3_BUCKET", "private-test")
    monkeypatch.setenv("S3_ACCESS_KEY", "rustfs-user")
    monkeypatch.setenv("S3_SECRET_KEY", "rustfs-secret")

    result = asyncio.run(health())

    assert result["checks"]["object_storage"] == "ok"
    assert boto3.client.call_args.kwargs["config"].s3["addressing_style"] == "path"
