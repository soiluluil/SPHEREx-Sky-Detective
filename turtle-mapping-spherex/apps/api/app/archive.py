"""IRSA SIA2 adapter. Keep upstream schema handling out of the UI."""

from __future__ import annotations

import csv
import io
import re
import asyncio
import os
import time
from collections import OrderedDict
from datetime import date, datetime, timezone
from hashlib import sha256
from typing import Any
from urllib.parse import parse_qsl, quote, urlencode, unquote

import httpx
from astropy.table import Table
from astropy.time import Time

SIA_ENDPOINT = "https://irsa.ipac.caltech.edu/SIA"
COLLECTIONS = ("spherex_dr1", "spherex_qr3")
MAX_RADIUS_DEG = 0.25
_SEARCH_CACHE: OrderedDict[str, tuple[float, float, tuple[list[dict[str, Any]], list[str]]]] = OrderedDict()


def _text(value: Any) -> str | None:
    if value is None:
        return None
    if hasattr(value, "mask") and getattr(value, "mask", False):
        return None
    s = str(value).strip()
    return s if s and s.lower() not in {"--", "none", "nan", "masked"} else None


def _float(value: Any) -> float | None:
    s = _text(value)
    try:
        return float(s) if s is not None else None
    except (TypeError, ValueError):
        return None


def _iso_from_mjd(value: Any) -> str | None:
    number = _float(value)
    if number is None:
        return None
    try:
        return Time(number, format="mjd", scale="utc").to_datetime(timezone=timezone.utc).isoformat()
    except Exception:
        return None


def _column(row: dict[str, Any], *names: str) -> Any:
    folded = {str(key).casefold(): value for key, value in row.items()}
    for name in names:
        if name.casefold() in folded:
            return folded[name.casefold()]
    return None


def _normalize(row: dict[str, Any], collection: str) -> dict[str, Any] | None:
    access_url = _text(_column(row, "access_url", "accessurl"))
    if not access_url:
        return None
    filename = access_url.split("?")[0].rsplit("/", 1)[-1]
    raw_id = _text(_column(row, "obs_id", "obs_publisher_did", "obsid", "observation_id")) or filename
    observation_id = sha256((collection + raw_id + access_url).encode()).hexdigest()[:16]
    det = re.search(r"D([1-6])(?:_|\.)", filename, re.IGNORECASE)
    return {
        "observation_id": observation_id,
        "archive_id": raw_id,
        "collection": collection,
        "release": "DR1" if "dr1" in collection else "QR3",
        "observation_time_start": _iso_from_mjd(_column(row, "t_min", "tmin")) or _text(_column(row, "t_min", "tmin")),
        "observation_time_end": _iso_from_mjd(_column(row, "t_max", "tmax")) or _text(_column(row, "t_max", "tmax")),
        "wavelength_min_um": (_float(_column(row, "em_min", "emmin")) * 1e6) if _float(_column(row, "em_min", "emmin")) is not None else None,
        "wavelength_max_um": (_float(_column(row, "em_max", "emmax")) * 1e6) if _float(_column(row, "em_max", "emmax")) is not None else None,
        "detector": f"D{det.group(1)}" if det else _text(_column(row, "instrument_name", "instrument")),
        "ra_deg": _float(_column(row, "s_ra", "sra")),
        "dec_deg": _float(_column(row, "s_dec", "sdec")),
        "footprint_deg": _float(_column(row, "s_fov", "sfov")),
        "data_product_type": _text(_column(row, "dataproduct_type", "dataproducttype")),
        "quality_flags": None,
        "quality_status": "not reported in search response",
        "source_url": access_url,
    }


def _parse_response(content: bytes, content_type: str) -> list[dict[str, Any]]:
    if not content.strip():
        return []
    if "csv" in content_type.casefold() or content[:128].lstrip().startswith(b"access_url,"):
        return [dict(row) for row in csv.DictReader(io.StringIO(content.decode("utf-8-sig", errors="replace")))]
    try:
        table = Table.read(io.BytesIO(content), format="votable")
        return [{key: row[key] for key in table.colnames} for row in table]
    except Exception:
        try:
            table = Table.read(io.BytesIO(content), format="ascii.csv")
            return [{key: row[key] for key in table.colnames} for row in table]
        except Exception as exc:
            raise ValueError("IRSA returned an unrecognized SIA2 table") from exc


async def search_irsa(ra: float, dec: float, radius: float, start: date | None, end: date | None, max_frames: int) -> tuple[list[dict[str, Any]], list[str]]:
    cache_key = f"{ra:.6f}:{dec:.6f}:{radius:.5f}:{start}:{end}:{max_frames}"
    cached = _SEARCH_CACHE.get(cache_key)
    if cached and cached[0] > time.monotonic():
        _SEARCH_CACHE.move_to_end(cache_key)
        return cached[2]
    params = {"POS": f"circle {ra:.8f} {dec:.8f} {radius:.8f}", "RESPONSEFORMAT": "CSV", "MAXREC": 200}
    rows: list[dict[str, Any]] = []
    warnings: list[str] = []
    async with httpx.AsyncClient(timeout=httpx.Timeout(60, connect=15), follow_redirects=False) as client:
        for collection in COLLECTIONS:
            try:
                response = None
                for attempt in range(5):
                    try:
                        response = await client.get(os.getenv("IRSA_SIA_ENDPOINT", SIA_ENDPOINT), params={**params, "COLLECTION": collection})
                        if response.status_code not in {429, 500, 502, 503, 504} or attempt == 4:
                            break
                    except httpx.HTTPError:
                        if attempt == 4: raise
                    await asyncio.sleep(min(0.5 * (2 ** attempt), 8.0))
                response.raise_for_status()
                for raw in _parse_response(response.content, response.headers.get("content-type", "")):
                    item = _normalize(raw, collection)
                    if item:
                        rows.append(item)
            except (httpx.HTTPError, ValueError) as exc:
                warnings.append(f"{collection} could not be queried: {type(exc).__name__}")

    if start or end:
        filtered = []
        for row in rows:
            start_value = row.get("observation_time_start")
            end_value = row.get("observation_time_end") or start_value
            try:
                observed_start = datetime.fromisoformat(start_value.replace("Z", "+00:00")).date() if start_value else None
                observed_end = datetime.fromisoformat(end_value.replace("Z", "+00:00")).date() if end_value else observed_start
            except ValueError:
                observed_start = observed_end = None
            # Keep exposures that overlap the requested interval.
            if observed_start is None or (start and observed_end < start) or (end and observed_start > end):
                continue
            filtered.append(row)
        rows = filtered

    unique = {item["source_url"]: item for item in rows}
    rows = sorted(unique.values(), key=lambda item: (item.get("observation_time_start") or "", item.get("detector") or ""))
    if len(rows) > max_frames:
        warnings.append(f"Results limited to {max_frames} observations; narrow the field or date range to inspect more coverage.")
    result = (rows[:max_frames], warnings)
    if rows:
        now=time.monotonic()
        _SEARCH_CACHE[cache_key] = (now + 300, now + 300 + 86400, result)
    while len(_SEARCH_CACHE) > 256:
        _SEARCH_CACHE.popitem(last=False)
    if not rows and warnings and cached and cached[1] > time.monotonic():
        return cached[2][0], [*cached[2][1], "IRSA is unavailable; showing previously cached observations."]
    return result


def cutout_url(access_url: str, ra: float, dec: float, radius_deg: float) -> str:
    from urllib.parse import urlsplit, urlunsplit

    try:
        parts = urlsplit(access_url)
        port = parts.port
    except ValueError as exc:
        raise ValueError("Archive returned a malformed cutout URL.") from exc
    if (
        parts.scheme != "https"
        or parts.hostname != "irsa.ipac.caltech.edu"
        or parts.username is not None
        or parts.password is not None
        or port not in (None, 443)
        or not parts.path.startswith("/ibe/data/spherex/")
    ):
        raise ValueError("Archive returned a cutout URL outside the configured IRSA SPHEREx data service.")
    decoded_path = unquote(parts.path)
    if "\\" in decoded_path or any(segment in {"", ".", ".."} for segment in decoded_path[len("/ibe/data/spherex/"):].split("/")):
        raise ValueError("Archive returned an unsafe SPHEREx product path.")
    size = min(max(radius_deg * 2, 0.002), MAX_RADIUS_DEG * 2)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    # Ask IBE for plain FITS bytes; the processing layer checks the FITS signature.
    query.update({"center": f"{ra:.8f},{dec:.8f}", "size": f"{size:.6f}", "gzip": "false"})
    safe_path = quote(decoded_path, safe="/-._~")
    return urlunsplit(("https", "irsa.ipac.caltech.edu", safe_path, urlencode(query), ""))
