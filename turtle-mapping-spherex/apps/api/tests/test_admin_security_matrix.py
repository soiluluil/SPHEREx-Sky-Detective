import pytest
from datetime import datetime, timedelta, timezone
import json
import hashlib
import stat
import struct
import zipfile

import numpy as np
from astropy.io import fits
import pyotp
from fastapi import HTTPException
from fastapi.testclient import TestClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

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

class FakeOidcClient:
    def __init__(self, claims):
        self.claims = claims

    async def authorize_access_token(self, request):
        return {"userinfo": self.claims}

    async def userinfo(self, token=None):
        return self.claims


def seed_oidc_environment(monkeypatch, tmp_path, claims, client_ip="172.30.255.3"):
    data_dir = tmp_path / "oidc-security"
    monkeypatch.setattr(admin, "DATA_DIR", data_dir)
    monkeypatch.setattr(admin, "UPLOAD_DIR", data_dir / "uploads")
    monkeypatch.setattr(admin, "DB_PATH", data_dir / "admin.sqlite3")
    monkeypatch.setenv("ADMIN_AUTH_MODE", "sso")
    monkeypatch.setenv("AUTH_REQUIRE_MFA", "true")
    monkeypatch.setenv("OIDC_DISCOVERY_URL", "https://issuer.example/.well-known/openid-configuration")
    monkeypatch.setenv("OIDC_CLIENT_ID", "turtle-test-client")
    monkeypatch.setenv("OIDC_CLIENT_SECRET", "test-only-secret")
    monkeypatch.setenv("OIDC_REDIRECT_URI", "https://turtle.example/api/v1/admin/sso/callback")
    monkeypatch.setenv("OIDC_SUPERADMIN_EMAIL", "root@example.test")
    monkeypatch.setenv("SESSION_SIGNING_KEY", "test-session-signing-key-with-more-than-32-bytes")
    monkeypatch.setenv("OIDC_MFA_AMR", "mfa,otp,hwk,webauthn")
    monkeypatch.setattr(admin, "_oidc_client", lambda: FakeOidcClient(claims))
    admin._initialize()
    proxy_app = ProxyHeadersMiddleware(main.app, trusted_hosts="172.30.255.3")
    return TestClient(proxy_app, base_url="http://turtle.example", client=(client_ip, 12345))


def test_oidc_rejects_substring_only_mfa_acr(monkeypatch, tmp_path):
    client = seed_oidc_environment(monkeypatch, tmp_path, {
        "email": "root@example.test", "email_verified": True,
        "sub": "root-subject", "iss": "https://issuer.example",
        "amr": ["password"], "acr": "urn:example:notmfa",
    })
    response = client.get("/api/v1/admin/sso/callback", headers={"x-forwarded-proto": "https"}, follow_redirects=False)
    assert response.status_code == 403


def test_oidc_accepts_exact_mfa_claim_and_sets_secure_session_cookie(monkeypatch, tmp_path):
    client = seed_oidc_environment(monkeypatch, tmp_path, {
        "email": "root@example.test", "email_verified": True,
        "sub": "root-subject", "iss": "https://issuer.example",
        "amr": ["password"], "acr": "urn:example:loa:mfa",
    })
    response = client.get("/api/v1/admin/sso/callback", headers={"x-forwarded-proto": "https"}, follow_redirects=False)
    assert response.status_code == 303
    cookie = response.headers["set-cookie"].lower()
    assert "secure" in cookie
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert admin._setting("superadmin_oidc_sub") == "root-subject"
    assert admin._setting("superadmin_oidc_issuer") == "https://issuer.example"


def test_oidc_requires_issuer_claim_before_binding_identity(monkeypatch, tmp_path):
    client = seed_oidc_environment(monkeypatch, tmp_path, {
        "email": "root@example.test", "email_verified": True,
        "sub": "root-subject", "amr": ["otp"],
    })
    response = client.get("/api/v1/admin/sso/callback")
    assert response.status_code == 401
    assert admin._setting("superadmin_oidc_sub") is None


def test_oidc_rejects_rebound_superadmin_subject(monkeypatch, tmp_path):
    client = seed_oidc_environment(monkeypatch, tmp_path, {
        "email": "root@example.test", "email_verified": True,
        "sub": "attacker-subject", "iss": "https://issuer.example",
        "amr": ["otp"],
    })
    admin._setting("superadmin_oidc_sub", "previously-bound-subject")
    admin._setting("superadmin_oidc_issuer", "https://issuer.example")
    response = client.get("/api/v1/admin/sso/callback")
    assert response.status_code == 403
    assert admin._setting("superadmin_oidc_sub") == "previously-bound-subject"

def test_local_env_loader_handles_shallow_container_path_without_env(monkeypatch, tmp_path):
    container_app = tmp_path / "srv" / "app" / "admin.py"
    container_app.parent.mkdir(parents=True)
    monkeypatch.setattr(admin, "__file__", str(container_app))
    monkeypatch.delenv("OIDC_DISCOVERY_URL", raising=False)
    admin._load_local_env()
    assert "OIDC_DISCOVERY_URL" not in __import__("os").environ


def test_local_env_loader_finds_nearest_project_env_and_preserves_deployment_env(monkeypatch, tmp_path):
    app_file = tmp_path / "project" / "apps" / "api" / "app" / "admin.py"
    app_file.parent.mkdir(parents=True)
    (tmp_path / "project" / ".env").write_text(
        "OIDC_DISCOVERY_URL=https://local.example/.well-known/openid-configuration\nSESSION_COOKIE_SECURE=false\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(admin, "__file__", str(app_file))
    monkeypatch.setenv("SESSION_COOKIE_SECURE", "true")
    monkeypatch.delenv("OIDC_DISCOVERY_URL", raising=False)
    admin._load_local_env()
    assert __import__("os").environ["OIDC_DISCOVERY_URL"] == "https://local.example/.well-known/openid-configuration"
    assert __import__("os").environ["SESSION_COOKIE_SECURE"] == "true"

def test_security_headers_restrict_forms_inline_style_attributes_and_caching():
    client = TestClient(main.app)
    page = client.get("/")
    assert page.status_code == 200
    csp = page.headers["content-security-policy"]
    assert "form-action 'self'" in csp
    assert "style-src-attr 'unsafe-inline'" in csp
    assert "style-src 'self' https://fonts.googleapis.com" in csp
    assert "'unsafe-inline'" not in csp.split("style-src ", 1)[1].split(";", 1)[0]
    assert page.headers["cross-origin-opener-policy"] == "same-origin"
    assert page.headers["cross-origin-embedder-policy"] == "credentialless"
    assert page.headers["cross-origin-resource-policy"] == "same-origin"
    assert page.headers["cache-control"] == "no-store"

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.headers["cache-control"] == "no-store"


def test_zip_upload_rejects_path_traversal_without_extracting(monkeypatch, tmp_path):
    archive_path = tmp_path / "traversal.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("../outside.fits", b"not extracted")
    with pytest.raises(HTTPException) as error:
        admin._validate_upload(archive_path, "dataset.zip")
    assert error.value.status_code == 422
    assert "Unsafe archive path" in error.value.detail
    assert not (tmp_path.parent / "outside.fits").exists()


def test_zip_upload_rejects_symbolic_link_entries(monkeypatch, tmp_path):
    archive_path = tmp_path / "symlink.zip"
    link = zipfile.ZipInfo("linked-file")
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr(link, "../../outside.fits")
    with pytest.raises(HTTPException) as error:
        admin._validate_upload(archive_path, "dataset.zip")
    assert error.value.status_code == 422
    assert "Symbolic links" in error.value.detail


def test_required_malware_scan_fails_closed_when_not_configured(monkeypatch, tmp_path):
    monkeypatch.delenv("CLAMAV_HOST", raising=False)
    monkeypatch.setenv("UPLOAD_REQUIRE_AV", "true")
    with pytest.raises(HTTPException) as error:
        admin._scan_file(tmp_path / "sample.fits")
    assert error.value.status_code == 503


def test_required_malware_scan_fails_closed_when_scanner_unavailable(monkeypatch, tmp_path):
    monkeypatch.setenv("CLAMAV_HOST", "clamav.invalid")
    monkeypatch.setenv("CLAMAV_PORT", "3310")
    monkeypatch.setenv("UPLOAD_REQUIRE_AV", "true")
    monkeypatch.setattr(admin.socket, "create_connection", lambda *args, **kwargs: (_ for _ in ()).throw(OSError("offline")))
    with pytest.raises(HTTPException) as error:
        admin._scan_file(tmp_path / "sample.fits")
    assert error.value.status_code == 503


@pytest.mark.parametrize("reply,expected_status", [
    (b"stream: OK", "clean"),
    (b"stream: Eicar-Test-Signature FOUND", "infected"),
])
def test_clamav_stream_protocol_distinguishes_clean_and_infected_files(monkeypatch, tmp_path, reply, expected_status):
    class FakeSocket:
        def __init__(self):
            self.sent = []
        def settimeout(self, timeout):
            self.timeout = timeout
        def sendall(self, payload):
            self.sent.append(payload)
        def recv(self, size):
            return reply
        def close(self):
            pass

    fake = FakeSocket()
    monkeypatch.setenv("CLAMAV_HOST", "clamav.invalid")
    monkeypatch.setenv("CLAMAV_PORT", "3310")
    monkeypatch.setenv("UPLOAD_REQUIRE_AV", "true")
    monkeypatch.setattr(admin.socket, "create_connection", lambda *args, **kwargs: fake)
    sample = tmp_path / "sample.bin"
    sample.write_bytes(b"safe test fixture")
    if expected_status == "clean":
        assert admin._scan_file(sample)["status"] == "clean"
        assert fake.sent[0] == b"zINSTREAM\0"
        assert fake.sent[-1] == (0).to_bytes(4, "big")
    else:
        with pytest.raises(HTTPException) as error:
            admin._scan_file(sample)
        assert error.value.status_code == 422



def test_untrusted_container_cannot_spoof_forwarded_https_for_secure_session_cookie(monkeypatch, tmp_path):
    client = seed_oidc_environment(monkeypatch, tmp_path, {
        "email": "root@example.test", "email_verified": True,
        "sub": "root-subject", "iss": "https://issuer.example",
        "amr": ["otp"], "acr": "urn:example:loa:mfa",
    }, client_ip="10.0.0.9")
    response = client.get(
        "/api/v1/admin/sso/callback",
        headers={"x-forwarded-proto": "https"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    cookie = response.headers["set-cookie"].lower()
    assert "secure" not in cookie



def test_fits_upload_rejects_oversized_declared_image_before_data_decode(tmp_path):
    path = tmp_path / "oversized.fits"
    # A standards-compliant FITS fixture with a small but over-limit image.
    fits.PrimaryHDU(
        data=np.zeros((2, admin.MAX_FITS_IMAGE_SIDE + 1), dtype=np.float32)
    ).writeto(path)

    with pytest.raises(HTTPException) as error:
        admin._validate_upload(path, "oversized.fits")

    assert error.value.status_code == 422
    assert "inspection limit" in error.value.detail


def test_fits_upload_does_not_apply_image_side_limit_to_binary_table_rows(tmp_path):
    image = fits.PrimaryHDU(np.ones((16, 16), dtype=np.float32))
    table = fits.BinTableHDU.from_columns([
        fits.Column(name="PAYLOAD", format="9000A", array=["safe-fixture"])
    ])
    path = tmp_path / "table-row.fits"
    fits.HDUList([image, table]).writeto(path)

    result = admin._validate_upload(path, "table-row.fits")

    assert result["format"] == "FITS"
    assert result["image_hdus"] == 1



def test_raster_upload_rejects_oversized_declared_dimensions_before_verify(tmp_path):
    from PIL import Image
    from io import BytesIO

    path = tmp_path / "oversized.png"
    # Generate a valid PNG with an over-limit declared width (valid chunk CRC).
    Image.new("RGB", (admin.MAX_RASTER_IMAGE_SIDE + 1, 1), color="white").save(
        path, format="PNG"
    )

    with pytest.raises(HTTPException) as error:
        admin._validate_upload(path, "oversized.png")

    assert error.value.status_code == 422
    assert "inspection limit" in error.value.detail



def test_fits_upload_rejects_excessive_axis_count(tmp_path):
    path = tmp_path / "too-many-axes.fits"
    # Use a valid nine-dimensional primary image header with tiny data.
    fits.PrimaryHDU(
        data=np.zeros((1,) * (admin.MAX_FITS_AXES + 1), dtype=np.float32)
    ).writeto(path)

    with pytest.raises(HTTPException) as error:
        admin._validate_upload(path, "too-many-axes.fits")

    assert error.value.status_code == 422
    assert "axis inspection limit" in error.value.detail


def test_mfa_recovery_codes_are_hashed_single_use_and_login_fallback(monkeypatch, tmp_path):
    client, _ = seed_session(
        monkeypatch, tmp_path, role="mfa_enroll",
        permissions=["dashboard:view"], require_mfa=True,
    )
    setup = client.post("/api/v1/admin/mfa/setup", json={})
    assert setup.status_code == 200
    enabled = client.post(
        "/api/v1/admin/mfa/enable",
        json={"code": pyotp.TOTP(setup.json()["secret"]).now()},
    )
    assert enabled.status_code == 200
    codes = enabled.json()["recovery_codes"]
    assert len(codes) == 10
    assert enabled.json()["recovery_codes_remaining"] == 10

    with admin._connect() as db:
        rows = db.execute(
            "SELECT code_hash FROM mfa_recovery_codes WHERE identity=?",
            (admin._mfa_identity("admin", "qa@example.test"),),
        ).fetchall()
        assert len(rows) == 10
        stored_hashes = {row["code_hash"] for row in rows}
        expected_hashes = {
            hashlib.sha256(code.replace("-", "").encode("ascii")).hexdigest()
            for code in codes
        }
        assert stored_hashes == expected_hashes

    with admin._connect() as db:
        db.execute(
            "UPDATE admins SET password_hash=? WHERE email=?",
            (admin._hash_password("Strong-Test-Password-2026!"), "qa@example.test"),
        )
    client.post("/api/v1/admin/logout", json={})
    login = client.post(
        "/api/v1/admin/login",
        json={"email": "qa@example.test", "password": "Strong-Test-Password-2026!", "totp": codes[0]},
    )
    assert login.status_code == 200, login.text
    client.post("/api/v1/admin/logout", json={})
    replay = client.post(
        "/api/v1/admin/login",
        json={"email": "qa@example.test", "password": "Strong-Test-Password-2026!", "totp": codes[0]},
    )
    assert replay.status_code == 401


def test_mfa_recovery_codes_can_be_regenerated_only_with_current_totp(monkeypatch, tmp_path):
    client, _ = seed_session(
        monkeypatch, tmp_path, role="mfa_enroll",
        permissions=["dashboard:view"], require_mfa=True,
    )
    setup = client.post("/api/v1/admin/mfa/setup", json={})
    secret = setup.json()["secret"]
    enabled = client.post(
        "/api/v1/admin/mfa/enable",
        json={"code": pyotp.TOTP(secret).now()},
    )
    old_codes = enabled.json()["recovery_codes"]

    denied = client.post("/api/v1/admin/mfa/recovery-codes/regenerate", json={"code": "000000"})
    assert denied.status_code == 422

    regenerated = client.post(
        "/api/v1/admin/mfa/recovery-codes/regenerate",
        json={"code": pyotp.TOTP(secret).now()},
    )
    assert regenerated.status_code == 200, regenerated.text
    new_codes = regenerated.json()["recovery_codes"]
    assert len(new_codes) == 10
    assert set(old_codes).isdisjoint(new_codes)
    assert not admin._consume_mfa_recovery_code(
        admin._mfa_identity("admin", "qa@example.test"), old_codes[0]
    )
    assert admin._consume_mfa_recovery_code(
        admin._mfa_identity("admin", "qa@example.test"), new_codes[0]
    )


def test_mfa_enrollment_verification_is_rate_limited(monkeypatch, tmp_path):
    client, _ = seed_session(
        monkeypatch, tmp_path, role="mfa_enroll",
        permissions=["dashboard:view"], require_mfa=True,
    )
    setup = client.post("/api/v1/admin/mfa/setup", json={})
    assert setup.status_code == 200

    for _ in range(8):
        response = client.post("/api/v1/admin/mfa/enable", json={"code": "000000"})
        assert response.status_code == 422

    locked = client.post("/api/v1/admin/mfa/enable", json={"code": "000000"})
    assert locked.status_code == 429
    assert "15 minutes" in locked.json()["detail"]


def test_authenticated_viewer_cannot_mutate_known_dataset_id(monkeypatch, tmp_path):
    client, _ = seed_session(
        monkeypatch, tmp_path,
        permissions=["dashboard:view", "datasets:view"],
        require_mfa=False,
    )
    dataset_id = "known-private-dataset-id"
    now = admin._now()
    with admin._connect() as db:
        db.execute(
            "INSERT INTO datasets VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                dataset_id, "private.fits", "uploads/private.fits",
                "application/fits", 128, "a" * 64, "pending_review",
                json.dumps({"title": "private fixture"}),
                json.dumps({"format": "FITS"}), "owner@example.test", now, now,
            ),
        )

    listed = client.get("/api/v1/admin/datasets")
    assert listed.status_code == 200
    assert any(item["id"] == dataset_id for item in listed.json()["datasets"])

    # Knowing a valid object ID must not grant edit or publish permissions.
    edit = client.patch(
        f"/api/v1/admin/datasets/{dataset_id}",
        json={"metadata": {"title": "unauthorised change"}},
    )
    publish = client.patch(
        f"/api/v1/admin/datasets/{dataset_id}",
        json={"status": "published"},
    )
    assert edit.status_code == 403
    assert publish.status_code == 403

    with admin._connect() as db:
        row = db.execute("SELECT status,metadata FROM datasets WHERE id=?", (dataset_id,)).fetchone()
    assert row["status"] == "pending_review"
    assert json.loads(row["metadata"])["title"] == "private fixture"
