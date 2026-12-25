"""Local-first administration API with backend-enforced permissions.

Uploads are quarantined for review. ZIP files are inspected but never extracted.
This module deliberately does not claim FITS products are scientifically validated.
"""
from __future__ import annotations

import csv
import asyncio
import hashlib
import hmac
import io
import json
import logging
import math
import os
import re
import secrets
import smtplib
import socket
import sqlite3
import stat
import zipfile
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any

from astropy.io import fits
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from PIL import Image
from .storage import delete_file, put_file
from .db import connect as connect_database, postgres_enabled

router = APIRouter(prefix="/api/v1/admin", tags=["administration"])
logger = logging.getLogger(__name__)


def _load_local_env() -> None:
    """Load a nearby ignored project .env for local runs; deployment env wins.

    Container images copy the application into a shallow /srv/app tree, so
    walking a fixed number of parents is not safe. Search existing ancestors
    and do nothing when no project .env is present.
    """
    env_file = next(
        (parent / ".env" for parent in Path(__file__).resolve().parents if (parent / ".env").is_file()),
        None,
    )
    if env_file is None:
        return
    try:
        lines = env_file.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key in {"SUPERADMIN_USERNAME", "SUPERADMIN_PASSWORD", "SUPERADMIN_TOTP_SECRET", "TURTLE_DATA_DIR", "DATABASE_URL", "REDIS_URL", "RATE_LIMIT_FAIL_CLOSED", "CLAMAV_HOST", "CLAMAV_PORT", "UPLOAD_REQUIRE_AV", "SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD", "SMTP_FROM", "SMTP_TLS", "SMTP_SSL", "S3_ENDPOINT_URL", "S3_BUCKET", "S3_ACCESS_KEY", "S3_SECRET_KEY", "ADMIN_AUTH_MODE", "AUTH_REQUIRE_MFA", "OIDC_DISCOVERY_URL", "OIDC_CLIENT_ID", "OIDC_CLIENT_SECRET", "OIDC_REDIRECT_URI", "OIDC_SUPERADMIN_EMAIL", "OIDC_MFA_AMR", "SESSION_SIGNING_KEY", "SESSION_COOKIE_SECURE", "IRSA_SIA_ENDPOINT", "GAIA_TAP_URL", "IRSA_TAP_URL", "SIMBAD_TAP_URL", "CDS_SESAME_URL", "JPL_SBDB_URL", "JPL_HORIZONS_URL"}:
            os.environ.setdefault(key, value)


_load_local_env()
DATA_DIR = Path(os.getenv("TURTLE_DATA_DIR", Path(__file__).resolve().parents[1] / "data")).resolve()
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "admin.sqlite3"
MAX_UPLOAD = 100 * 1024 * 1024
MAX_FITS_HDUS = 64
MAX_FITS_AXES = 8
MAX_FITS_IMAGE_SIDE = 8192
MAX_FITS_IMAGE_PIXELS = 64_000_000
MAX_FITS_UNCOMPRESSED_BYTES = 256 * 1024 * 1024
MAX_RASTER_IMAGE_SIDE = 16_384
MAX_RASTER_IMAGE_PIXELS = 64_000_000
SESSION_COOKIE = "turtle_admin_session"
SESSION_HOURS = 12
PERMISSIONS = [
    "dashboard:view", "datasets:view", "datasets:upload", "datasets:edit", "datasets:publish",
    "datasets:archive", "users:view", "users:invite", "users:edit", "audit:view", "system:view",
]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect() -> sqlite3.Connection:
    con = connect_database(DB_PATH)
    if not postgres_enabled():
        con.execute("PRAGMA journal_mode=WAL")
    return con


def published_datasets() -> list[dict[str, Any]]:
    """Public search index is explicitly limited to approved records with sky coordinates."""
    _initialize()
    with _connect() as db:
        rows=db.execute("SELECT id,filename,stored_path,sha256,metadata,validation,created_at FROM datasets WHERE status='published' ORDER BY created_at DESC LIMIT 1000").fetchall()
    result=[]
    for row in rows:
        validation=json.loads(row["validation"])
        if validation.get("format")!="FITS": continue
        meta=json.loads(row["metadata"])
        try: ra=float(meta["ra"]); dec=float(meta["dec"])
        except (KeyError,TypeError,ValueError): continue
        if 0<=ra<360 and -90<=dec<=90:
            result.append({"dataset_id":row["id"],"filename":row["filename"],"stored_path":row["stored_path"],"sha256":row["sha256"],"metadata":meta,"validation":json.loads(row["validation"]),"created_at":row["created_at"],"ra_deg":ra,"dec_deg":dec})
    return result


def public_dataset(dataset_id: str) -> dict[str, Any] | None:
    _initialize()
    with _connect() as db: row=db.execute("SELECT * FROM datasets WHERE id=? AND status='published'",(dataset_id,)).fetchone()
    if not row: return None
    return {"dataset_id":row["id"],"filename":row["filename"],"stored_path":row["stored_path"],"sha256":row["sha256"],"metadata":json.loads(row["metadata"]),"validation":json.loads(row["validation"]),"created_at":row["created_at"]}


def _initialize() -> None:
    with _connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS admins(
            email TEXT PRIMARY KEY, password_hash TEXT, permissions TEXT NOT NULL DEFAULT '[]',
            active INTEGER NOT NULL DEFAULT 1, invite_hash TEXT, invite_expires TEXT,
            created_at TEXT NOT NULL, last_login TEXT, totp_secret TEXT, totp_pending TEXT,
            oidc_sub TEXT, oidc_issuer TEXT
        );
        CREATE TABLE IF NOT EXISTS sessions(
            token_hash TEXT PRIMARY KEY, identity TEXT NOT NULL, role TEXT NOT NULL, expires_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS auth_attempts(identity TEXT PRIMARY KEY, failures INTEGER NOT NULL, window_started TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS mfa_recovery_codes(
            identity TEXT NOT NULL, code_hash TEXT NOT NULL, created_at TEXT NOT NULL,
            PRIMARY KEY(identity,code_hash)
        );
        CREATE TABLE IF NOT EXISTS datasets(
            id TEXT PRIMARY KEY, filename TEXT NOT NULL, stored_path TEXT NOT NULL,
            content_type TEXT NOT NULL, size INTEGER NOT NULL, sha256 TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL, metadata TEXT NOT NULL, validation TEXT NOT NULL,
            created_by TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS audit(
            id INTEGER PRIMARY KEY AUTOINCREMENT, actor TEXT NOT NULL, action TEXT NOT NULL,
            target TEXT NOT NULL, outcome TEXT NOT NULL, details TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS audit_created_idx ON audit(created_at DESC);
        CREATE INDEX IF NOT EXISTS datasets_created_idx ON datasets(created_at DESC);
        """)
        columns={row[1] for row in db.execute("PRAGMA table_info(admins)")}
        for name in ("totp_secret","totp_pending","oidc_sub","oidc_issuer"):
            if name not in columns: db.execute(f"ALTER TABLE admins ADD COLUMN {name} TEXT")


def _setting(key: str, value: str | None = None):
    with _connect() as db:
        if value is not None: db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)",(key,value))
        row=db.execute("SELECT value FROM settings WHERE key=?",(key,)).fetchone()
    return row[0] if row else None


def _totp_ok(secret: str | None, code: str) -> bool:
    if not secret:return False
    try:
        import pyotp
        return pyotp.TOTP(secret).verify(str(code).replace(" ",""),valid_window=1)
    except Exception:return False

def _mfa_identity(role: str, email: str) -> str:
    return f"{'superadmin' if role == 'superadmin' else 'admin'}:{email.strip().lower()}"


def _generate_mfa_recovery_codes(identity: str, count: int = 10) -> list[str]:
    """Replace one-time recovery codes; only SHA-256 hashes are persisted."""
    codes = []
    with _connect() as db:
        db.execute("DELETE FROM mfa_recovery_codes WHERE identity=?", (identity,))
        for _ in range(count):
            raw = secrets.token_hex(12).upper()
            display = "-".join(raw[index:index + 4] for index in range(0, len(raw), 4))
            codes.append(display)
            db.execute(
                "INSERT INTO mfa_recovery_codes(identity,code_hash,created_at) VALUES(?,?,?)",
                (identity, hashlib.sha256(raw.encode("ascii")).hexdigest(), _now()),
            )
    return codes


def _consume_mfa_recovery_code(identity: str, supplied: str) -> bool:
    normalized = re.sub(r"[\s-]", "", str(supplied or "")).upper()
    if not re.fullmatch(r"[0-9A-F]{24}", normalized):
        return False
    digest = hashlib.sha256(normalized.encode("ascii")).hexdigest()
    with _connect() as db:
        result = db.execute(
            "DELETE FROM mfa_recovery_codes WHERE identity=? AND code_hash=?",
            (identity, digest),
        )
        return result.rowcount == 1


def _verify_mfa_factor(secret: str | None, identity: str, code: str) -> bool:
    return _totp_ok(secret, code) or _consume_mfa_recovery_code(identity, code)


def _scan_file(path: Path) -> dict[str, str]:
    host=os.getenv("CLAMAV_HOST")
    if not host:
        if os.getenv("UPLOAD_REQUIRE_AV", "false").lower() in {"1", "true", "yes"}:
            raise HTTPException(503,"Required malware scanning is not configured; upload rejected.")
        return {"status":"not_configured","scanner":"ClamAV"}
    try:sock=socket.create_connection((host,int(os.getenv("CLAMAV_PORT","3310"))),timeout=30)
    except OSError as exc:raise HTTPException(503,"Required malware scanner is unavailable; upload rejected.") from exc
    try:
        sock.settimeout(30); sock.sendall(b"zINSTREAM\0")
        with path.open("rb") as stream:
            while block:=stream.read(65536): sock.sendall(len(block).to_bytes(4,"big")+block)
        sock.sendall((0).to_bytes(4,"big")); answer=sock.recv(4096).decode("utf-8","replace").strip("\0 ")
    finally:sock.close()
    if "FOUND" in answer:raise HTTPException(422,"Malware scanner rejected this upload.")
    if not answer.endswith("OK"):raise HTTPException(503,"Malware scanner did not return a clean result; upload was rejected.")
    return {"status":"clean","scanner":"ClamAV","result":answer[:200]}


def _send_invitation(email: str, activation_url: str):
    message=EmailMessage(); message["Subject"]="Turtle Mapping administrator invitation"; message["From"]=os.getenv("SMTP_FROM","Turtle Mapping <noreply@localhost>"); message["To"]=email
    message.set_content(f"You have been invited to Turtle Mapping administration. Activate your account within seven days: {activation_url}\n")
    host=os.environ["SMTP_HOST"]; port=int(os.getenv("SMTP_PORT","587")); use_ssl=os.getenv("SMTP_SSL","false").lower() in {"1","true","yes"}; use_starttls=os.getenv("SMTP_TLS","true").lower() in {"1","true","yes"}
    client=smtplib.SMTP_SSL(host,port,timeout=20) if use_ssl else smtplib.SMTP(host,port,timeout=20)
    try:
        if not use_ssl and use_starttls:client.starttls()
        if os.getenv("SMTP_USERNAME"):client.login(os.getenv("SMTP_USERNAME"),os.getenv("SMTP_PASSWORD",""))
        client.send_message(message)
    finally:client.quit()


def _audit(actor: str, action: str, target: str, outcome: str = "success", details: dict[str, Any] | None = None) -> None:
    with _connect() as db:
        db.execute("INSERT INTO audit(actor,action,target,outcome,details,created_at) VALUES(?,?,?,?,?,?)",
                   (actor, action, target, outcome, json.dumps(details or {}, separators=(",", ":")), _now()))


def _hash_password(password: str, salt: bytes | None = None) -> str:
    from argon2 import PasswordHasher
    return PasswordHasher().hash(password)


def _check_password(password: str, stored: str) -> bool:
    try:
        if stored.startswith("$argon2"):
            from argon2 import PasswordHasher
            return PasswordHasher().verify(stored,password)
        salt_hex, digest_hex = stored.split(":", 1)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), 310_000)
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def _session_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _public_user(row: sqlite3.Row) -> dict[str, Any]:
    return {"email": row["email"], "active": bool(row["active"]), "permissions": json.loads(row["permissions"]),
            "created_at": row["created_at"], "last_login": row["last_login"], "invited": not bool(row["password_hash"])}


def _issue_session(response: Response, identity: str, role: str, secure: bool = False) -> None:
    token = secrets.token_urlsafe(36)
    expires = datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)
    with _connect() as db:
        db.execute("INSERT INTO sessions(token_hash,identity,role,expires_at) VALUES(?,?,?,?)",
                   (_session_hash(token), identity, role, expires.isoformat()))
    response.set_cookie(SESSION_COOKIE, token, httponly=True, secure=secure,
                        samesite="strict", max_age=SESSION_HOURS * 3600, path="/")


def _identity(request: Request) -> dict[str, Any] | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    _initialize()
    with _connect() as db:
        row = db.execute("SELECT identity,role,expires_at FROM sessions WHERE token_hash=?", (_session_hash(token),)).fetchone()
        if not row or row["expires_at"] < _now():
            if row:
                db.execute("DELETE FROM sessions WHERE token_hash=?", (_session_hash(token),))
            return None
        required_mfa=os.getenv("AUTH_REQUIRE_MFA","true").lower() in {"1","true","yes"}
        configured_super=(bool(_setting("superadmin_totp_secret") or os.getenv("SUPERADMIN_TOTP_SECRET")))
        is_superadmin=row["role"]=="superadmin" or (row["role"]=="mfa_enroll" and row["identity"].lower()==os.getenv("SUPERADMIN_USERNAME","").strip().lower())
        if is_superadmin:
            is_oidc=row["identity"].startswith("oidc:")
            mfa_ok=configured_super or (is_oidc and required_mfa)
            return {"email": row["identity"].removeprefix("oidc:"), "role": "superadmin", "permissions": PERMISSIONS,"mfa_configured":mfa_ok,"mfa_enrollment_required":required_mfa and not mfa_ok,"sso":is_oidc}
        identity = row["identity"].removeprefix("oidc:")
        is_oidc=row["identity"].startswith("oidc:")
        user = db.execute("SELECT * FROM admins WHERE email=?", (identity,)).fetchone()
        if not user or not user["active"] or (not user["password_hash"] and not (is_oidc or row["role"]=="mfa_enroll")):
            db.execute("DELETE FROM sessions WHERE identity=?", (row["identity"],))
            return None
        configured=bool(user["totp_secret"])
        mfa_ok=configured or (is_oidc and required_mfa)
        return {"email": user["email"], "role": "admin", "permissions": json.loads(user["permissions"]),"mfa_configured":mfa_ok,"mfa_enrollment_required":required_mfa and not mfa_ok,"sso":is_oidc}


def _same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    expected = f"{request.url.scheme}://{request.url.netloc}"
    if origin and not hmac.compare_digest(origin.rstrip("/"), expected):
        raise HTTPException(403, "Cross-origin administrative requests are not accepted.")


def _require(request: Request, permission: str | None = None, superadmin: bool = False) -> dict[str, Any]:
    user = _identity(request)
    if not user:
        raise HTTPException(401, "Sign in to the Turtle Mapping Control Center.")
    if user.get("mfa_enrollment_required") and not request.url.path.endswith(("/mfa/setup","/mfa/enable")):
        raise HTTPException(403,"Enroll mandatory MFA before using the Control Center.")
    if superadmin and user["role"] != "superadmin":
        _audit(user["email"], "authorization_denied", permission or "superadmin", "denied")
        raise HTTPException(403, "This action is reserved for the Super Admin.")
    if permission and user["role"] != "superadmin" and permission not in user["permissions"]:
        _audit(user["email"], "authorization_denied", permission, "denied")
        raise HTTPException(403, "Your account does not have permission for this action.")
    return user


def _metadata(raw: str) -> dict[str, Any]:
    try:
        value = json.loads(raw or "{}")
    except json.JSONDecodeError as exc:
        raise HTTPException(422, "Metadata must be valid JSON.") from exc
    if not isinstance(value, dict):
        raise HTTPException(422, "Metadata must be a JSON object.")
    allowed = {"title", "description", "ra", "dec", "observation_date", "wavelength_um", "detector", "release", "source", "quality"}
    cleaned = {k: str(v).strip()[:2000] for k, v in value.items() if k in allowed and v is not None and str(v).strip()}
    try:
        if "ra" in cleaned and not 0 <= float(cleaned["ra"]) < 360: raise ValueError
        if "dec" in cleaned and not -90 <= float(cleaned["dec"]) <= 90: raise ValueError
        if "wavelength_um" in cleaned and float(cleaned["wavelength_um"]) <= 0: raise ValueError
    except ValueError as exc:
        raise HTTPException(422, "RA, Dec, or wavelength metadata is outside its valid range.") from exc
    return cleaned


def _admin_permissions(values: list[str]) -> list[str]:
    allowed = {"dashboard:view", "datasets:view", "datasets:upload", "datasets:edit", "datasets:publish", "datasets:archive"}
    if any(value not in allowed for value in values):
        raise HTTPException(422, "One or more permissions are invalid for an administrator.")
    result = set(values)
    result.add("dashboard:view")
    if any(value.startswith("datasets:") for value in result): result.add("datasets:view")
    return sorted(result)


def _validate_upload(path: Path, filename: str) -> dict[str, Any]:
    lower = filename.lower()
    if lower.endswith((".fits", ".fit", ".fts", ".fits.gz", ".fit.gz", ".fts.gz")):
        try:
            with fits.open(path, memmap=False, lazy_load_hdus=True, checksum=True) as hdus:
                if not hdus:
                    raise ValueError("No FITS HDUs found")
                if len(hdus) > MAX_FITS_HDUS:
                    raise ValueError(f"FITS exceeds the {MAX_FITS_HDUS}-HDU inspection limit")

                # Inspect declared dimensions before touching hdu.data. This
                # prevents a small compressed upload from expanding into an
                # unbounded in-memory image during the validation pass.
                declared_bytes = 0
                for hdu in hdus:
                    header = hdu.header
                    compressed_image = bool(header.get("ZIMAGE", False))
                    naxis = int(header.get("ZNAXIS" if compressed_image else "NAXIS", 0) or 0)
                    if naxis < 0 or naxis > MAX_FITS_AXES:
                        raise ValueError(f"FITS exceeds the {MAX_FITS_AXES}-axis inspection limit")
                    dimensions = [
                        int(header.get(f"{'Z' if compressed_image else ''}NAXIS{i}", 0) or 0)
                        for i in range(1, naxis + 1)
                    ]
                    if any(dimension < 0 for dimension in dimensions):
                        raise ValueError("FITS contains a negative declared axis length")
                    is_binary_table = str(header.get("XTENSION", "")).strip().upper() == "BINTABLE"
                    if (not is_binary_table or compressed_image) and naxis >= 2 and dimensions:
                        if max(dimensions) > MAX_FITS_IMAGE_SIDE:
                            raise ValueError(f"FITS image side exceeds the {MAX_FITS_IMAGE_SIDE}-pixel inspection limit")
                        if math.prod(dimensions) > MAX_FITS_IMAGE_PIXELS:
                            raise ValueError(f"FITS image exceeds the {MAX_FITS_IMAGE_PIXELS}-pixel inspection limit")

                    bitpix = abs(int(header.get("ZBITPIX" if compressed_image else "BITPIX", 0) or 0))
                    bytes_per_value = bitpix // 8
                    data_values = math.prod(dimensions) if dimensions else 0
                    if not compressed_image:
                        data_values += int(header.get("PCOUNT", 0) or 0)
                    declared_bytes += data_values * bytes_per_value * max(1, int(header.get("GCOUNT", 1) or 1))
                    if declared_bytes > MAX_FITS_UNCOMPRESSED_BYTES:
                        raise ValueError(
                            f"FITS declared data exceeds the {MAX_FITS_UNCOMPRESSED_BYTES // (1024 * 1024)} MiB expanded-data limit"
                        )

                image_hdus = [
                    h for h in hdus
                    if getattr(h, "data", None) is not None
                    and getattr(h.data, "ndim", 0) >= 2
                ]
                if not image_hdus:
                    raise ValueError("No 2D image extension found")
                header = image_hdus[0].header
                wcs = all(k in header for k in ("CTYPE1", "CTYPE2", "CRVAL1", "CRVAL2"))
                return {"format": "FITS", "hdus": [str(h.name) for h in hdus[:100]], "image_hdus": len(image_hdus), "celestial_wcs_headers_present": wcs,
                        "note": "Header presence checked; WCS alignment and scientific quality are not validated."}
        except Exception as exc:
            raise HTTPException(422, f"FITS validation failed: {str(exc)[:180]}") from exc
    if lower.endswith((".png", ".jpg", ".jpeg", ".tif", ".tiff")):
        try:
            with Image.open(path) as image:
                width, height = image.size
                if width <= 0 or height <= 0:
                    raise ValueError("Image has invalid dimensions")
                if max(width, height) > MAX_RASTER_IMAGE_SIDE:
                    raise ValueError(f"Image side exceeds the {MAX_RASTER_IMAGE_SIDE}-pixel inspection limit")
                if width * height > MAX_RASTER_IMAGE_PIXELS:
                    raise ValueError(f"Image exceeds the {MAX_RASTER_IMAGE_PIXELS}-pixel inspection limit")
                image.verify()
                return {"format": image.format, "width": width, "height": height,
                        "note": "Image integrity and declared dimensions checked; scientific calibration is not validated."}
        except ValueError as exc:
            raise HTTPException(422, str(exc)[:180]) from exc
        except Exception as exc:
            raise HTTPException(422, "Image validation failed.") from exc
    if lower.endswith(".json"):
        try:
            json.loads(path.read_text(encoding="utf-8"))
            return {"format": "JSON", "note": "JSON syntax checked."}
        except Exception as exc:
            raise HTTPException(422, "JSON validation failed.") from exc
    if lower.endswith(".csv"):
        try:
            with path.open("r", newline="", encoding="utf-8-sig") as stream:
                reader = csv.reader(stream)
                headers = next(reader, None)
                if not headers: raise ValueError("CSV is empty")
            return {"format": "CSV", "columns": headers[:100], "note": "CSV header checked."}
        except Exception as exc:
            raise HTTPException(422, "CSV validation failed.") from exc
    if lower.endswith(".zip"):
        try:
            with zipfile.ZipFile(path) as archive:
                entries = archive.infolist()
                if len(entries) > 10000 or sum(x.file_size for x in entries) > 2 * 1024**3:
                    raise ValueError("Archive exceeds inspection limits")
                for entry in entries:
                    name = entry.filename.replace("\\", "/")
                    if name.startswith("/") or re.match(r"^[A-Za-z]:", name) or ".." in Path(name).parts:
                        raise ValueError("Unsafe archive path")
                    mode = (entry.external_attr >> 16) & 0xFFFF
                    if stat.S_ISLNK(mode):
                        raise ValueError("Symbolic links are not accepted in uploaded archives")
                    if entry.flag_bits & 0x1:
                        raise ValueError("Encrypted ZIP entries cannot be safely inspected")
                    if entry.file_size > 512 * 1024 * 1024:
                        raise ValueError("A ZIP entry exceeds the 512 MiB inspection limit")
                    if entry.file_size > 1_000_000 and entry.compress_size > 0 and entry.file_size / entry.compress_size > 1000:
                        raise ValueError("ZIP entry compression ratio exceeds the inspection limit")
                return {"format": "ZIP", "entries": len(entries), "uncompressed_bytes": sum(x.file_size for x in entries),
                        "note": "Archive paths and entry types inspected; contents were not extracted and need manual review."}
        except Exception as exc:
            raise HTTPException(422, f"ZIP validation failed: {str(exc)[:160]}") from exc
    raise HTTPException(415, "Supported formats: FITS, PNG/JPEG/TIFF, CSV, JSON, and ZIP.")


@router.get("/session")
async def session(request: Request):
    _initialize()
    user = _identity(request)
    oidc_ready=bool(os.getenv("OIDC_DISCOVERY_URL") and os.getenv("OIDC_CLIENT_ID") and os.getenv("OIDC_CLIENT_SECRET") and os.getenv("OIDC_REDIRECT_URI") and len(os.getenv("SESSION_SIGNING_KEY", ""))>=32)
    configured = bool(os.getenv("SUPERADMIN_USERNAME") and len(os.getenv("SUPERADMIN_PASSWORD", "")) >= 16) or (os.getenv("ADMIN_AUTH_MODE","local").lower() in {"sso","hybrid"} and oidc_ready and bool(os.getenv("OIDC_SUPERADMIN_EMAIL",os.getenv("SUPERADMIN_USERNAME",""))))
    mfa_secret=(_setting("superadmin_totp_secret") or os.getenv("SUPERADMIN_TOTP_SECRET")) if user and user["role"]=="superadmin" else None
    return {"authenticated": bool(user), "user": user, "setup_required": not configured,"mfa_configured":bool(mfa_secret) if user and user["role"]=="superadmin" else bool(user and user.get("mfa_configured")),"auth_mode":os.getenv("ADMIN_AUTH_MODE","local").lower(),"sso_enabled":bool(oidc_ready),"mfa_required":os.getenv("AUTH_REQUIRE_MFA","true").lower() in {"1","true","yes"}}


def _oidc_mfa_satisfied(claims: dict[str, Any]) -> bool:
    """Accept exact configured AMR values or exact ACR URI components.

    Substring checks are unsafe: an ACR like urn:example:notmfa must not
    satisfy a configured mfa requirement.
    """
    accepted = {
        value.strip().lower()
        for value in os.getenv("OIDC_MFA_AMR", "mfa,otp,hwk,webauthn").split(",")
        if value.strip()
    }
    raw_amr = claims.get("amr") or []
    if isinstance(raw_amr, str):
        raw_amr = [raw_amr]
    amr = {str(value).strip().lower() for value in raw_amr if str(value).strip()}
    acr = str(claims.get("acr") or "").strip().lower()
    acr_components = {part for part in re.split(r"[:/#]", acr) if part}
    return bool((amr & accepted) or (acr in accepted) or (acr_components & accepted))

def _oidc_client():
    required=("OIDC_DISCOVERY_URL","OIDC_CLIENT_ID","OIDC_CLIENT_SECRET","OIDC_REDIRECT_URI")
    if not all(os.getenv(key) for key in required):
        raise HTTPException(503,"OpenID Connect is not configured. Set the OIDC provider settings and restart the API.")
    if len(os.getenv("SESSION_SIGNING_KEY", "")) < 32:
        raise HTTPException(503,"Set a random SESSION_SIGNING_KEY of at least 32 characters before enabling OIDC.")
    try:
        from authlib.integrations.starlette_client import OAuth
    except ImportError as exc:
        raise HTTPException(503,"OpenID Connect support is missing. Run `pip install -e .` from apps/api or rebuild the API image.") from exc
    oauth=OAuth()
    oauth.register("identity",server_metadata_url=os.environ["OIDC_DISCOVERY_URL"],client_id=os.environ["OIDC_CLIENT_ID"],client_secret=os.environ["OIDC_CLIENT_SECRET"],client_kwargs={"scope":"openid email profile"})
    return oauth.identity


@router.get("/sso/start")
async def sso_start(request:Request):
    if os.getenv("ADMIN_AUTH_MODE","local").lower() not in {"sso","hybrid"}:
        raise HTTPException(404,"Single sign-on is not enabled.")
    client=_oidc_client()
    return await client.authorize_redirect(request,os.environ["OIDC_REDIRECT_URI"])


@router.get("/sso/callback")
async def sso_callback(request:Request,response:Response):
    _initialize()
    client=_oidc_client()
    try:
        token=await client.authorize_access_token(request)
        claims=token.get("userinfo") or await client.userinfo(token=token)
        email=str(claims.get("email","")).strip().lower()
        if not email or claims.get("email_verified") is not True or not claims.get("sub") or not claims.get("iss"):
            raise HTTPException(401,"The identity provider must return a verified email, subject, and issuer.")
        if os.getenv("AUTH_REQUIRE_MFA","true").lower() in {"1","true","yes"} and not _oidc_mfa_satisfied(claims):
            raise HTTPException(403,"Your identity provider did not assert an accepted MFA method. Enable MFA in the provider or disable SSO sign-in.")
        super_email=os.getenv("OIDC_SUPERADMIN_EMAIL",os.getenv("SUPERADMIN_USERNAME","")).strip().lower()
        if email==super_email:
            old_sub=_setting("superadmin_oidc_sub")
            old_issuer=_setting("superadmin_oidc_issuer")
            if (old_sub and old_sub!=str(claims["sub"])) or (old_issuer and old_issuer!=str(claims.get("iss",""))):
                raise HTTPException(403,"This identity provider subject is not bound to the configured Super Admin.")
            _setting("superadmin_oidc_sub",str(claims["sub"]))
            _setting("superadmin_oidc_issuer",str(claims.get("iss","")))
            identity=f"oidc:{email}"; role="superadmin"
        else:
            with _connect() as db: user=db.execute("SELECT * FROM admins WHERE email=?",(email,)).fetchone()
            if not user or not user["active"]:
                raise HTTPException(403,"This verified identity is not an active invited Turtle Mapping administrator.")
            if (user["oidc_sub"] and user["oidc_sub"]!=str(claims["sub"])) or (user["oidc_issuer"] and user["oidc_issuer"]!=str(claims.get("iss",""))):
                raise HTTPException(403,"This identity provider subject is already bound to another account.")
            with _connect() as db:db.execute("UPDATE admins SET oidc_sub=coalesce(oidc_sub,?),oidc_issuer=coalesce(oidc_issuer,?) WHERE email=?",(str(claims["sub"]),str(claims.get("iss","")),email))
            identity=f"oidc:{email}"; role="admin"
        redirect=RedirectResponse("/superadmin",status_code=303)
        _issue_session(redirect,identity,role,request.url.scheme=="https")
        _audit(email,"sso_login","control_center")
        return redirect
    except HTTPException:
        raise
    except Exception as exc:
        _audit("unknown","sso_login","control_center","failed",{"error":type(exc).__name__})
        raise HTTPException(401,"Single sign-on failed. Check the provider configuration and try again.") from exc


@router.post("/login")
async def login(request: Request, response: Response):
    _same_origin(request)
    _initialize()
    payload = await request.json()
    if os.getenv("ADMIN_AUTH_MODE","local").lower()=="sso":
        raise HTTPException(403,"Password sign-in is disabled; use your organization's single sign-on.")
    email = str(payload.get("email", "")).strip().lower()[:254]
    password = str(payload.get("password", ""))
    remote = request.client.host if request.client else "unknown"
    key = f"{email}|{remote}"
    with _connect() as db:
        attempt = db.execute("SELECT * FROM auth_attempts WHERE identity=?", (key,)).fetchone()
        if attempt and datetime.fromisoformat(attempt["window_started"]) > datetime.now(timezone.utc)-timedelta(minutes=15) and attempt["failures"] >= 8:
            raise HTTPException(429, "Too many sign-in attempts. Try again in 15 minutes.")
        if not attempt or datetime.fromisoformat(attempt["window_started"]) <= datetime.now(timezone.utc)-timedelta(minutes=15):
            db.execute("INSERT OR REPLACE INTO auth_attempts(identity,failures,window_started) VALUES(?,?,?)", (key, 0, _now()))
    username = os.getenv("SUPERADMIN_USERNAME", "").strip().lower()
    superpass = os.getenv("SUPERADMIN_PASSWORD", "")
    if username and len(superpass) >= 16 and hmac.compare_digest(email, username) and hmac.compare_digest(password, superpass):
        super_secret=_setting("superadmin_totp_secret") or os.getenv("SUPERADMIN_TOTP_SECRET")
        if os.getenv("AUTH_REQUIRE_MFA","true").lower() in {"1","true","yes"} and not super_secret:
            _issue_session(response,username,"mfa_enroll",request.url.scheme=="https")
            return {"authenticated":True,"mfa_enrollment_required":True}
        if super_secret and not _verify_mfa_factor(
            super_secret, _mfa_identity("superadmin", username), str(payload.get("totp", ""))
        ):
            with _connect() as db:
                db.execute("UPDATE auth_attempts SET failures=failures+1 WHERE identity=?", (key,))
            _audit(username,"mfa_failed","control_center","failed")
            raise HTTPException(401,"Authenticator or recovery code is invalid.")
        _issue_session(response, username, "superadmin", request.url.scheme == "https")
        with _connect() as db: db.execute("DELETE FROM auth_attempts WHERE identity=?", (key,))
        _audit(username, "login", "control_center")
        return {"authenticated": True, "user": {"email": username, "role": "superadmin", "permissions": PERMISSIONS}}
    with _connect() as db:
        user = db.execute("SELECT * FROM admins WHERE email=?", (email,)).fetchone()
        valid_user = bool(user and user["active"] and user["password_hash"] and _check_password(password, user["password_hash"]))
        if valid_user and os.getenv("AUTH_REQUIRE_MFA","true").lower() in {"1","true","yes"} and not user["totp_secret"]:
            _issue_session(response,email,"mfa_enroll",request.url.scheme=="https")
            return {"authenticated":True,"mfa_enrollment_required":True}
        if valid_user and user["totp_secret"] and not _verify_mfa_factor(
            user["totp_secret"], _mfa_identity("admin", email), str(payload.get("totp", ""))
        ): valid_user=False
        if valid_user:
            db.execute("UPDATE admins SET last_login=? WHERE email=?", (_now(), email))
    if valid_user:
        _issue_session(response, email, "admin", request.url.scheme == "https")
        with _connect() as db: db.execute("DELETE FROM auth_attempts WHERE identity=?", (key,))
        _audit(email, "login", "administration")
        return {"authenticated": True, "user": {**_public_user(user), "role": "admin","mfa_configured":bool(user["totp_secret"])} }
    with _connect() as db:
        db.execute("UPDATE auth_attempts SET failures=failures+1 WHERE identity=?", (key,))
    _audit(email or "unknown", "login", "control_center", "failed")
    raise HTTPException(401, "Email or password is incorrect.")


@router.post("/logout")
async def logout(request: Request, response: Response):
    _same_origin(request)
    user = _identity(request)
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        with _connect() as db: db.execute("DELETE FROM sessions WHERE token_hash=?", (_session_hash(token),))
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="strict")
    if user: _audit(user["email"], "logout", "control_center")
    return {"authenticated": False}


@router.post("/activate")
async def activate(request: Request):
    _same_origin(request)
    _initialize()
    payload = await request.json()
    token, password = str(payload.get("token", "")), str(payload.get("password", ""))
    if len(password) < 14 or len(password) > 256: raise HTTPException(422, "Choose a password between 14 and 256 characters.")
    with _connect() as db:
        user = db.execute("SELECT * FROM admins WHERE invite_hash=?", (_session_hash(token),)).fetchone()
        if not user or not user["invite_expires"] or user["invite_expires"] < _now():
            raise HTTPException(410, "Invitation is invalid or expired.")
        db.execute("UPDATE admins SET password_hash=?, invite_hash=NULL, invite_expires=NULL WHERE email=?", (_hash_password(password), user["email"]))
    _audit(user["email"], "account_activated", user["email"])
    return {"activated": True}


@router.post("/mfa/setup")
async def mfa_setup(request:Request):
    _same_origin(request)
    actor=_require(request)
    import pyotp
    secret=pyotp.random_base32(); uri=pyotp.TOTP(secret).provisioning_uri(name=actor["email"],issuer_name="Turtle Mapping")
    if actor["role"]=="superadmin":_setting("superadmin_totp_pending",secret)
    else:
        with _connect() as db:db.execute("UPDATE admins SET totp_pending=? WHERE email=?",(secret,actor["email"]))
    return {"secret":secret,"provisioning_uri":uri,"instructions":"Add this key to an authenticator app, then verify a current six-digit code to enable MFA."}


@router.post("/mfa/enable")
async def mfa_enable(request:Request):
    _same_origin(request)
    actor=_require(request)
    payload=await request.json()
    code=str(payload.get("code",""))
    remote=request.client.host if request.client else "unknown"
    attempt_key=f"mfa-enroll|{actor['email'].lower()}|{remote}"
    now=datetime.now(timezone.utc)
    with _connect() as db:
        attempt=db.execute("SELECT * FROM auth_attempts WHERE identity=?",(attempt_key,)).fetchone()
        if attempt and datetime.fromisoformat(attempt["window_started"]) > now-timedelta(minutes=15) and attempt["failures"] >= 8:
            raise HTTPException(429,"Too many MFA verification attempts. Try again in 15 minutes.")
        if not attempt or datetime.fromisoformat(attempt["window_started"]) <= now-timedelta(minutes=15):
            db.execute("INSERT OR REPLACE INTO auth_attempts(identity,failures,window_started) VALUES(?,?,?)",(attempt_key,0,_now()))

    if actor["role"]=="superadmin":
        secret=_setting("superadmin_totp_pending")
        valid=_totp_ok(secret,code)
        if valid:
            _setting("superadmin_totp_secret",secret)
            _setting("superadmin_totp_pending","")
    else:
        with _connect() as db:
            row=db.execute("SELECT totp_pending FROM admins WHERE email=?",(actor["email"],)).fetchone()
        valid=bool(row and _totp_ok(row["totp_pending"],code))
        if valid:
            with _connect() as db:
                db.execute("UPDATE admins SET totp_secret=totp_pending,totp_pending=NULL WHERE email=?",(actor["email"],))

    if not valid:
        with _connect() as db:
            db.execute("UPDATE auth_attempts SET failures=failures+1 WHERE identity=?",(attempt_key,))
        _audit(actor["email"],"mfa_enrollment_failed",actor["email"],"failed")
        raise HTTPException(422,"Authenticator code did not verify.")
    with _connect() as db:
        db.execute("DELETE FROM auth_attempts WHERE identity=?",(attempt_key,))
    recovery_codes = _generate_mfa_recovery_codes(_mfa_identity(actor["role"], actor["email"]))
    _audit(actor["email"],"mfa_enabled",actor["email"])
    _audit(actor["email"],"mfa_recovery_codes_generated",actor["email"])
    return {
        "enabled": True,
        "recovery_codes": recovery_codes,
        "recovery_codes_remaining": len(recovery_codes),
        "recovery_codes_notice": "Save these codes now. Each works once; the plaintext will not be shown again.",
    }


@router.post("/mfa/recovery-codes/regenerate")
async def mfa_recovery_codes_regenerate(request: Request):
    _same_origin(request)
    actor = _require(request)
    payload = await request.json()
    remote = request.client.host if request.client else "unknown"
    attempt_key = f"mfa-recovery-regenerate|{actor['email'].lower()}|{remote}"
    now = datetime.now(timezone.utc)
    with _connect() as db:
        attempt = db.execute("SELECT * FROM auth_attempts WHERE identity=?", (attempt_key,)).fetchone()
        if attempt and datetime.fromisoformat(attempt["window_started"]) > now - timedelta(minutes=15) and attempt["failures"] >= 8:
            raise HTTPException(429, "Too many recovery-code regeneration attempts. Try again in 15 minutes.")
        if not attempt or datetime.fromisoformat(attempt["window_started"]) <= now - timedelta(minutes=15):
            db.execute(
                "INSERT OR REPLACE INTO auth_attempts(identity,failures,window_started) VALUES(?,?,?)",
                (attempt_key, 0, _now()),
            )

    if actor["role"] == "superadmin":
        secret = _setting("superadmin_totp_secret") or os.getenv("SUPERADMIN_TOTP_SECRET")
    else:
        with _connect() as db:
            user = db.execute("SELECT totp_secret FROM admins WHERE email=? AND active=1", (actor["email"],)).fetchone()
        secret = user["totp_secret"] if user else None

    if not _totp_ok(secret, str(payload.get("code", ""))):
        with _connect() as db:
            db.execute("UPDATE auth_attempts SET failures=failures+1 WHERE identity=?", (attempt_key,))
        _audit(actor["email"], "mfa_recovery_regeneration_failed", actor["email"], "failed")
        raise HTTPException(422, "Current authenticator code did not verify.")

    with _connect() as db:
        db.execute("DELETE FROM auth_attempts WHERE identity=?", (attempt_key,))
    recovery_codes = _generate_mfa_recovery_codes(_mfa_identity(actor["role"], actor["email"]))
    _audit(actor["email"], "mfa_recovery_codes_regenerated", actor["email"])
    return {
        "recovery_codes": recovery_codes,
        "recovery_codes_remaining": len(recovery_codes),
        "recovery_codes_notice": "Previous recovery codes are now invalid. Save this new set; plaintext will not be shown again.",
    }


@router.get("/overview")
async def overview(request: Request):
    user = _require(request, "dashboard:view")
    with _connect() as db:
        counts = {"uploaded_datasets": db.execute("SELECT count(*) FROM datasets").fetchone()[0],
                  "fits_files": db.execute("SELECT count(*) FROM datasets WHERE lower(filename) LIKE '%.fit%' OR lower(filename) LIKE '%.fts%'").fetchone()[0],
                  "pending_review": db.execute("SELECT count(*) FROM datasets WHERE status='pending_review'").fetchone()[0],
                  "published": db.execute("SELECT count(*) FROM datasets WHERE status='published'").fetchone()[0],
                  "administrators": db.execute("SELECT count(*) FROM admins WHERE active=1").fetchone()[0],
                  "storage_bytes": db.execute("SELECT coalesce(sum(size),0) FROM datasets").fetchone()[0]}
        recent = [dict(x) for x in db.execute("SELECT actor,action,target,outcome,created_at FROM audit ORDER BY id DESC LIMIT 8")]
    return {"user": user, "counts": counts, "recent_activity": recent,
            "health": {"application": "ok", "database": "ok", "storage_dir": str(UPLOAD_DIR), "storage_exists": UPLOAD_DIR.exists()},
            "permissions_catalog": PERMISSIONS}


@router.get("/datasets")
async def datasets(request: Request):
    _require(request, "datasets:view")
    with _connect() as db:
        rows = db.execute("SELECT * FROM datasets ORDER BY created_at DESC LIMIT 500").fetchall()
    return {"datasets": [{"id": x["id"], "filename": x["filename"], "content_type": x["content_type"], "size": x["size"],
             "sha256": x["sha256"], "status": x["status"], "metadata": json.loads(x["metadata"]), "validation": json.loads(x["validation"]),
             "created_by": x["created_by"], "created_at": x["created_at"], "updated_at": x["updated_at"]} for x in rows]}


@router.post("/datasets")
async def upload_dataset(request: Request, filename: str, metadata: str = "{}"):
    _same_origin(request)
    user = _require(request, "datasets:upload")
    safe_name = Path(filename.replace("\\", "/")).name.strip()
    if not safe_name or len(safe_name) > 180 or any(ord(c) < 32 for c in safe_name): raise HTTPException(422, "Invalid filename.")
    meta = _metadata(metadata)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    dataset_id = secrets.token_hex(12)
    temp_path = UPLOAD_DIR / f".{dataset_id}.part"
    total = 0
    digest_state = hashlib.sha256()
    final_path: Path | None = None
    stored_ref: str | None = None
    record_created = False
    try:
        with temp_path.open("xb") as stream:
            async for chunk in request.stream():
                total += len(chunk)
                if total > MAX_UPLOAD:
                    raise HTTPException(413, "File exceeds the 100 MiB upload limit.")
                digest_state.update(chunk)
                stream.write(chunk)
        if not total:
            raise HTTPException(422, "The uploaded file is empty.")
        digest = digest_state.hexdigest()
        with _connect() as db:
            if db.execute("SELECT 1 FROM datasets WHERE sha256=?", (digest,)).fetchone():
                raise HTTPException(409, "This exact file is already in the dataset catalog.")
        validation = _validate_upload(temp_path, safe_name)
        validation["malware_scan"] = _scan_file(temp_path)
        final_path = UPLOAD_DIR / f"{dataset_id}{Path(safe_name).suffix.lower()}"
        temp_path.replace(final_path)
        stored_ref = put_file(final_path, f"uploads/{dataset_id}/{safe_name}")
        now = _now()
        with _connect() as db:
            db.execute("INSERT INTO datasets VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                       (dataset_id, safe_name, stored_ref, request.headers.get("content-type", "application/octet-stream"), total,
                        digest, "pending_review", json.dumps(meta), json.dumps(validation), user["email"], now, now))
        record_created = True
        if stored_ref.startswith("s3://"):
            final_path.unlink(missing_ok=True)
        _audit(user["email"], "dataset_uploaded", dataset_id,
               details={"filename": safe_name, "size": total, "sha256": digest})
        return {"dataset_id": dataset_id, "status": "pending_review", "sha256": digest, "size": total, "validation": validation}
    except Exception:
        temp_path.unlink(missing_ok=True)
        if not record_created and stored_ref and stored_ref.startswith("s3://"):
            try:
                delete_file(stored_ref)
            except Exception:
                logger.exception("Failed to clean up orphaned object-storage upload %s", stored_ref)
        if not record_created and final_path is not None:
            final_path.unlink(missing_ok=True)
        raise

@router.patch("/datasets/{dataset_id}")
async def update_dataset(dataset_id: str, request: Request):
    _same_origin(request)
    user = _require(request)
    payload = await request.json()
    if not isinstance(payload, dict): raise HTTPException(422, "Expected a JSON object.")
    status = payload.get("status")
    if status is not None:
        if not isinstance(status, str): raise HTTPException(422, "Dataset status must be a string.")
        perm = "datasets:publish" if status == "published" else "datasets:archive" if status in {"archived", "rejected", "pending_review"} else "datasets:edit"
        user = _require(request, perm)
        if status not in {"pending_review", "published", "archived", "rejected"}: raise HTTPException(422, "Unsupported dataset status.")
    if "metadata" in payload:
        user = _require(request, "datasets:edit")
    if status is None and "metadata" not in payload:
        raise HTTPException(422, "Provide a dataset status or metadata update.")
    with _connect() as db:
        row = db.execute("SELECT * FROM datasets WHERE id=?", (dataset_id,)).fetchone()
        if not row: raise HTTPException(404, "Dataset not found.")
        meta = json.loads(row["metadata"])
        changed_fields = sorted(_metadata(json.dumps(payload["metadata"]))) if "metadata" in payload else []
        if changed_fields: meta.update(_metadata(json.dumps(payload["metadata"])))
        db.execute("UPDATE datasets SET status=?,metadata=?,updated_at=? WHERE id=?", (status or row["status"], json.dumps(meta), _now(), dataset_id))
    _audit(user["email"], "dataset_updated", dataset_id, details={"status": status or "unchanged", "metadata_fields_changed": changed_fields})
    return {"dataset_id": dataset_id, "status": status or row["status"], "metadata": meta}


@router.post("/admins/invitations")
async def invite_admin(request: Request):
    _same_origin(request)
    actor = _require(request, "users:invite", superadmin=True)
    payload = await request.json()
    email = str(payload.get("email", "")).strip().lower()
    permissions = payload.get("permissions", [])
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 254: raise HTTPException(422, "Enter a valid email address.")
    if not isinstance(permissions, list): raise HTTPException(422, "Permissions must be a list.")
    permissions = _admin_permissions(permissions)
    token = secrets.token_urlsafe(32)
    with _connect() as db:
        if db.execute("SELECT 1 FROM admins WHERE email=?", (email,)).fetchone(): raise HTTPException(409, "An administrator with that email already exists.")
        db.execute("INSERT INTO admins(email,permissions,active,invite_hash,invite_expires,created_at) VALUES(?,?,?,?,?,?)",
                   (email, json.dumps(permissions), 1, _session_hash(token), (datetime.now(timezone.utc)+timedelta(days=7)).isoformat(), _now()))
    _audit(actor["email"], "admin_invited", email, details={"permissions": permissions})
    if os.getenv("SMTP_HOST"):
        activation_url=f"{str(request.base_url).rstrip('/')}/superadmin#invite={token}"
        try:
            await asyncio.to_thread(_send_invitation,email,activation_url)
            _audit(actor["email"],"invitation_email_sent",email)
            return {"email":email,"email_sent":True,"expires_in_days":7}
        except Exception as exc:
            _audit(actor["email"],"invitation_email_failed",email,"failed",{"reason":type(exc).__name__})
            return {"email":email,"email_sent":False,"activation_token":token,"expires_in_days":7,"email_error":"SMTP delivery failed; copy the activation link manually."}
    return {"email": email, "activation_token": token,"email_sent":False, "expires_in_days": 7}


@router.get("/admins")
async def list_admins(request: Request):
    _require(request, "users:view", superadmin=True)
    with _connect() as db: rows = db.execute("SELECT * FROM admins ORDER BY created_at DESC").fetchall()
    return {"admins": [_public_user(x) for x in rows]}


@router.patch("/admins/{email}")
async def edit_admin(email: str, request: Request):
    _same_origin(request)
    actor = _require(request, "users:edit", superadmin=True)
    payload = await request.json()
    with _connect() as db:
        row = db.execute("SELECT * FROM admins WHERE email=?", (email.lower(),)).fetchone()
        if not row: raise HTTPException(404, "Administrator not found.")
        if "active" in payload and not isinstance(payload["active"], bool): raise HTTPException(422, "Account state must be true or false.")
        active = int(payload["active"]) if "active" in payload else row["active"]
        permissions = payload.get("permissions", json.loads(row["permissions"]))
        if not isinstance(permissions, list): raise HTTPException(422, "Permissions must be a list.")
        permissions = _admin_permissions(permissions)
        db.execute("UPDATE admins SET active=?,permissions=? WHERE email=?", (active, json.dumps(permissions), email.lower()))
        if not active: db.execute("DELETE FROM sessions WHERE identity=?", (email.lower(),))
        result = db.execute("SELECT * FROM admins WHERE email=?", (email.lower(),)).fetchone()
    _audit(actor["email"], "admin_updated", email.lower(), details={"active": bool(active), "permissions": permissions})
    return {"admin": _public_user(result)}


@router.get("/audit")
async def audit_log(request: Request, limit: int = 100):
    _require(request, "audit:view", superadmin=True)
    with _connect() as db: rows = db.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (min(max(limit, 1), 500),)).fetchall()
    return {"events": [{"id": x["id"], "actor": x["actor"], "action": x["action"], "target": x["target"], "outcome": x["outcome"],
                         "details": json.loads(x["details"]), "created_at": x["created_at"]} for x in rows]}
