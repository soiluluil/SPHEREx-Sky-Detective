from __future__ import annotations

from collections import OrderedDict
from datetime import date, datetime, timezone
from hashlib import sha256
from io import BytesIO
import os
import re
import asyncio
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit
from uuid import uuid4

import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from PIL import Image
import numpy as np
from starlette.middleware.sessions import SessionMiddleware

from .archive import COLLECTIONS, MAX_RADIUS_DEG, cutout_url, search_irsa
from .science import CACHE_DIR, inspect_and_preview, make_cutout_fits
from .admin import public_dataset, published_datasets, router as admin_router
from .catalogs import check_jpl_orbit, crossmatch_sources, query_catalog, resolve_object
from .jobs import create_job, get_job, run_job
from .storage import read_file
from .catalog_db import load_search, save_search
from .security import rate_limit

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web"
REQUESTS: OrderedDict[str, dict[str, Any]] = OrderedDict()
REQUEST_LIMIT = 64

app = FastAPI(title="Turtle Mapping · SPHEREx Sky Detective API", version="0.1.0")
# Never fall back to a publicly known signing secret. A process-local random key
# keeps local development usable while invalidating sessions on restart when no
# persistent SESSION_SIGNING_KEY has been configured.
SESSION_SIGNING_KEY = os.getenv("SESSION_SIGNING_KEY") or os.urandom(32)
app.add_middleware(SessionMiddleware, secret_key=SESSION_SIGNING_KEY, same_site="lax", https_only=os.getenv("SESSION_COOKIE_SECURE", "false").lower() in {"1", "true", "yes"})
app.mount("/assets", StaticFiles(directory=WEB_DIR / "assets"), name="assets")
app.include_router(admin_router)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
    response.headers.setdefault("Cross-Origin-Embedder-Policy", "credentialless")
    response.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; img-src 'self' data:; script-src 'self' https://cdn.jsdelivr.net; "
        "style-src 'self' https://fonts.googleapis.com; style-src-attr 'unsafe-inline'; "
        "font-src 'self' https://fonts.gstatic.com; connect-src 'self' https://cdn.jsdelivr.net; "
        "object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'",
    )
    content_type = response.headers.get("content-type", "").split(";", 1)[0].lower()
    if content_type in {"text/html", "application/json", "application/problem+json"} or request.url.path.startswith("/api/v1/admin/sso/"):
        response.headers.setdefault("Cache-Control", "no-store")
    if request.url.scheme == "https":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


class CutoutRequest(BaseModel):
    request_id: str = Field(min_length=8, max_length=64)
    frame_ids: list[str] = Field(min_length=1, max_length=6)
    ra: float = Field(ge=0, lt=360)
    dec: float = Field(ge=-90, le=90)
    radius: float = Field(default=0.05, gt=0, le=MAX_RADIUS_DEG)


class ScienceJobRequest(CutoutRequest):
    frame_ids: list[str] = Field(min_length=1, max_length=6)
    aperture_px: float = Field(default=3, ge=1, le=20)
    threshold_sigma: float = Field(default=5, ge=3, le=12)
    match_arcsec: float = Field(default=30, gt=0, le=300)


class ProjectionRequest(BaseModel):
    fits_checksum_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    positions: list[dict[str, Any]] = Field(max_length=250)


class OrbitValidationRequest(BaseModel):
    designation: str = Field(min_length=1, max_length=80)
    positions: list[dict[str, Any]] = Field(min_length=3, max_length=6)
    tolerance_arcsec: float = Field(default=30, gt=0, le=300)


class SkyPosition(BaseModel):
    id: str | None = Field(default=None, max_length=160)
    label: str | None = Field(default=None, max_length=240)
    ra: float = Field(ge=0, lt=360)
    dec: float = Field(ge=-90, le=90)
    position_error_ra_mas: float | None = Field(default=None, ge=0, le=1_000_000)
    position_error_dec_mas: float | None = Field(default=None, ge=0, le=1_000_000)
    astrometric_error_arcsec: float | None = Field(default=None, ge=0, le=600)


class CrossmatchRequest(BaseModel):
    detections: list[SkyPosition] = Field(min_length=1, max_length=1000)
    catalog_rows: list[SkyPosition] = Field(min_length=1, max_length=750)
    tolerance_arcsec: float = Field(default=2.0, gt=0, le=30)


def _spherex_cloud_object_url(source_url: str) -> str:
    """Map an allow-listed IRSA IBE SPHEREx URL to its official public S3 mirror."""
    parts = urlsplit(source_url)
    prefix = "/ibe/data/spherex/"
    if parts.scheme != "https" or parts.hostname != "irsa.ipac.caltech.edu" or not parts.path.startswith(prefix):
        raise ValueError("Archive URL is outside the allow-listed IRSA SPHEREx data service.")
    key = parts.path[len(prefix):]
    segments = key.split("/")
    if not key or any(segment in {"", ".", ".."} for segment in segments):
        raise ValueError("Archive URL does not contain a safe SPHEREx object key.")
    if segments[0] not in {"dr1", "qr3", "qr2"}:
        raise ValueError("Only documented SPHEREx release paths can use the cloud mirror.")
    return "https://nasa-irsa-spherex.s3.us-east-1.amazonaws.com/" + quote(key, safe="/")


async def _download_spherex_cloud_product(client: httpx.AsyncClient, source_url: str) -> bytes:
    """Download a bounded full FITS product from IRSA's documented anonymous S3 mirror."""
    cloud_url = _spherex_cloud_object_url(source_url)
    max_bytes = 100 * 1024 * 1024
    async with client.stream("GET", cloud_url, timeout=httpx.Timeout(210, connect=20)) as response:
        response.raise_for_status()
        content_length = int(response.headers.get("content-length", "0") or 0)
        if content_length > max_bytes:
            raise ValueError("Cloud FITS product exceeds the 100 MiB safety limit.")
        chunks = []
        total = 0
        async for chunk in response.aiter_bytes():
            total += len(chunk)
            if total > max_bytes:
                raise ValueError("Cloud FITS product exceeded the 100 MiB streaming safety limit.")
            chunks.append(chunk)
    payload = b"".join(chunks)
    if not payload.startswith((b"SIMPLE", b"XTENSION")):
        raise ValueError("Cloud mirror response was not a FITS product.")
    return payload


async def _selected_sources(payload: CutoutRequest, ids: list[str]):
    inventory = REQUESTS.get(payload.request_id)
    if inventory is None:
        inventory=load_search(payload.request_id)
        if inventory is not None:REQUESTS[payload.request_id]=inventory
    if inventory is None: raise HTTPException(404, "Search result expired. Run the observation search again.")
    if len(set(ids)) != len(ids): raise HTTPException(422, "Select each observation at most once.")
    if any(key not in inventory for key in ids): raise HTTPException(403, "One or more observations do not belong to this search result.")
    sources=[]
    # Keep the on-prem retry budget bounded, then fail over to IRSA's documented
    # anonymous AWS S3 mirror if the IBE cutout service cannot be reached.
    async with httpx.AsyncClient(timeout=httpx.Timeout(45, connect=10), follow_redirects=False, headers={"User-Agent": "TurtleMapping-SPHEREx/0.1"}) as client:
        force_cloud = os.getenv("SPHEREX_FORCE_CLOUD_MIRROR", "false").lower() in {"1", "true", "yes"}
        for key in ids:
            item=inventory[key]
            try:
                retrieval_source="uploaded_dataset"
                if item.get("upload_id"):
                    record=public_dataset(item["upload_id"])
                    if not record: raise ValueError("This uploaded product is no longer public.")
                    payload_bytes=read_file(record["stored_path"])
                    payload_bytes=make_cutout_fits(payload_bytes,payload.ra,payload.dec,payload.radius)
                elif force_cloud:
                    full_product=await _download_spherex_cloud_product(client,item["source_url"])
                    payload_bytes=await asyncio.to_thread(make_cutout_fits,full_product,payload.ra,payload.dec,payload.radius)
                    retrieval_source="aws_s3_mirror"
                else:
                    try:
                        response=None
                        for attempt in range(4):
                            try:
                                response=await client.get(cutout_url(item["source_url"],payload.ra,payload.dec,payload.radius))
                                if response.status_code not in {429,500,502,503,504} or attempt==3:break
                            except httpx.HTTPError:
                                if attempt==3:raise
                            await asyncio.sleep(.5*(2**attempt))
                        response.raise_for_status()
                        payload_bytes=response.content
                        retrieval_source="irsa_ibe"
                    except httpx.HTTPError as irsa_error:
                        try:
                            full_product=await _download_spherex_cloud_product(client,item["source_url"])
                            payload_bytes=await asyncio.to_thread(make_cutout_fits,full_product,payload.ra,payload.dec,payload.radius)
                            retrieval_source="aws_s3_mirror"
                        except Exception as cloud_error:
                            raise ValueError(
                                f"IRSA IBE failed ({type(irsa_error).__name__}); "
                                f"AWS cloud mirror fallback failed ({type(cloud_error).__name__}: {str(cloud_error)[:100]})."
                            ) from cloud_error
                if len(payload_bytes)>30*1024*1024 or not payload_bytes.startswith((b"SIMPLE",b"XTENSION")):
                    raise ValueError("Archive response was not a bounded FITS cutout.")
                sources.append({"bytes":payload_bytes,"metadata":item,"retrieval_source":retrieval_source})
            except (httpx.HTTPError, ValueError) as exc:
                detail = f"{type(exc).__name__}: {str(exc)[:200]}"
                raise HTTPException(502, f"Could not retrieve {item.get('archive_id')}: {detail}") from exc
    if sum(len(source["bytes"]) for source in sources)>64*1024*1024:
        raise HTTPException(413,"Combined FITS input exceeds the 64 MiB processing-job limit; select fewer or smaller cutouts.")
    return sources


def _enqueue(background: BackgroundTasks, kind: str, sources: list[dict], params: dict):
    job_id=create_job(kind,sources,params)
    redis_url=os.getenv("REDIS_URL")
    if redis_url:
        try:
            from redis import Redis
            from rq import Queue
            Queue("science",connection=Redis.from_url(redis_url),default_timeout=900).enqueue("app.jobs.run_job",job_id,job_timeout=900)
        except Exception:
            # A local fallback keeps development usable; the response says which backend accepted the job.
            background.add_task(run_job,job_id)
            return job_id,"in-process fallback; Redis queue unavailable"
        return job_id,"redis-backed queue"
    background.add_task(run_job,job_id)
    return job_id,"in-process development queue"


@app.get("/", include_in_schema=False)
async def home():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/superadmin", include_in_schema=False)
async def superadmin():
    return FileResponse(WEB_DIR / "superadmin.html")


@app.get("/api/v1/health")
async def health():
    checks={"database":"ok","redis":"not_configured","malware_scanner":"not_configured"}; overall="ok"
    try:
        from .catalog_db import check as check_database
        checks["database"]=check_database()
    except Exception as exc:checks["database"]={"status":"error","reason":type(exc).__name__};overall="degraded"
    if os.getenv("REDIS_URL"):
        try:
            from redis import Redis
            Redis.from_url(os.environ["REDIS_URL"],socket_connect_timeout=2).ping();checks["redis"]="ok"
        except Exception as exc:checks["redis"]={"status":"error","reason":type(exc).__name__};overall="degraded"
    if os.getenv("CLAMAV_HOST"):
        try:
            import socket
            with socket.create_connection((os.getenv("CLAMAV_HOST"),int(os.getenv("CLAMAV_PORT","3310"))),timeout=2) as sock:
                sock.sendall(b"zPING\0");checks["malware_scanner"]=sock.recv(128).decode("utf-8","replace").strip("\0 ")
        except Exception as exc:checks["malware_scanner"]={"status":"error","reason":type(exc).__name__};overall="degraded"
    elif os.getenv("UPLOAD_REQUIRE_AV","false").lower() in {"1","true","yes"}:
        checks["malware_scanner"]={"status":"required_but_not_configured"};overall="degraded"
    oidc_ready=all(os.getenv(key) for key in ("OIDC_DISCOVERY_URL","OIDC_CLIENT_ID","OIDC_CLIENT_SECRET","OIDC_REDIRECT_URI")) and len(os.getenv("SESSION_SIGNING_KEY",""))>=32
    auth_mode=os.getenv("ADMIN_AUTH_MODE","local").lower()
    checks["identity"]={"mode":auth_mode,"sso_configured":bool(oidc_ready),"mfa_required":os.getenv("AUTH_REQUIRE_MFA","true").lower() in {"1","true","yes"}}
    if auth_mode=="sso" and not oidc_ready:checks["identity"]["status"]="required_sso_not_configured";overall="degraded"
    checks["mail_delivery"]="smtp_configured" if os.getenv("SMTP_HOST") else "invitation_link_fallback"
    s3_configured=bool(os.getenv("S3_ENDPOINT_URL") and os.getenv("S3_ACCESS_KEY") and os.getenv("S3_SECRET_KEY"))
    if s3_configured:
        try:
            import boto3
            from botocore.config import Config
            boto3.client("s3",endpoint_url=os.getenv("S3_ENDPOINT_URL"),aws_access_key_id=os.getenv("S3_ACCESS_KEY"),aws_secret_access_key=os.getenv("S3_SECRET_KEY"),region_name=os.getenv("S3_REGION","us-east-1"),config=Config(s3={"addressing_style":"path"})).head_bucket(Bucket=os.getenv("S3_BUCKET","turtle-private"))
            checks["object_storage"]="ok"
        except Exception as exc:
            checks["object_storage"]={"status":"error","reason":type(exc).__name__}
            if os.getenv("S3_REQUIRED","false").lower() in {"1","true","yes"}:overall="degraded"
    else:
        checks["object_storage"]="persistent_local_volume"
        if os.getenv("S3_REQUIRED","false").lower() in {"1","true","yes"}:checks["object_storage"]={"status":"required_but_not_configured"};overall="degraded"
    checks["archive_and_catalog_services"]="queried_on_demand_with_retry_and_cache"
    return {"status":overall,"service":"turtle-mapping-spherex","checks":checks,"archive_collections":list(COLLECTIONS),"checked_at":datetime.now(timezone.utc).isoformat()}


@app.get("/api/v1/search")
async def search(
    request:Request,
    ra: float = Query(ge=0, lt=360),
    dec: float = Query(ge=-90, le=90),
    radius: float = Query(default=0.05, gt=0, le=MAX_RADIUS_DEG),
    start: date | None = None,
    end: date | None = None,
    max_frames: int = Query(default=24, ge=1, le=100),
    wavelength_min_um: float | None = Query(default=None, ge=0),
    wavelength_max_um: float | None = Query(default=None, gt=0),
    detector: str | None = Query(default=None, pattern=r"^D[1-6]$"),
    sample: str | None = Query(default=None, pattern=r"^spherex-dr1-d2$"),
):
    rate_limit(request,"archive-search",30)
    if start and end and start > end:
        raise HTTPException(422, "Start date must be earlier than or equal to end date.")
    if wavelength_min_um is not None and wavelength_max_um is not None and wavelength_min_um >= wavelength_max_um:
        raise HTTPException(422, "Minimum wavelength must be lower than maximum wavelength.")
    if sample == "spherex-dr1-d2":
        # Stable, documented tutorial product; do not depend on SIA2 indexing.
        observations = [{
            "observation_id": "spherex-dr1-tutorial-d2",
            "archive_id": "2025W19_1B_0166_1",
            "collection": "spherex_dr1",
            "release": "DR1",
            "detector": "D2",
            "ra_deg": 304.693508808,
            "dec_deg": 42.4436872991,
            "data_product_type": "image",
            "quality_flags": None,
            "quality_status": "FITS quality flags will be inspected after retrieval",
            "source_url": "https://irsa.ipac.caltech.edu/ibe/data/spherex/dr1/level2/2025W19_1B/l2b-v27-2026-197/2/level2_2025W19_1B_0166_1D2_spx_l2b-v27-2026-197.fits",
        }]
        warnings = []
    else:
        try:
            observations, warnings = await search_irsa(ra, dec, radius, start, end, max_frames)
        except Exception as exc:
            raise HTTPException(502, "IRSA search failed. Check the archive connection and retry.") from exc
    if detector: observations=[x for x in observations if x.get("detector")==detector]
    if wavelength_min_um is not None: observations=[x for x in observations if x.get("wavelength_max_um") is not None and x["wavelength_max_um"]>=wavelength_min_um]
    if wavelength_max_um is not None: observations=[x for x in observations if x.get("wavelength_min_um") is not None and x["wavelength_min_um"]<=wavelength_max_um]
    for record in published_datasets():
        meta=record["metadata"]; dra=((record["ra_deg"]-ra+180)%360)-180
        separation=((dra*np.cos(np.deg2rad(dec)))**2+(record["dec_deg"]-dec)**2)**.5
        if separation>radius: continue
        wave=float(meta["wavelength_um"]) if meta.get("wavelength_um") else None
        if detector and meta.get("detector")!=detector: continue
        if wavelength_min_um is not None and (wave is None or wave<wavelength_min_um): continue
        if wavelength_max_um is not None and (wave is None or wave>wavelength_max_um): continue
        observed=meta.get("observation_date")
        if start and observed and observed<start.isoformat(): continue
        if end and observed and observed>end.isoformat(): continue
        if (start or end) and not observed: continue
        observations.append({"observation_id":f"upload-{record['dataset_id']}","archive_id":meta.get("title") or record["filename"],"collection":"community_upload","release":meta.get("release") or "User supplied","observation_time_start":observed,"wavelength_min_um":wave,"wavelength_max_um":wave,"detector":meta.get("detector"),"ra_deg":record["ra_deg"],"dec_deg":record["dec_deg"],"quality_flags":meta.get("quality"),"quality_status":"administrator-approved community upload; not NASA-validated","source_url":f"/api/v1/datasets/{record['dataset_id']}/preview","upload_id":record["dataset_id"],"sha256":record["sha256"]})
    observations=sorted(observations,key=lambda x:(x.get("observation_time_start") or "",x.get("detector") or ""))[:max_frames]
    request_id = uuid4().hex
    REQUESTS[request_id] = {item["observation_id"]: item for item in observations}
    save_search(request_id,{item["observation_id"]:item for item in observations})
    REQUESTS.move_to_end(request_id)
    while len(REQUESTS) > REQUEST_LIMIT:
        REQUESTS.popitem(last=False)
    if not observations and not warnings:
        warnings.append("No public SPHEREx spectral image observations covered this position in the selected collections and date range.")
    return {
        "request_id": request_id,
        "center": {"ra_deg": ra, "dec_deg": dec},
        "radius_deg": radius,
        "filters":{"wavelength_min_um":wavelength_min_um,"wavelength_max_um":wavelength_max_um,"detector":detector},
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "collections_queried": list(COLLECTIONS),
        "observations": observations,
        "warnings": warnings,
        "limitations": ["SIA2 discovery may lag newly ingested products.", "Search metadata do not establish image alignment or subtraction compatibility."],
    }


@app.post("/api/v1/cutouts")
async def cutouts(payload: CutoutRequest,request:Request):
    rate_limit(request,"cutouts",8)
    inventory = REQUESTS.get(payload.request_id)
    if inventory is None:
        inventory=load_search(payload.request_id)
        if inventory is not None: REQUESTS[payload.request_id]=inventory
    if inventory is None: raise HTTPException(404,"Search result expired. Run the observation search again.")
    if len(set(payload.frame_ids))!=len(payload.frame_ids): raise HTTPException(422,"Select each observation at most once.")
    if any(key not in inventory for key in payload.frame_ids): raise HTTPException(403,"One or more selected observations do not belong to this search result.")
    frames,failures=[],[]
    for frame_id in payload.frame_ids:
        item=inventory[frame_id]
        try:
            selected=(await _selected_sources(payload,[frame_id]))[0]
            frame=inspect_and_preview(selected["bytes"],{**item,"requested_ra_deg":payload.ra,"requested_dec_deg":payload.dec,"retrieval_source":selected.get("retrieval_source")})
            if item.get("upload_id"):
                frame["quality_status"]="administrator-approved upload; archive quality flags are not independently validated"
                frame["science_warning"]="Uploaded FITS preview; calibration, provenance, and quality are not validated by NASA/IPAC."
            frames.append(frame)
        except Exception as exc:
            failures.append({"observation_id":frame_id,"archive_id":item.get("archive_id"),"reason":str(exc)[:240]})
    return {"request_id": payload.request_id, "frames": frames, "failures": failures, "warnings": [frame["science_warning"] for frame in frames]}


@app.get("/api/v1/resolve")
async def resolve(request:Request,name: str = Query(min_length=1,max_length=160)):
    rate_limit(request,"name-resolve",20)
    try: return await resolve_object(name)
    except LookupError as exc: raise HTTPException(404,str(exc)) from exc
    except Exception as exc: raise HTTPException(502,"Astronomical name resolver is unavailable.") from exc


@app.get("/api/v1/catalog/{name}")
async def catalog(request:Request,name: str,ra:float=Query(ge=0,lt=360),dec:float=Query(ge=-90,le=90),radius:float=Query(default=.05,gt=0,le=.25),epoch:str|None=Query(default=None,max_length=40)):
    rate_limit(request,"catalog",20)
    try: return await query_catalog(name,ra,dec,radius,epoch)
    except ValueError as exc: raise HTTPException(422,str(exc)) from exc
    except Exception as exc: raise HTTPException(502,f"{name} catalog is unavailable right now.") from exc


@app.post("/api/v1/crossmatch")
async def crossmatch(payload:CrossmatchRequest,request:Request):
    rate_limit(request,"catalog-crossmatch",20)
    try:
        return crossmatch_sources([point.model_dump() for point in payload.detections],
                                  [point.model_dump() for point in payload.catalog_rows],
                                  payload.tolerance_arcsec)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc


@app.post("/api/v1/project")
async def project_catalog_positions(payload: ProjectionRequest, request: Request):
    """Project context catalog coordinates into the selected cutout's actual FITS WCS."""
    rate_limit(request, "catalog-project", 20)
    raw = CACHE_DIR / "raw" / f"{payload.fits_checksum_sha256}.fits"
    if not raw.is_file():
        raise HTTPException(404, "Original FITS cutout expired; reload the observation before overlaying catalogs.")
    try:
        from astropy.io import fits
        from astropy.wcs import WCS
        with fits.open(raw, memmap=False) as hdus:
            science = next((h for h in hdus if h.data is not None and getattr(h.data, "ndim", 0) == 2 and str(h.name).upper() in {"IMAGE", "SCI", "PRIMARY"}), None)
            if science is None:
                raise ValueError("No 2-D science image in FITS cutout.")
            wcs = WCS(science.header).celestial
            if not wcs.has_celestial:
                raise ValueError("Cutout has no celestial WCS.")
            width, height = int(science.data.shape[1]), int(science.data.shape[0])
            projected = []
            for item in payload.positions:
                ra, dec = float(item["ra"]), float(item["dec"])
                if not (0 <= ra < 360 and -90 <= dec <= 90):
                    continue
                x, y = wcs.world_to_pixel_values(ra, dec)
                if np.isfinite(x) and np.isfinite(y) and 0 <= x < width and 0 <= y < height:
                    projected.append({"x": float(x), "y": float(y), "id": item.get("id"), "label": item.get("label"), "catalog": item.get("catalog"), "epoch_propagated": bool(item.get("epoch_propagated", False))})
        return {"image_shape": [height, width], "positions": projected, "projection": "FITS celestial WCS"}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(422, f"Catalog projection failed: {str(exc)[:160]}") from exc


@app.post("/api/v1/orbits/known-body-check")
async def known_body_orbit_check(payload: OrbitValidationRequest, request: Request):
    """Compare a candidate tracklet with an existing NASA/JPL small-body orbit."""
    rate_limit(request, "jpl-orbit-check", 4)
    try:
        return await check_jpl_orbit(payload.designation, payload.positions, payload.tolerance_arcsec)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, "NASA/JPL orbit service is unavailable or returned an invalid ephemeris. Retry later.") from exc


@app.get("/api/v1/datasets/{dataset_id}/preview")
async def uploaded_preview(dataset_id:str, request:Request):
    # Public previews perform FITS parsing and image rendering; throttle this
    # expensive path even though the underlying dataset is publicly published.
    rate_limit(request, "public-dataset-preview", 20)
    row=public_dataset(dataset_id)
    if not row: raise HTTPException(404,"Public dataset not found.")
    filename=row["filename"].lower()
    if not filename.endswith((".fits",".fit",".fts",".fits.gz",".fit.gz",".fts.gz")):
        raise HTTPException(415,"Public search currently previews approved FITS image products only.")
    frame=inspect_and_preview(read_file(row["stored_path"]),{"dataset_id":dataset_id,"archive_id":row["metadata"].get("title") or row["filename"]})
    return FileResponse(CACHE_DIR/Path(frame["preview_url"]).name,media_type="image/png",headers={"X-Content-Type-Options":"nosniff"})


@app.post("/api/v1/jobs/{kind}",status_code=202)
async def create_science_job(kind:str,payload:ScienceJobRequest,background:BackgroundTasks,request:Request):
    rate_limit(request,"science-job",8)
    if kind not in {"difference","stack","spectrum","detect","tracklets"}: raise HTTPException(404,"Unknown scientific job type.")
    if kind=="difference" and len(payload.frame_ids)!=2: raise HTTPException(422,"Difference imaging requires exactly two observations.")
    if kind=="detect" and len(payload.frame_ids)!=1: raise HTTPException(422,"Source detection requires exactly one observation.")
    if kind=="tracklets" and len(payload.frame_ids)<3: raise HTTPException(422,"Tracklet analysis requires at least three observations.")
    if kind=="spectrum" and len(payload.frame_ids)<2: raise HTTPException(422,"Spectrum extraction requires at least two wavelength observations.")
    if kind=="stack" and len(payload.frame_ids)<2: raise HTTPException(422,"Detector-aware stacking requires at least two frames.")
    sources=await _selected_sources(payload,payload.frame_ids)
    if kind=="spectrum":
        centers=set()
        for source in sources:
            meta=source["metadata"]
            low,high=meta.get("wavelength_min_um"),meta.get("wavelength_max_um")
            if low is not None and high is not None:
                centers.add(round((float(low)+float(high))/2,2))
        if len(centers)<2:
            raise HTTPException(422,"Select observations from at least two distinct wavelength bands; repeated exposures in one band do not form a spectrum.")
    if kind=="tracklets":
        epochs={source["metadata"].get("observation_time_start") for source in sources}
        if len(epochs)<3 or None in epochs:
            raise HTTPException(422,"Tracklet analysis needs at least three distinct observation times.")
    if kind=="difference":
        sources.sort(key=lambda x:x["metadata"].get("observation_time_start") or "")
        if not sources[0]["metadata"].get("observation_time_start") or sources[0]["metadata"].get("observation_time_start")==sources[1]["metadata"].get("observation_time_start"):
            raise HTTPException(422,"Difference imaging requires two observations with distinct timestamps.")
    params={"ra":payload.ra,"dec":payload.dec,"radius":payload.radius,"aperture_px":payload.aperture_px,"threshold_sigma":payload.threshold_sigma,"match_arcsec":payload.match_arcsec}
    try:job_id,queue=_enqueue(background,kind,sources,params)
    except Exception as exc:raise HTTPException(503,"Processing queue could not accept this job.") from exc
    return {"job_id":job_id,"status":"queued","queue":queue,"status_url":f"/api/v1/jobs/{job_id}"}


@app.get("/api/v1/jobs/{job_id}")
async def job_status(job_id:str):
    job=get_job(job_id)
    if not job: raise HTTPException(404,"Processing job not found.")
    return job


@app.get("/api/v1/manifests/{name}")
async def analysis_manifest(name:str):
    if not re.fullmatch(r"[0-9a-f]{32}\.json",name): raise HTTPException(404,"Analysis manifest not found.")
    path=CACHE_DIR/name
    if not path.is_file(): raise HTTPException(404,"Analysis manifest not found.")
    return FileResponse(path,media_type="application/json",filename="analysis-manifest.json",headers={"X-Content-Type-Options":"nosniff","Cache-Control":"private, no-store"})


@app.get("/api/v1/reports/{name}")
async def report(name:str):
    if not re.fullmatch(r"[0-9a-f]{32}\.pdf",name): raise HTTPException(404,"Report not found.")
    path=CACHE_DIR/name
    if not path.is_file(): raise HTTPException(404,"Report not found.")
    return FileResponse(path,media_type="application/pdf",filename="turtle-mapping-report.pdf",headers={"X-Content-Type-Options":"nosniff"})


@app.get("/api/v1/products/{name}")
async def product(name:str):
    if not re.fullmatch(r"[0-9a-f]{32}\.fits",name): raise HTTPException(404,"Product not found.")
    path=CACHE_DIR/name
    if not path.is_file(): raise HTTPException(404,"Product not found.")
    return FileResponse(path,media_type="application/fits",headers={"X-Content-Type-Options":"nosniff"})


@app.get("/api/v1/exports/{name}")
async def export_csv(name:str):
    if not re.fullmatch(r"[0-9a-f]{32}\.csv",name):raise HTTPException(404,"Export not found.")
    path=CACHE_DIR/name
    if not path.is_file():raise HTTPException(404,"Export not found.")
    return FileResponse(path,media_type="text/csv",filename="spherex-spectrum.csv",headers={"X-Content-Type-Options":"nosniff"})


@app.get("/api/v1/previews/{name}", include_in_schema=False)
async def preview(name: str, request:Request):
    # Cache misses can trigger full FITS decoding and image rendering.
    rate_limit(request, "image-preview", 30)
    file = CACHE_DIR / name
    variant=re.fullmatch(r"([0-9a-f]{64})-(asinh|linear|zscale)-(\d{3})-(\d{3})\.png",name)
    derived=re.fullmatch(r"[0-9a-f]{24}\.png",name)
    if not variant and not derived: raise HTTPException(404,"Preview not found.")
    if not file.is_file() and variant:
        raw=CACHE_DIR/"raw"/f"{variant.group(1)}.fits"
        if not raw.is_file(): raise HTTPException(404,"Original FITS cache expired; retrieve the cutout again.")
        try: inspect_and_preview(raw.read_bytes(),{},variant.group(2),int(variant.group(3))-50,int(variant.group(4)))
        except Exception as exc: raise HTTPException(422,f"Image rendering failed: {str(exc)[:160]}") from exc
        file=CACHE_DIR/name
    if not file.is_file() or file.parent!=CACHE_DIR: raise HTTPException(404,"Preview not found.")
    return FileResponse(file, media_type="image/png", headers={"Cache-Control": "private, max-age=3600", "X-Content-Type-Options": "nosniff"})
