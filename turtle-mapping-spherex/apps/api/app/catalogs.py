"""Bounded, read-only access to astronomy name and catalog services."""
from __future__ import annotations

import asyncio
import csv
import io
import math
import re
import os
import time
from collections import OrderedDict
from defusedxml import ElementTree as ET
from typing import Any
from urllib.parse import quote

import httpx
from astropy import units as u
from astropy.coordinates import SkyCoord
from astropy.time import Time

SIMBAD_TAP = "https://simbad.idia.ac.za/simbad/sim-tap/sync"
GAIA_TAP = "https://gea.esac.esa.int/tap-server/tap/sync"
IRSA_TAP = "https://irsa.ipac.caltech.edu/TAP/sync"
SESAME = "https://vizier.idia.ac.za/viz-bin/nph-sesame/-oxp/S"
_CACHE: OrderedDict[str, tuple[float, float, Any]] = OrderedDict()
_CACHE_LIMIT = 256


def _cache_get(key: str):
    entry = _CACHE.get(key)
    if not entry:
        return None
    expires, _, value = entry
    if expires <= time.monotonic():
        return None
    _CACHE.move_to_end(key)
    return value


def _cache_get_stale(key: str):
    entry = _CACHE.get(key)
    if not entry:
        return None
    if entry[1] <= time.monotonic():
        _CACHE.pop(key,None)
        return None
    _CACHE.move_to_end(key)
    return entry[2]


def _cache_put(key: str, value: Any, ttl: int = 300, stale_ttl: int = 86400):
    now=time.monotonic()
    _CACHE[key] = (now + ttl, now + ttl + stale_ttl, value)
    _CACHE.move_to_end(key)
    while len(_CACHE) > _CACHE_LIMIT:
        _CACHE.popitem(last=False)


async def resolve_object(name: str) -> dict[str, Any]:
    """Resolve a user-supplied identifier through CDS Sesame (not shell/SQL)."""
    name = " ".join(name.split())[:160]
    if not name or any(ord(c) < 32 for c in name):
        raise ValueError("Enter an astronomical object name.")
    key = f"resolve:{name.casefold()}"
    cached = _cache_get(key)
    if cached is not None:
        return cached
    configured = os.getenv("CDS_SESAME_URL", SESAME).rstrip("/")
    mirrors = list(dict.fromkeys([
        configured,
        "https://vizier.cfa.harvard.edu/viz-bin/nph-sesame/-oxp/S",
        "https://cds.unistra.fr/cgi-bin/nph-sesame/-oxp/S",
    ]))
    response = None
    last_error = None
    for mirror in mirrors:
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(8, connect=3), follow_redirects=True, max_redirects=3) as client:
                candidate = await client.get(mirror + "/" + quote(name, safe=""), headers={"Accept": "application/xml"})
                candidate.raise_for_status()
                response = candidate
                break
        except httpx.HTTPError as exc:
            last_error = exc
    if response is None:
        stale=_cache_get_stale(key)
        if stale is not None:return {**stale,"stale":True,"note":"CDS Sesame mirrors are unavailable; returning the previously resolved coordinates."}
        raise last_error or RuntimeError("CDS Sesame mirrors are unavailable.")
    root = ET.fromstring(response.content)
    ra = root.findtext(".//jradeg")
    dec = root.findtext(".//jdedeg")
    if not ra or not dec:
        raise LookupError("The name resolver did not return a sky position for that object.")
    result = {"name": root.findtext(".//oname") or name, "ra": float(ra), "dec": float(dec),
              "resolver": "CDS Sesame", "reference": "https://cds.unistra.fr/cgi-bin/nph-sesame"}
    _cache_put(key, result, 86400)
    return result


def _parse_csv(text: str) -> list[dict[str, Any]]:
    return [dict(row) for row in csv.DictReader(io.StringIO(text))]


async def _tap(client: httpx.AsyncClient, url: str, query: str, attempts: int = 3) -> list[dict[str, Any]]:
    last_error = None
    for attempt in range(attempts):
        try:
            response = await client.get(url, params={"REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv", "QUERY": query})
            if response.status_code in {429, 500, 502, 503, 504} and attempt < attempts - 1:
                await asyncio.sleep(.25 * (2 ** attempt))
                continue
            response.raise_for_status()
            return _parse_csv(response.text)
        except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as exc:
            last_error = exc
            if attempt == attempts - 1 or (isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code not in {429, 500, 502, 503, 504}):
                raise
            await asyncio.sleep(.25 * (2 ** attempt))
    raise last_error or RuntimeError("Catalog query failed.")


def _propagate_gaia(row: dict[str, Any], epoch: str | None) -> dict[str, Any]:
    """Propagate Gaia DR3 ICRS positions from J2016.0 to an exposure epoch."""
    item = {key.lower(): value for key, value in row.items()}
    ra, dec = float(item["ra"]), float(item["dec"])
    result = {"catalog_ra": ra, "catalog_dec": dec, "ra": ra, "dec": dec,
              "reference_epoch": 2016.0, "observation_epoch": None, "epoch_propagated": False}
    if epoch:
        target_time = Time(epoch)
        result["observation_epoch"] = float(target_time.jyear)
        pmra, pmdec = item.get("pmra"), item.get("pmdec")
        if pmra not in (None, "") and pmdec not in (None, ""):
            try:
                source = SkyCoord(ra=ra*u.deg, dec=dec*u.deg, frame="icrs")
                elapsed_years = target_time.jyear - 2016.0
                moved = source.spherical_offsets_by(float(pmra)*elapsed_years*u.mas,
                                                    float(pmdec)*elapsed_years*u.mas)
                result.update(ra=float(moved.ra.deg), dec=float(moved.dec.deg), epoch_propagated=True)
            except (ValueError, TypeError, OverflowError):
                pass
    result.update({"proper_motion_ra": item.get("pmra"), "proper_motion_dec": item.get("pmdec"),
                   "position_error_ra_mas": item.get("ra_error"), "position_error_dec_mas": item.get("dec_error")})
    return result


def crossmatch_sources(detections: list[dict[str, Any]], catalog_rows: list[dict[str, Any]], tolerance_arcsec: float = 2.0):
    """One-to-one ICRS association with a 3-sigma tolerance when errors are available."""
    if not 0 < tolerance_arcsec <= 30:
        raise ValueError("Cross-match tolerance must be between 0 and 30 arcseconds.")
    if not detections or not catalog_rows:
        return {"matches": [], "unmatched_detections": list(range(len(detections))),
                "unmatched_catalog": [row.get("id") for row in catalog_rows], "tolerance_arcsec": tolerance_arcsec}
    source = SkyCoord([float(row["ra"]) for row in catalog_rows]*u.deg,
                      [float(row["dec"]) for row in catalog_rows]*u.deg, frame="icrs")
    target = SkyCoord([float(row["ra"]) for row in detections]*u.deg,
                      [float(row["dec"]) for row in detections]*u.deg, frame="icrs")
    distances = target[:, None].separation(source[None, :]).arcsec
    candidates = []
    for i, detection in enumerate(detections):
        for j, catalog_row in enumerate(catalog_rows):
            dec_cos = abs(math.cos(float(catalog_row["dec"])*u.deg.to(u.rad)))
            ra_error = float(catalog_row.get("position_error_ra_mas") or 0) * dec_cos
            dec_error = float(catalog_row.get("position_error_dec_mas") or 0)
            catalog_error = (ra_error**2 + dec_error**2)**.5 / 1000
            detection_error = float(detection.get("astrometric_error_arcsec") or 0)
            effective = min(30.0, max(tolerance_arcsec, 3.0*(catalog_error**2+detection_error**2)**.5))
            separation = float(distances[i, j])
            if separation <= effective:
                candidates.append((separation/effective, separation, i, j, effective))
    candidates.sort()
    used_detections, used_catalog, matches = set(), set(), []
    for _, separation, i, j, effective in candidates:
        if i in used_detections or j in used_catalog:
            continue
        used_detections.add(i); used_catalog.add(j)
        matches.append({"detection_index": i, "detection_id": detections[i].get("id"),
                        "catalog_id": catalog_rows[j].get("id"), "catalog_label": catalog_rows[j].get("label"),
                        "separation_arcsec": separation, "catalog_ra": catalog_rows[j]["ra"],
                        "catalog_dec": catalog_rows[j]["dec"], "accepted_tolerance_arcsec": effective})
    return {"matches": matches, "unmatched_detections": [i for i in range(len(detections)) if i not in used_detections],
            "unmatched_catalog": [row.get("id") for j, row in enumerate(catalog_rows) if j not in used_catalog],
            "tolerance_arcsec": tolerance_arcsec, "assignment": "globally sorted one-to-one pairs by normalized separation",
            "uncertainty_rule": "max(configured tolerance, 3-sigma quadrature uncertainty), capped at 30 arcsec"}


async def query_catalog(name: str, ra: float, dec: float, radius: float, epoch: str | None = None) -> dict[str, Any]:
    """Query a capped cone and normalize outputs; each provider is isolated."""
    if name not in {"gaia", "wise", "simbad"}:
        raise ValueError("Catalog must be gaia, wise, or simbad.")
    if epoch and name == "gaia":
        try: epoch_year = float(Time(epoch).jyear)
        except Exception as exc: raise ValueError("Observation epoch must be a valid ISO date/time.") from exc
        # Include Gaia sources that can move into the requested cone between J2016 and this exposure.
        search_radius = min(1.0, radius + min(0.75, abs(epoch_year-2016.0)*10000/3_600_000))
    else:
        search_radius = radius
    circle = f"1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra:.8f},{dec:.8f},{search_radius:.8f}))"
    queries = {
        # `name` selects a fixed query; numeric coordinates/radii are validated before interpolation.
        "gaia": (GAIA_TAP, f"SELECT TOP 250 source_id,ra,dec,ra_error,dec_error,phot_g_mean_mag,bp_rp,pmra,pmdec FROM gaiadr3.gaia_source WHERE {circle}"),  # nosec B608
        "wise": (IRSA_TAP, f"SELECT TOP 250 designation,ra,dec,w1mpro,w2mpro FROM allwise_p3as_psd WHERE {circle}"),  # nosec B608
        "simbad": (SIMBAD_TAP, f"SELECT TOP 250 main_id,ra,dec,otype_txt FROM basic WHERE {circle}"),  # nosec B608
    }
    url, query = queries[name]
    url = os.getenv({"gaia": "GAIA_TAP_URL", "wise": "IRSA_TAP_URL", "simbad": "SIMBAD_TAP_URL"}[name], url)
    cache_key = f"catalog:{name}:{ra:.6f}:{dec:.6f}:{radius:.6f}:{epoch or ''}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached
    try:
        if name == "simbad":
            mirrors = list(dict.fromkeys([
                url,
                SIMBAD_TAP,
                "https://simbad.cfa.harvard.edu/simbad/sim-tap/sync",
                "https://simbad.cds.unistra.fr/simbad/sim-tap/sync",
            ]))
            last_error = None
            rows = None
            for mirror in mirrors:
                try:
                    async with httpx.AsyncClient(timeout=httpx.Timeout(10, connect=3), follow_redirects=True, max_redirects=3) as client:
                        rows = await _tap(client, mirror, query, attempts=1)
                    break
                except httpx.HTTPError as exc:
                    last_error = exc
            if rows is None:
                raise last_error or RuntimeError("SIMBAD TAP mirrors are unavailable.")
        else:
            async with httpx.AsyncClient(timeout=httpx.Timeout(30, connect=8), follow_redirects=False) as client:
                rows = await _tap(client, url, query)
    except httpx.HTTPError:
        stale=_cache_get_stale(cache_key)
        if stale is not None:
            return {**stale,"stale":True,"note":stale["note"]+" Upstream is currently unavailable; cached catalog positions are shown."}
        raise
    result = []
    for row in rows:
        try:
            item = {k.lower(): v for k, v in row.items()}
            if name == "gaia":
                position = _propagate_gaia(item, epoch)
                separation = SkyCoord(ra=ra*u.deg, dec=dec*u.deg).separation(
                    SkyCoord(ra=position["ra"]*u.deg, dec=position["dec"]*u.deg)).deg
                if separation > radius: continue
            else:
                position = {"ra": float(item["ra"]), "dec": float(item["dec"]), "epoch_propagated": False}
            result.append({"id": item.get("source_id") or item.get("designation") or item.get("main_id"),
                           **position,
                           "label": item.get("main_id") or item.get("designation") or item.get("source_id"),
                           "magnitude": item.get("phot_g_mean_mag") or item.get("w1mpro"),
                           "color": item.get("bp_rp"), "proper_motion_ra": item.get("pmra"),
                           "proper_motion_dec": item.get("pmdec"), "object_type": item.get("otype_txt")})
        except (KeyError, TypeError, ValueError):
            continue
    source = {"gaia": "Gaia DR3 / ESA TAP", "wise": "AllWISE / NASA-IPAC IRSA TAP", "simbad": "SIMBAD / CDS TAP"}[name]
    response = {"catalog": name, "source": source, "center": {"ra": ra, "dec": dec}, "radius_deg": radius,
            "epoch": epoch if name == "gaia" else None, "count": len(result), "rows": result,
            "note": "Gaia DR3 positions with measured proper motion are propagated from J2016.0 to the requested exposure epoch before cone filtering. Parallax/radial motion and source-specific covariance propagation are not modeled. Other catalogs remain at their catalog epochs; all matches are positional context, not identifications."}
    _cache_put(cache_key, response, 600)
    return response


async def check_jpl_orbit(designation: str, positions: list[dict[str, Any]], tolerance_arcsec: float = 30.0) -> dict[str, Any]:
    """Compare a candidate tracklet with JPL's published orbit/ephemeris for a named body.

    This is a known-object association check. It does not fit a new orbit from a tracklet.
    Horizons uses Earth's geocenter because a SPHEREx spacecraft state is not supplied here.
    """
    from datetime import datetime, timezone

    cleaned = " ".join(designation.split())
    if not cleaned or len(cleaned) > 80 or not re.fullmatch(r"[A-Za-z0-9 ()+./_-]+", cleaned):
        raise ValueError("Enter a valid asteroid/comet name or designation.")
    if len(positions) < 3 or len(positions) > 6:
        raise ValueError("Orbit consistency needs three to six timed detections.")
    if not 0 < tolerance_arcsec <= 300:
        raise ValueError("The angular tolerance must be between 0 and 300 arcseconds.")
    normalized = []
    for point in positions:
        stamp = datetime.fromisoformat(str(point["time"]).replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            raise ValueError("Every detection time must include a UTC offset.")
        ra, dec = float(point["ra"]), float(point["dec"])
        if not (0 <= ra < 360 and -90 <= dec <= 90):
            raise ValueError("Detection coordinates are outside ICRS bounds.")
        normalized.append({**point, "time": stamp.astimezone(timezone.utc), "ra": ra, "dec": dec})
    normalized.sort(key=lambda x: x["time"])
    if len({x["time"] for x in normalized}) < 3:
        raise ValueError("At least three distinct observation times are required.")

    sbdb_url = os.getenv("JPL_SBDB_URL", "https://ssd-api.jpl.nasa.gov/sbdb.api")
    horizons_url = os.getenv("JPL_HORIZONS_URL", "https://ssd.jpl.nasa.gov/api/horizons.api")
    async with httpx.AsyncClient(timeout=httpx.Timeout(35, connect=8), follow_redirects=False) as client:
        sbdb_response = await client.get(sbdb_url, params={"sstr": cleaned, "full-prec": "true", "soln-epoch": "true", "cov": "vec"})
        sbdb_response.raise_for_status()
        sbdb = sbdb_response.json()
        obj = sbdb.get("object") or {}
        spkid = obj.get("spkid")
        if not spkid or not sbdb.get("orbit"):
            matches = sbdb.get("list") or []
            if matches:
                raise ValueError("JPL returned multiple possible bodies. Enter one exact designation.")
            raise LookupError("JPL SBDB has no published orbit for this designation.")

        tlist = " ".join("'" + p["time"].strftime("%Y-%b-%d %H:%M:%S.%f")[:-3] + "'" for p in normalized)
        horizon_params = {
            "format": "json", "COMMAND": f"DES={spkid};", "EPHEM_TYPE": "OBSERVER",
            "CENTER": "500@399", "TLIST": tlist, "QUANTITIES": "1",
            "ANG_FORMAT": "DEG", "CSV_FORMAT": "YES", "EXTRA_PREC": "YES",
        }
        horizons_response = await client.get(horizons_url, params=horizon_params)
        horizons_response.raise_for_status()
        horizons = horizons_response.json()
    if horizons.get("error"):
        raise LookupError(f"JPL Horizons could not calculate this ephemeris: {str(horizons['error'])[:180]}")
    raw = str(horizons.get("result", ""))
    if "$$SOE" not in raw or "$$EOE" not in raw:
        raise LookupError("JPL Horizons returned no ephemeris rows for these observation times.")
    rows = []
    for line in raw.split("$$SOE", 1)[1].split("$$EOE", 1)[0].splitlines():
        if not line.strip():
            continue
        try:
            fields = next(csv.reader([line]))
            # With QUANTITIES=1 and ANG_FORMAT=DEG Horizons emits calendar date, RA, DEC.
            nums = [float(value.strip()) for value in fields[1:3]]
            rows.append((nums[0], nums[1]))
        except (ValueError, StopIteration, IndexError):
            continue
    if len(rows) != len(normalized):
        raise LookupError("JPL Horizons returned an unexpected number of position rows.")

    observed = SkyCoord([p["ra"] for p in normalized] * u.deg, [p["dec"] for p in normalized] * u.deg, frame="icrs")
    predicted = SkyCoord([p[0] for p in rows] * u.deg, [p[1] for p in rows] * u.deg, frame="icrs")
    residuals = observed.separation(predicted).arcsec
    per_epoch = []
    for point, (ra, dec), separation in zip(normalized, rows, residuals):
        uncertainty = float(point.get("astrometric_error_arcsec") or 0)
        accepted = max(tolerance_arcsec, 3 * uncertainty)
        per_epoch.append({"time": point["time"].isoformat(), "observed_ra_deg": point["ra"], "observed_dec_deg": point["dec"],
                          "predicted_ra_deg": ra, "predicted_dec_deg": dec, "residual_arcsec": float(separation),
                          "accepted_tolerance_arcsec": accepted, "consistent": bool(separation <= accepted)})
    elements = {item.get("name"): {"value": item.get("value"), "sigma": item.get("sigma"), "units": item.get("units")}
                for item in sbdb.get("orbit", {}).get("elements", [])}
    return {
        "designation": obj.get("fullname") or obj.get("des") or cleaned, "spkid": str(spkid),
        "source": "NASA/JPL SBDB + Horizons", "orbit_solution_date": sbdb.get("orbit", {}).get("soln_date"),
        "orbit_epoch_jd_tdb": sbdb.get("orbit", {}).get("epoch"), "data_arc_days": sbdb.get("orbit", {}).get("data_arc"),
        "observations_used_by_jpl": sbdb.get("orbit", {}).get("n_obs_used"), "orbit_elements": elements,
        "mean_residual_arcsec": float(sum(residuals) / len(residuals)), "max_residual_arcsec": float(max(residuals)),
        "status": "consistent_with_known_jpl_orbit" if all(row["consistent"] for row in per_epoch) else "not_consistent_with_known_jpl_orbit",
        "epochs": per_epoch,
        "limitations": ["This compares detections with a known JPL orbit; it does not determine a new orbit from this tracklet.",
                        "Horizons was queried from Earth's geocenter. SPHEREx spacecraft parallax was not modeled.",
                        "Residual thresholds are screening criteria; review orbit covariance, SPHEREx timing, WCS, and artifacts before identification."],
        "jpl_signature": sbdb.get("signature"),
    }
