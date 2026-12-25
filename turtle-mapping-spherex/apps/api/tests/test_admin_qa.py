from datetime import datetime, timedelta, timezone
from pathlib import Path
import json
import io

import numpy as np
from astropy.io import fits
from fastapi.testclient import TestClient

from app import main, admin, storage


def seed_admin(monkeypatch, tmp_path, permissions):
    data_dir = tmp_path / "admin-data"
    monkeypatch.setattr(admin, "DATA_DIR", data_dir)
    monkeypatch.setattr(admin, "UPLOAD_DIR", data_dir / "uploads")
    monkeypatch.setattr(admin, "DB_PATH", data_dir / "admin.sqlite3")
    monkeypatch.setenv("AUTH_REQUIRE_MFA", "false")
    monkeypatch.delenv("CLAMAV_HOST", raising=False)
    admin._initialize()
    with admin._connect() as db:
        db.execute(
            "INSERT INTO admins(email,password_hash,permissions,active,created_at) VALUES(?,?,?,?,?)",
            ("qa@example.test", "test-hash", json.dumps(permissions), 1, admin._now()),
        )
    token = "qa-session-token"
    expires = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    with admin._connect() as db:
        db.execute(
            "INSERT INTO sessions(token_hash,identity,role,expires_at) VALUES(?,?,?,?)",
            (admin._session_hash(token), "qa@example.test", "admin", expires),
        )
    client = TestClient(main.app)
    client.cookies.set(admin.SESSION_COOKIE, token)
    return client


def test_admin_permissions_enforced_for_each_dataset_scope(monkeypatch, tmp_path):
    client = seed_admin(monkeypatch, tmp_path, ["dashboard:view"])
    assert client.get("/api/v1/admin/overview").status_code == 200
    assert client.get("/api/v1/admin/datasets").status_code == 403


def test_expired_admin_session_is_rejected(monkeypatch, tmp_path):
    client = seed_admin(monkeypatch, tmp_path, ["dashboard:view"])
    with admin._connect() as db:
        db.execute(
            "UPDATE sessions SET expires_at=? WHERE identity=?",
            ((datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(), "qa@example.test"),
        )
    assert client.get("/api/v1/admin/overview").status_code == 401


def test_admin_login_rejects_cross_origin_request(monkeypatch, tmp_path):
    seed_admin(monkeypatch, tmp_path, ["dashboard:view"])
    response = TestClient(main.app).post(
        "/api/v1/admin/login",
        headers={"origin": "https://attacker.invalid"},
        json={"email": "qa@example.test", "password": "not-a-password"},
    )
    assert response.status_code == 403


def test_fits_upload_stays_quarantined_until_explicit_publish(monkeypatch, tmp_path):
    client = seed_admin(
        monkeypatch, tmp_path,
        ["dashboard:view", "datasets:view", "datasets:upload", "datasets:publish"],
    )
    monkeypatch.setattr(admin, "_scan_file", lambda path: {"status": "clean", "scanner": "test-fixture"})
    monkeypatch.setattr(admin, "put_file", lambda path, key: str(path))

    hdu = fits.PrimaryHDU(np.ones((8, 8), dtype=np.float32))
    hdu.header["CTYPE1"] = "RA---TAN"
    hdu.header["CTYPE2"] = "DEC--TAN"
    hdu.header["CRVAL1"] = 10.0
    hdu.header["CRVAL2"] = 20.0
    import io
    stream = io.BytesIO()
    hdu.writeto(stream)

    uploaded = client.post(
        "/api/v1/admin/datasets?filename=qa-fixture.fits&metadata=%7B%22ra%22%3A10%2C%22dec%22%3A20%7D",
        content=stream.getvalue(),
        headers={"content-type": "application/fits"},
    )
    assert uploaded.status_code == 200, uploaded.text
    dataset_id = uploaded.json()["dataset_id"]
    assert uploaded.json()["status"] == "pending_review"
    assert admin.published_datasets() == []

    published = client.patch(
        f"/api/v1/admin/datasets/{dataset_id}",
        json={"status": "published"},
    )
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "published"
    public_rows = admin.published_datasets()
    assert len(public_rows) == 1
    assert public_rows[0]["dataset_id"] == dataset_id
    assert public_rows[0]["ra_deg"] == 10.0
    assert public_rows[0]["dec_deg"] == 20.0


def test_object_storage_dataset_upload_publish_archive_and_read_lifecycle(monkeypatch, tmp_path):
    client = seed_admin(
        monkeypatch, tmp_path,
        ["dashboard:view", "datasets:view", "datasets:upload", "datasets:publish", "datasets:archive"],
    )
    objects = {}

    class FakeBody:
        def __init__(self, payload):
            self.payload = payload
        def read(self):
            return self.payload

    class FakeS3:
        def upload_file(self, filename, bucket, key, ExtraArgs=None):
            objects[(bucket, key)] = Path(filename).read_bytes()
        def get_object(self, Bucket, Key):
            return {"Body": FakeBody(objects[(Bucket, Key)])}
        def delete_object(self, Bucket, Key):
            objects.pop((Bucket, Key), None)

    fake_s3 = FakeS3()
    import boto3
    monkeypatch.setattr(boto3, "client", lambda *args, **kwargs: fake_s3)
    monkeypatch.setenv("S3_ENDPOINT_URL", "http://object-store.invalid:9000")
    monkeypatch.setenv("S3_BUCKET", "private-test")
    monkeypatch.setenv("S3_ACCESS_KEY", "test-access")
    monkeypatch.setenv("S3_SECRET_KEY", "test-secret")
    monkeypatch.setattr(admin, "_scan_file", lambda path: {"status": "clean", "scanner": "test-fixture"})

    hdu = fits.PrimaryHDU(np.ones((8, 8), dtype=np.float32))
    hdu.header["CTYPE1"] = "RA---TAN"
    hdu.header["CTYPE2"] = "DEC--TAN"
    hdu.header["CRVAL1"] = 10.0
    hdu.header["CRVAL2"] = 20.0
    stream = io.BytesIO()
    hdu.writeto(stream)
    payload = stream.getvalue()

    uploaded = client.post(
        "/api/v1/admin/datasets?filename=object-store-fixture.fits&metadata=%7B%22ra%22%3A10%2C%22dec%22%3A20%7D",
        content=payload,
        headers={"content-type": "application/fits"},
    )
    assert uploaded.status_code == 200, uploaded.text
    dataset_id = uploaded.json()["dataset_id"]
    with admin._connect() as db:
        row = db.execute("SELECT stored_path,status FROM datasets WHERE id=?", (dataset_id,)).fetchone()
    reference = row["stored_path"]
    assert reference.startswith("s3://private-test/uploads/")
    assert row["status"] == "pending_review"
    assert len(objects) == 1
    assert storage.read_file(reference) == payload
    assert not (admin.UPLOAD_DIR / f"{dataset_id}.fits").exists()

    published = client.patch(f"/api/v1/admin/datasets/{dataset_id}", json={"status": "published"})
    assert published.status_code == 200, published.text
    assert admin.public_dataset(dataset_id)["stored_path"] == reference
    assert storage.read_file(reference) == payload

    archived = client.patch(f"/api/v1/admin/datasets/{dataset_id}", json={"status": "archived"})
    assert archived.status_code == 200, archived.text
    assert len(objects) == 1, "Archiving must preserve the private object for audit/recovery."

    storage.delete_file(reference)
    assert objects == {}
