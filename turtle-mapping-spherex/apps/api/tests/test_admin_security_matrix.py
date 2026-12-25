import pytest
from datetime import datetime, timedelta, timezone
import json

import pyotp
from fastapi.testclient import TestClient

from app import main, admin


def seed_session(monkeypatch, tmp_path, *, role="admin", permissions=None, require_mfa=True):
    data_dir = tmp_path / "security-matrix"
    monkeypatch.setattr(admin, "DATA_DIR", data_dir)
    monkeypatch.setattr(admin, "UPLOAD_DIR", data_dir / "uploads")
    monkeypatch.setattr(admin, "DB_PATH", data_dir / "admin.sqlite3")
    monkeypatch.setenv("AUTH_REQUIRE_MFA", "true" if require_mfa else "false")
    monkeypatch.delenv("CLAMAV_HOST", raising=False)
    monkeypatch.delenv("SUPERADMIN_TOTP_SECRET", raising=False)
    monkeypatch.setenv("SUPERADMIN_USERNAME", "root@example.test")
    admin._initialize()

    identity = "root@example.test" if role == "superadmin" else "qa@example.test"
    if role in {"admin", "mfa_enroll"}:
        with admin._connect() as db:
            db.execute(
                "INSERT INTO admins(email,password_hash,permissions,active,created_at) VALUES(?,?,?,?,?)",
                (identity, "test-hash", json.dumps(permissions or []), 1, admin._now()),
            )

    token = "security-matrix-session"
    expires = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    with admin._connect() as db:
        db.execute(
            "INSERT INTO sessions(token_hash,identity,role,expires_at) VALUES(?,?,?,?)",
            (admin._session_hash(token), identity, "mfa_enroll" if role == "mfa_enroll" else role, expires),
        )
    client = TestClient(main.app)
    client.cookies.set(admin.SESSION_COOKIE, token)
    return client, token


def test_mandatory_mfa_enrollment_unlocks_admin_after_totp_verification(monkeypatch, tmp_path):
    client, _ = seed_session(
        monkeypatch, tmp_path, role="mfa_enroll",
        permissions=["dashboard:view"], require_mfa=True,
    )

    blocked = client.get("/api/v1/admin/overview")
    assert blocked.status_code == 403
    assert "MFA" in blocked.text

    setup = client.post("/api/v1/admin/mfa/setup", json={})
    assert setup.status_code == 200, setup.text
    secret = setup.json()["secret"]
    code = pyotp.TOTP(secret).now()
    enabled = client.post("/api/v1/admin/mfa/enable", json={"code": code})
    assert enabled.status_code == 200, enabled.text
    assert enabled.json()["enabled"] is True

    allowed = client.get("/api/v1/admin/overview")
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["user"]["mfa_configured"] is True


def test_admin_cannot_access_superadmin_user_management(monkeypatch, tmp_path):
    client, _ = seed_session(
        monkeypatch, tmp_path, permissions=["dashboard:view", "users:view"],
        require_mfa=False,
    )
    response = client.get("/api/v1/admin/admins")
    assert response.status_code == 403


def test_edit_permission_does_not_imply_publish_permission(monkeypatch, tmp_path):
    client, _ = seed_session(
        monkeypatch, tmp_path,
        permissions=["dashboard:view", "datasets:view", "datasets:edit"],
        require_mfa=False,
    )
    response = client.patch(
        "/api/v1/admin/datasets/nonexistent",
        json={"status": "published"},
    )
    assert response.status_code == 403


def test_logout_revokes_server_side_session(monkeypatch, tmp_path):
    client, token = seed_session(
        monkeypatch, tmp_path, permissions=["dashboard:view"],
        require_mfa=False,
    )
    assert client.get("/api/v1/admin/overview").status_code == 200
    response = client.post("/api/v1/admin/logout", json={})
    assert response.status_code == 200
    assert response.json()["authenticated"] is False
    assert client.get("/api/v1/admin/overview").status_code == 401
    with admin._connect() as db:
        assert db.execute(
            "SELECT 1 FROM sessions WHERE token_hash=?",
            (admin._session_hash(token),),
        ).fetchone() is None


def test_inactive_admin_session_is_rejected(monkeypatch, tmp_path):
    client, _ = seed_session(
        monkeypatch, tmp_path, permissions=["dashboard:view"],
        require_mfa=False,
    )
    with admin._connect() as db:
        db.execute("UPDATE admins SET active=0 WHERE email='qa@example.test'")
    response = client.get("/api/v1/admin/overview")
    assert response.status_code == 401

@pytest.mark.parametrize(
    "method,path,permissions,payload",
    [
        ("get", "/api/v1/admin/overview", [], None),
        ("get", "/api/v1/admin/datasets", [], None),
        ("post", "/api/v1/admin/datasets?filename=sample.json", [], {}),
        ("patch", "/api/v1/admin/datasets/missing", ["dashboard:view", "datasets:view", "datasets:edit"], {"status": "published"}),
        ("patch", "/api/v1/admin/datasets/missing", ["dashboard:view", "datasets:view", "datasets:edit"], {"status": "archived"}),
        ("patch", "/api/v1/admin/datasets/missing", ["dashboard:view", "datasets:view"], {"metadata": {"title": "not-authorized"}}),
        ("post", "/api/v1/admin/admins/invitations", ["dashboard:view", "users:invite"], {"email": "other@example.test", "permissions": []}),
        ("get", "/api/v1/admin/admins", ["dashboard:view", "users:view"], None),
        ("patch", "/api/v1/admin/admins/other@example.test", ["dashboard:view", "users:edit"], {}),
        ("get", "/api/v1/admin/audit", ["dashboard:view", "audit:view"], None),
    ],
)
def test_admin_route_permission_matrix_denies_missing_privilege(
    monkeypatch, tmp_path, method, path, permissions, payload
):
    client, _ = seed_session(
        monkeypatch, tmp_path, permissions=permissions, require_mfa=False
    )
    request = getattr(client, method)
    response = request(path) if payload is None else request(path, json=payload)
    assert response.status_code == 403, f"{method.upper()} {path}: {response.status_code} {response.text}"

