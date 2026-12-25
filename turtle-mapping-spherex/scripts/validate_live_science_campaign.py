#!/usr/bin/env python3
"""Acquire official SPHEREx DR1 cutouts and compare image ePSFs/photometry to references.

This is a reproducible validation campaign, not an independent science sign-off.
It intentionally reports structural, catalogue-consistency and PSF-reference evidence
as separate results; none alone certifies instrument calibration.
"""
from __future__ import annotations

import argparse
import asyncio
import io
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import boto3
import httpx
import numpy as np
from astropy import units as u
from astropy.coordinates import SkyCoord
from astropy.io import fits
from astropy.wcs import WCS
from botocore import UNSIGNED
from botocore.config import Config

from app import advanced_science, catalogs
from app.archive import cutout_url, search_irsa

# The campaign is also imported directly by pytest via its file path. Ensure
# sibling validation utilities remain importable in that execution mode.
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from validate_science_products import inspect_product

RA_DEFAULT = 322.117265
DEC_DEFAULT = -5.991964
BUCKET = "nasa-irsa-spherex"
TAP = "https://irsa.ipac.caltech.edu/TAP/sync"
REFERENCE_BANDS = (
    ("2MASS-J", 1.235, 1594.0, "j_m", "j_cmsig"),
    ("2MASS-H", 1.662, 1024.0, "h_m", "h_cmsig"),
    ("2MASS-Ks", 2.159, 666.7, "k_m", "k_cmsig"),
    ("AllWISE-W1", 3.4, 309.540, "w1mpro", "w1sigmpro"),
    ("AllWISE-W2", 4.6, 171.787, "w2mpro", "w2sigmpro"),
)


def core_campaign_checks_pass(
    detector_coverage_status: str,
    psf_reference_status: str,
    measured_by_detector: dict[str, int],
) -> bool:
    """Require structural, PSF-reference and fitted-source coverage in D1-D6.

    Catalogue SED matches are optional diagnostics and must not gate the core
    detector campaign because catalogue wavelength coverage is incomplete.
    """
    required_detectors = {f"D{index}" for index in range(1, 7)}
    return (
        detector_coverage_status == "PASS"
        and psf_reference_status == "COMPARED"
        and required_detectors.issubset(measured_by_detector)
        and all(measured_by_detector[detector] >= 1 for detector in required_detectors)
    )


def _json_value(value: Any):
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            pass
    if isinstance(value, (np.integer, np.floating)):
        return value.item()
    return value


async def _catalog_reference(ra: float, dec: float) -> dict[str, Any]:
    circle = f"CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra:.8f},{dec:.8f},0.01))=1"
    queries = {
        "2MASS": (
            "SELECT TOP 100 designation,ra,dec,j_m,j_cmsig,h_m,h_cmsig,k_m,k_cmsig "
            f"FROM fp_psc WHERE {circle}"
        ),
        "AllWISE": (
            "SELECT TOP 100 designation,ra,dec,w1mpro,w1sigmpro,w2mpro,w2sigmpro,ph_qual "
            f"FROM allwise_p3as_psd WHERE {circle}"
        ),
    }
    tables = {}
    async with httpx.AsyncClient(timeout=httpx.Timeout(45, connect=10), follow_redirects=False) as client:
        for name, query in queries.items():
            tables[name] = await catalogs._tap(client, TAP, query, attempts=3)

    target = SkyCoord(ra=ra * u.deg, dec=dec * u.deg, frame="icrs")
    nearest = {}
    for name, rows in tables.items():
        candidates = []
        for row in rows:
            try:
                coord = SkyCoord(ra=float(row["ra"]) * u.deg, dec=float(row["dec"]) * u.deg)
                separation = float(target.separation(coord).arcsec)
                if separation <= 3.0:
                    candidates.append((separation, row))
            except (KeyError, TypeError, ValueError):
                continue
        nearest[name] = candidates[0][1] if candidates else None

    reference_points = []
    for name, row in nearest.items():
        if not row:
            continue
        if name == "2MASS":
            bands = REFERENCE_BANDS[:3]
        else:
            bands = REFERENCE_BANDS[3:]
        for label, wavelength, zero_point, mag_key, err_key in bands:
            try:
                magnitude = float(row.get(mag_key))
                mag_error = float(row.get(err_key))
                if not np.isfinite(magnitude) or not np.isfinite(mag_error) or mag_error < 0 or mag_error > 0.3:
                    continue
                flux_jy = zero_point * 10 ** (-0.4 * magnitude)
                flux_error_jy = flux_jy * np.log(10) / 2.5 * mag_error
                reference_points.append({
                    "catalog": name, "designation": row.get("designation"),
                    "band": label, "wavelength_um": wavelength,
                    "flux_jy": float(flux_jy), "flux_error_jy": float(flux_error_jy),
                    "magnitude": magnitude, "magnitude_error": mag_error,
                })
            except (TypeError, ValueError):
                continue

    reference_points.sort(key=lambda item: item["wavelength_um"])
    return {
        "catalogue_matches": {
            name: ({
                "designation": row.get("designation"),
                "ra_deg": float(row["ra"]), "dec_deg": float(row["dec"]),
                "separation_arcsec": float(target.separation(
                    SkyCoord(ra=float(row["ra"]) * u.deg, dec=float(row["dec"]) * u.deg)
                ).arcsec),
            } if row else None)
            for name, row in nearest.items()
        },
        "reference_sed": reference_points,
        "method": "2MASS J/H/Ks and AllWISE W1/W2 catalogue flux densities; zero-point conversion; log-log interpolation between catalogue effective wavelengths. This is a broad-band SED consistency diagnostic, not bandpass-integrated calibration.",
    }


def _catalog_interpolate(reference: list[dict[str, Any]], wavelength: float):
    usable = [item for item in reference if np.isfinite(item["flux_jy"]) and item["flux_jy"] > 0]
    if len(usable) < 2:
        return None
    waves = np.asarray([item["wavelength_um"] for item in usable], dtype=float)
    fluxes = np.asarray([item["flux_jy"] for item in usable], dtype=float)
    if wavelength < waves.min() or wavelength > waves.max():
        return None
    return float(np.exp(np.interp(np.log(wavelength), np.log(waves), np.log(fluxes))))


def _latest_epsf_calibrations() -> dict[str, tuple[str, bytes]]:
    client = boto3.client(
        "s3", region_name="us-east-1",
        config=Config(signature_version=UNSIGNED, retries={"max_attempts": 4}),
    )
    candidates: dict[str, list[tuple[tuple[int, int, int], str]]] = defaultdict(list)
    paginator = client.get_paginator("list_objects_v2")
    pattern = re.compile(r"cal-epsf-v(\d+)-(\d{4})-(\d{3})")
    for page in paginator.paginate(Bucket=BUCKET, Prefix="dr1/epsf/"):
        for item in page.get("Contents", []):
            key = item["Key"]
            match = pattern.search(key)
            filename = key.rsplit("/", 1)[-1]
            detector_match = re.search(r"epsf_D([1-6])_spx_cal-epsf", filename)
            if not match or not detector_match or not filename.lower().endswith(".fits"):
                continue
            detector = f"D{detector_match.group(1)}"
            version, year, day = (int(match.group(i)) for i in (1, 2, 3))
            candidates[detector].append(((version, year, day), key))

    result = {}
    for detector in (f"D{i}" for i in range(1, 7)):
        if not candidates[detector]:
            continue
        _, key = max(candidates[detector], key=lambda item: item[0])
        payload = client.get_object(Bucket=BUCKET, Key=key)["Body"].read()
        result[detector] = (key, payload)
    return result


def _epsf_hdu(hdus: fits.HDUList):
    return next((h for h in hdus if str(h.name).upper() == "EPSF" and h.data is not None and getattr(h.data, "names", None)), None)


def _epsf_model_for_position(hdu, x_parent: float, y_parent: float):
    names = {name.upper(): name for name in hdu.data.names}
    required = {"XCENTER", "YCENTER", "EPSF"}
    if not required.issubset(names):
        raise ValueError(f"EPSF table lacks required columns: {sorted(required - set(names))}")
    xs = np.asarray(hdu.data[names["XCENTER"]], dtype=float)
    ys = np.asarray(hdu.data[names["YCENTER"]], dtype=float)
    row = int(np.argmin((xs - x_parent) ** 2 + (ys - y_parent) ** 2))
    model = np.asarray(hdu.data[names["EPSF"]][row], dtype=float)
    if model.ndim != 2 or not np.isfinite(model).any():
        raise ValueError("EPSF row is not a finite two-dimensional model.")
    return row, xs[row], ys[row], model


def _psf_metrics(model: np.ndarray, header: fits.Header) -> dict[str, Any]:
    clean = np.maximum(np.nan_to_num(model, nan=0.0), 0.0)
    total = float(clean.sum())
    if total <= 0:
        raise ValueError("EPSF model has no positive flux.")
    normalized = clean / total
    yy, xx = np.indices(normalized.shape, dtype=float)
    cx = float((normalized * xx).sum())
    cy = float((normalized * yy).sum())
    scale_x = max(1, int(header.get("OVSMPX", 5)))
    scale_y = max(1, int(header.get("OVSMPY", 5)))
    sigma_x = float(np.sqrt((normalized * (xx - cx) ** 2).sum())) / scale_x
    sigma_y = float(np.sqrt((normalized * (yy - cy) ** 2).sum())) / scale_y
    return {
        "shape": list(model.shape),
        "oversampling_x": scale_x, "oversampling_y": scale_y,
        "normalization_before_normalizing": total,
        "positive_pixel_fraction": float((model > 0).sum() / model.size),
        "moment_fwhm_x_native_pixels": 2.354820045 * sigma_x,
        "moment_fwhm_y_native_pixels": 2.354820045 * sigma_y,
        "moment_fwhm_note": "Second-moment Gaussian-equivalent width; not a pipeline-reported FWHM.",
    }


def _compare_embedded_to_calibration(science_hdus, calibration_payload: bytes, x_parent: float, y_parent: float):
    with fits.open(io.BytesIO(calibration_payload), memmap=False) as calibration_hdus:
        science_epsf = _epsf_hdu(science_hdus)
        calibration_epsf = _epsf_hdu(calibration_hdus)
        if science_epsf is None or calibration_epsf is None:
            return {"status": "NOT_AVAILABLE", "reason": "EPSF binary table missing from science cutout or calibration FITS."}
        _, sx, sy, science_model = _epsf_model_for_position(science_epsf, x_parent, y_parent)
        _, cx, cy, calibration_model = _epsf_model_for_position(calibration_epsf, x_parent, y_parent)
        if science_model.shape != calibration_model.shape:
            return {
                "status": "MISMATCH", "science_shape": list(science_model.shape),
                "calibration_shape": list(calibration_model.shape),
            }
        delta = science_model - calibration_model
        return {
            "status": "COMPARED",
            "science_zone_center": [float(sx), float(sy)],
            "calibration_zone_center": [float(cx), float(cy)],
            "max_absolute_pixel_difference": float(np.nanmax(np.abs(delta))),
            "rms_pixel_difference": float(np.sqrt(np.nanmean(delta ** 2))),
            "science_model_sum": float(np.nansum(science_model)),
            "calibration_model_sum": float(np.nansum(calibration_model)),
            "interpretation": "Numerical comparison of the embedded DR1 ePSF zone with the separately published official DR1 detector calibration file; this does not replace stellar residual analysis.",
        }


def _select_rows(frames: list[dict[str, Any]], max_per_detector: int):
    by_detector: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in frames:
        detector = row.get("detector")
        if row.get("release") == "DR1" and detector in {f"D{i}" for i in range(1, 7)}:
            by_detector[detector].append(row)
    selected = {}
    for detector in (f"D{i}" for i in range(1, 7)):
        rows = sorted(by_detector.get(detector, []), key=lambda row: row.get("observation_time_start") or "")
        if not rows:
            continue
        if len(rows) <= max_per_detector:
            selected[detector] = rows
        else:
            indices = np.linspace(0, len(rows) - 1, max_per_detector).round().astype(int)
            selected[detector] = [rows[int(index)] for index in sorted(set(indices))]
    return selected, {key: len(value) for key, value in by_detector.items()}


async def _download_cutout(url: str, ra: float, dec: float, radius: float) -> bytes:
    request_url = cutout_url(url, ra, dec, radius)
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(180, connect=20),
                follow_redirects=False,
                headers={"User-Agent": "TurtleMapping-SPHEREx-science-validation/1.0"},
            ) as client:
                response = await client.get(request_url)
                if response.status_code in {429, 500, 502, 503, 504} and attempt < 2:
                    await asyncio.sleep(0.5 * (2 ** attempt))
                    continue
                response.raise_for_status()
                payload = response.content
            if len(payload) > 30 * 1024 * 1024 or not payload.startswith((b"SIMPLE", b"XTENSION")):
                raise ValueError("IRSA cutout response is not a bounded FITS file.")
            return payload
        except httpx.HTTPError as exc:
            last_error = exc
            if attempt < 2:
                await asyncio.sleep(0.5 * (2 ** attempt))
    raise RuntimeError(
        f"IRSA cutout download failed after three bounded attempts: {type(last_error).__name__}"
    ) from last_error


def _epsf_residual_metrics(data, valid, variance, wcs, x, y, psf):
    """Measure real-image residuals around the fitted ePSF source; not a population PSF verdict."""
    if psf is None:
        return None
    radius = psf.shape[0] // 2
    x0, y0 = int(np.floor(x)) - radius, int(np.floor(y)) - radius
    x1, y1 = x0 + psf.shape[1], y0 + psf.shape[0]
    cx0, cx1 = max(0, x0), min(data.shape[1], x1)
    cy0, cy1 = max(0, y0), min(data.shape[0], y1)
    if cx0 >= cx1 or cy0 >= cy1:
        return None
    model = psf[cy0-y0:cy1-y0, cx0-x0:cx1-x0]
    yy, xx = np.mgrid[cy0:cy1, cx0:cx1]
    good = valid[cy0:cy1, cx0:cx1] & np.isfinite(model)
    weights = np.ones(model.shape, dtype=float)
    if variance is not None:
        var = variance[cy0:cy1, cx0:cx1]
        good &= np.isfinite(var) & (var > 0)
        weights = np.divide(1.0, var, out=np.zeros_like(var, dtype=float), where=good)
    if good.sum() < 12:
        return None
    solid_angle = advanced_science._pixel_solid_angles_sr(
        wcs, xx[good].astype(float), yy[good].astype(float)
    )
    psf_intensity = np.divide(
        model[good], solid_angle, out=np.zeros_like(solid_angle), where=solid_angle > 0
    )
    design = np.column_stack((psf_intensity, np.ones(good.sum()), xx[good]-x, yy[good]-y))
    values = data[cy0:cy1, cx0:cx1][good]
    weighted = design * np.sqrt(weights[good])[:, None]
    coefficients, _, _, _ = np.linalg.lstsq(
        weighted, values * np.sqrt(weights[good]), rcond=None
    )
    residual = values - design @ coefficients
    dof = max(1, int(good.sum()) - design.shape[1])
    result = {
        "pixels_used": int(good.sum()),
        "residual_rms_native_units": float(np.sqrt(np.mean(residual ** 2))),
        "residual_mad_sigma_native_units": float(
            1.4826 * np.median(np.abs(residual - np.median(residual)))
        ),
        "degrees_of_freedom": dof,
    }
    if variance is not None:
        result["reduced_chi_square"] = float(
            np.sum(residual ** 2 * weights[good]) / dof
        )
        standardized = residual / np.sqrt(variance[cy0:cy1, cx0:cx1][good])
        result["standardized_residual_median_abs"] = float(
            np.median(np.abs(standardized - np.median(standardized)))
        )

    # Preserve spatial structure instead of reducing the fit to one scalar.
    residual_image = np.full(model.shape, np.nan, dtype=float)
    residual_image[good] = residual
    radius_image = np.hypot(xx - x, yy - y)
    radial_profile = []
    for lower, upper in ((0.0, 2.0), (2.0, 4.0), (4.0, 6.0), (6.0, 8.0), (8.0, 10.0)):
        annulus = good & (radius_image >= lower) & (radius_image < upper)
        samples = residual_image[annulus]
        if samples.size:
            radial_profile.append({
                "radius_min_pixel": lower,
                "radius_max_pixel": upper,
                "pixels": int(samples.size),
                "median_native_units": float(np.median(samples)),
                "rms_native_units": float(np.sqrt(np.mean(samples ** 2))),
            })
    result["radial_residual_profile"] = radial_profile

    quadrant_medians = {}
    for label, selection in (
        ("x_negative_y_negative", (xx < x) & (yy < y)),
        ("x_negative_y_positive", (xx < x) & (yy >= y)),
        ("x_positive_y_negative", (xx >= x) & (yy < y)),
        ("x_positive_y_positive", (xx >= x) & (yy >= y)),
    ):
        samples = residual_image[good & selection]
        if samples.size:
            quadrant_medians[label] = float(np.median(samples))
    result["quadrant_residual_medians_native_units"] = quadrant_medians

    good_radius = radius_image[good]
    core = residual[good_radius < 2.5]
    wings = residual[good_radius >= 2.5]
    if variance is not None:
        # Mirrors the radius and normalized-residual form of the official
        # SPHEREx fit-quality diagnostic, but uses this script's single-source
        # ePSF + planar-background model rather than the production Tractor fit.
        aperture = good_radius < 2.5
        if np.any(aperture):
            result["fit_quality_2p5px_mean_abs_normalized_residual"] = float(
                np.mean(np.abs(standardized[aperture]))
            )
    result["core_to_wing_residual_rms_ratio"] = (
        float(np.sqrt(np.mean(core ** 2)) / np.sqrt(np.mean(wings ** 2)))
        if core.size and wings.size and np.mean(wings ** 2) > 0 else None
    )
    result["interpretation"] = (
        "Spatial residual diagnostics support triage only; radial/quadrant structure "
        "does not identify a unique cause or establish PSF calibration."
    )
    return result


def _analyze_cutout(payload: bytes, row: dict[str, Any], detector: str, calibration_payload: bytes | None,
                    ra: float, dec: float, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(payload)
    structural = inspect_product(out_path)
    sample = {
        "archive_id": row.get("archive_id"), "observation_id": row.get("observation_id"),
        "detector": detector, "release": row.get("release"),
        "source_url": row.get("source_url"), "retrieval_utc": datetime.now(timezone.utc).isoformat(),
        "sha256": structural["sha256"], "size_bytes": structural["size_bytes"],
        "hdu_names": structural.get("hdu_names"), "image_shape": structural.get("image_shape"),
        "structural_status": structural.get("structural_status"), "checks": structural.get("checks"),
    }
    with fits.open(io.BytesIO(payload), memmap=False, lazy_load_hdus=False) as hdus:
        image_hdu = next((h for h in hdus if str(h.name).upper() == "IMAGE" and h.data is not None), None)
        if image_hdu is None:
            raise ValueError("Official SPHEREx cutout has no IMAGE extension.")
        data = np.asarray(image_hdu.data, dtype=np.float64)
        wcs = WCS(image_hdu.header).celestial
        target = SkyCoord(ra=ra * u.deg, dec=dec * u.deg, frame="icrs")
        x_raw, y_raw = wcs.world_to_pixel(target)
        x, y = float(np.asarray(x_raw).item()), float(np.asarray(y_raw).item())
        if not (5 <= x < data.shape[1] - 5 and 5 <= y < data.shape[0] - 5):
            sample["source_fit_status"] = "OUTSIDE_SAFE_CUTOUT"
            return sample

        flags_hdu = next((h for h in hdus if str(h.name).upper() == "FLAGS" and h.data is not None), None)
        variance_hdu = next((h for h in hdus if str(h.name).upper() == "VARIANCE" and h.data is not None), None)
        flags = np.asarray(flags_hdu.data) if flags_hdu is not None and flags_hdu.data.shape == data.shape else np.zeros(data.shape, dtype=np.uint32)
        variance = np.asarray(variance_hdu.data, dtype=np.float64) if variance_hdu is not None and variance_hdu.data.shape == data.shape else None
        valid = np.isfinite(data) & advanced_science.quality_mask(flags)
        if variance is not None:
            valid &= np.isfinite(variance) & (variance > 0)
        background_mask = np.isfinite(data) & (flags == 0)

        embedded = _epsf_hdu(hdus)
        psf_header = embedded.header if embedded is not None else fits.Header()
        psf = advanced_science._native_epsf(hdus, image_hdu.header, float(x), float(y))
        if psf is None and calibration_payload is not None:
            with fits.open(io.BytesIO(calibration_payload), memmap=False) as cal:
                cal_epsf = _epsf_hdu(cal)
                if cal_epsf is not None:
                    combined = fits.HDUList([h.copy() for h in hdus] + [cal_epsf.copy()])
                    psf = advanced_science._native_epsf(combined, image_hdu.header, float(x), float(y))
                    combined.close()
        if psf is not None:
            fit = advanced_science._fit_epsf_flux(
                data, valid, variance, wcs, float(x), float(y), psf, background_mask
            )
            if fit:
                flux, uncertainty, background, used_pixels = fit
                sample["photometry"] = {
                    "flux_ujy": flux, "uncertainty_ujy": uncertainty,
                    "local_background_mjy_sr": background, "pixels_used": used_pixels,
                    "fit_snr": float(flux / uncertainty) if uncertainty > 0 else None,
                }
                if np.isfinite(flux) and np.isfinite(uncertainty) and flux > 0 and uncertainty > 0:
                    sample["source_fit_status"] = "MEASURED"
                else:
                    sample["source_fit_status"] = "FIT_DEGENERATE"
                sample["empirical_psf_residuals"] = _epsf_residual_metrics(
                    data, valid, variance, wcs, float(x), float(y), psf
                )
            else:
                sample["source_fit_status"] = "FIT_FAILED"
        else:
            sample["source_fit_status"] = "EPSF_NOT_AVAILABLE"

        off_source_controls = []
        if psf is not None:
            for label, dx, dy in (
                ("west_12px", -12, 0), ("east_12px", 12, 0),
                ("north_12px", 0, -12), ("south_12px", 0, 12),
            ):
                control_x, control_y = float(x + dx), float(y + dy)
                if not (5 <= control_x < data.shape[1] - 5 and 5 <= control_y < data.shape[0] - 5):
                    continue
                try:
                    control_psf = advanced_science._native_epsf(
                        hdus, image_hdu.header, control_x, control_y
                    )
                    if control_psf is None:
                        off_source_controls.append({
                            "position": label, "offset_pixels": [dx, dy],
                            "status": "EPSF_NOT_AVAILABLE",
                        })
                        continue
                    control_fit = advanced_science._fit_epsf_flux(
                        data, valid, variance, wcs, control_x, control_y,
                        control_psf, background_mask,
                    )
                    if not control_fit:
                        off_source_controls.append({
                            "position": label, "offset_pixels": [dx, dy],
                            "status": "FIT_FAILED",
                        })
                        continue
                    control_flux, control_uncertainty, control_background, control_pixels = control_fit
                    off_source_controls.append({
                        "position": label,
                        "offset_pixels": [dx, dy],
                        "status": "MEASURED",
                        "flux_ujy": float(control_flux),
                        "uncertainty_ujy": float(control_uncertainty),
                        "snr": (
                            float(control_flux / control_uncertainty)
                            if control_uncertainty > 0 else None
                        ),
                        "local_background_mjy_sr": float(control_background),
                        "pixels_used": int(control_pixels),
                    })
                except Exception as exc:
                    off_source_controls.append({
                        "position": label, "offset_pixels": [dx, dy],
                        "status": "CONTROL_FAILED",
                        "error": f"{type(exc).__name__}: {str(exc)[:160]}",
                    })
        sample["off_source_controls"] = off_source_controls

        try:
            wave, bandwidth, wave_source = advanced_science._wavelength_maps(hdus, data.shape)
            iy, ix = int(round(y)), int(round(x))
            if wave is not None and 0 <= iy < wave.shape[0] and 0 <= ix < wave.shape[1]:
                sample["wavelength"] = {
                    "center_um": float(wave[iy, ix]),
                    "width_um": float(bandwidth[iy, ix]) if bandwidth is not None else None,
                    "source": wave_source,
                }
            else:
                sample["wavelength"] = {"center_um": None, "width_um": None, "source": wave_source}
        except Exception as exc:
            sample["wavelength"] = {
                "center_um": None, "width_um": None,
                "source": "unavailable",
                "error": f"{type(exc).__name__}: {str(exc)[:200]}",
            }

        if embedded is not None:
            x_parent = 1 + float(x) - float(image_hdu.header.get("CRPIX1A", 1))
            y_parent = 1 + float(y) - float(image_hdu.header.get("CRPIX2A", 1))
            _, _, _, model = _epsf_model_for_position(embedded, x_parent, y_parent)
            sample["psf_metrics"] = _psf_metrics(model, embedded.header)
            if calibration_payload is not None:
                sample["psf_reference_comparison"] = _compare_embedded_to_calibration(
                    hdus, calibration_payload, x_parent, y_parent
                )
        else:
            sample["psf_metrics"] = None
            sample["psf_reference_comparison"] = {"status": "NOT_AVAILABLE", "reason": "No embedded EPSF table."}
    return sample


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ra", type=float, default=RA_DEFAULT)
    parser.add_argument("--dec", type=float, default=DEC_DEFAULT)
    parser.add_argument("--target", default="2MASS 21282814-0559310")
    parser.add_argument("--radius", type=float, default=0.05)
    parser.add_argument("--max-per-detector", type=int, default=2)
    parser.add_argument("--output", type=Path, default=Path("artifacts/live-science-campaign/report.json"))
    args = parser.parse_args()
    if not 0 <= args.ra < 360 or not -90 <= args.dec <= 90 or not 0 < args.radius <= 0.25:
        parser.error("Invalid ICRS position or search radius.")
    if not 1 <= args.max_per_detector <= 6:
        parser.error("--max-per-detector must be 1 through 6.")

    output = args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    root = output.parent
    report: dict[str, Any] = {
        "schema_version": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "campaign": "SPHEREx DR1 live six-detector science evidence",
        "target": {"name": args.target, "ra_deg": args.ra, "dec_deg": args.dec},
        "archive": "IRSA SIA2 / official SPHEREx DR1",
        "detector_coverage": {},
        "products": [],
        "catalogue_reference": {},
        "psf_reference_calibrations": {},
        "limitations": [
            "This is an automated live-data campaign, not independent scientific approval.",
            "Catalogue comparison interpolates 2MASS/AllWISE broad-band flux densities; it is a consistency diagnostic, not a bandpass-integrated calibration.",
            "ePSF comparison uses the separately published official DR1 detector calibration model and does not replace residual analysis against a population of isolated stars.",
            "Four offset ePSF fits per cutout are exploratory off-source controls; they may include real neighbouring sources and are not guaranteed blank sky.",
            "The campaign does not validate all releases, all sky regions, or all possible source morphologies.",
        ],
        "independent_scientific_reviewer": "NOT_PERFORMED",
        "scientific_validation": "NOT_PERFORMED",
    }

    try:
        frames, warnings = asyncio.run(search_irsa(args.ra, args.dec, args.radius, None, None, 200))
        report["archive_search"] = {"returned_rows": len(frames), "warnings": warnings}
        selected, counts = _select_rows(frames, args.max_per_detector)
        report["archive_search"]["dr1_rows_by_detector"] = counts
        missing = [f"D{i}" for i in range(1, 7) if f"D{i}" not in selected]
        report["detector_coverage"]["missing_detectors"] = missing
        if missing:
            raise RuntimeError(f"IRSA DR1 query at the selected target did not return all detectors: {missing}")

        calibrations = _latest_epsf_calibrations()
        report["psf_reference_calibrations"] = {
            detector: {"s3_key": key, "bytes": len(payload), "status": "DOWNLOADED"}
            for detector, (key, payload) in calibrations.items()
        }
        missing_cal = [f"D{i}" for i in range(1, 7) if f"D{i}" not in calibrations]
        if missing_cal:
            raise RuntimeError(f"Official DR1 ePSF reference calibration missing for {missing_cal}")

        try:
            catalog = asyncio.run(_catalog_reference(args.ra, args.dec))
            report["catalogue_reference"] = catalog
        except Exception as exc:
            catalog = {"catalogue_matches": {}, "reference_sed": [], "error": f"{type(exc).__name__}: {str(exc)[:240]}"}
            report["catalogue_reference"] = catalog
        samples = report["products"]
        for detector in (f"D{i}" for i in range(1, 7)):
            for index, row in enumerate(selected[detector]):
                try:
                    payload = asyncio.run(_download_cutout(row["source_url"], args.ra, args.dec, args.radius))
                    filename = f"{detector}_{index + 1}_{row.get('archive_id', 'observation')}.fits"
                    sample = _analyze_cutout(
                        payload, row, detector, calibrations[detector][1],
                        args.ra, args.dec, root / "fits" / filename,
                    )
                except Exception as exc:
                    sample = {
                        "detector": detector, "archive_id": row.get("archive_id"),
                        "source_fit_status": "DOWNLOAD_OR_ANALYSIS_FAILED",
                        "error": f"{type(exc).__name__}: {str(exc)[:240]}",
                    }
                samples.append(sample)
        report["products"] = samples
        covered = sorted({item["detector"] for item in samples if item.get("structural_status") == "PASS"})
        report["detector_coverage"]["structurally_validated"] = covered
        report["detector_coverage"]["status"] = "PASS" if covered == [f"D{i}" for i in range(1, 7)] else "INCOMPLETE"

        reference = catalog["reference_sed"]
        comparisons = []
        for sample in samples:
            phot = sample.get("photometry") or {}
            wave = (sample.get("wavelength") or {}).get("center_um")
            if sample.get("source_fit_status") != "MEASURED" or wave is None:
                continue
            reference_flux = _catalog_interpolate(reference, float(wave))
            if reference_flux is None or not np.isfinite(phot.get("flux_ujy", np.nan)):
                continue
            measured_jy = float(phot["flux_ujy"]) * 1e-6
            comparisons.append({
                "detector": sample["detector"], "archive_id": sample["archive_id"],
                "wavelength_um": float(wave), "measured_flux_jy": measured_jy,
                "catalogue_interpolated_flux_jy": reference_flux,
                "fractional_residual": measured_jy / reference_flux - 1.0,
                "fit_snr": phot.get("fit_snr"),
            })
        residual_summary = {}
        for detector in (f"D{i}" for i in range(1, 7)):
            values = [item["fractional_residual"] for item in comparisons if item["detector"] == detector]
            residual_summary[detector] = {
                "comparison_count": len(values),
                "median_fractional_residual": float(np.median(values)) if values else None,
                "maximum_absolute_fractional_residual": float(np.max(np.abs(values))) if values else None,
            }
        measured_by_detector = {
            detector: sum(1 for item in samples if item["detector"] == detector and item.get("source_fit_status") == "MEASURED")
            for detector in (f"D{i}" for i in range(1, 7))
        }
        report["photometry_fit_coverage"] = {
            "measured_fits": sum(measured_by_detector.values()),
            "degenerate_or_failed_fits": sum(1 for item in samples if item.get("source_fit_status") != "MEASURED"),
            "measured_by_detector": measured_by_detector,
        }
        residual_summary_by_detector = {}
        for detector in (f"D{i}" for i in range(1, 7)):
            residuals = [
                item["empirical_psf_residuals"] for item in samples
                if item.get("detector") == detector and item.get("empirical_psf_residuals")
            ]
            chi_values = [
                item["reduced_chi_square"] for item in residuals
                if item.get("reduced_chi_square") is not None
                and np.isfinite(item["reduced_chi_square"])
            ]
            residual_summary_by_detector[detector] = {
                "fit_count": len(residuals),
                "median_residual_rms_native_units": (
                    float(np.median([item["residual_rms_native_units"] for item in residuals]))
                    if residuals else None
                ),
                "median_reduced_chi_square": float(np.median(chi_values)) if chi_values else None,
            }
        psf_residual_review_flags = [
            f"{detector}: median reduced chi-square {metrics['median_reduced_chi_square']:.2f} exceeds the diagnostic triage level of 5; inspect variance calibration, PSF mismatch, crowding and background."
            for detector, metrics in residual_summary_by_detector.items()
            if metrics["median_reduced_chi_square"] is not None
            and metrics["median_reduced_chi_square"] > 5
        ]
        report["empirical_psf_residual_summary"] = {
            "per_detector": residual_summary_by_detector,
            "diagnostic_triage_level_reduced_chi_square": 5,
            "review_flags": psf_residual_review_flags,
            "interpretation": "Residuals are measured around this campaign's target fits only. A reduced chi-square above the diagnostic triage level is a review flag, not a predeclared scientific acceptance threshold. These results are not an isolated-star population or an independent PSF calibration verdict.",
        }
        off_source_records = [
            control for sample in samples for control in sample.get("off_source_controls", [])
        ]
        off_source_measured = [
            control for control in off_source_records if control.get("status") == "MEASURED"
        ]
        off_source_snrs = [
            float(control["snr"]) for control in off_source_measured
            if control.get("snr") is not None and np.isfinite(control["snr"])
        ]
        report["off_source_control_diagnostic"] = {
            "attempt_count": len(off_source_records),
            "measurement_count": len(off_source_measured),
            "failed_or_unavailable_count": len(off_source_records) - len(off_source_measured),
            "median_absolute_snr": (
                float(np.median(np.abs(off_source_snrs))) if off_source_snrs else None
            ),
            "above_5sigma_count": sum(abs(value) >= 5 for value in off_source_snrs),
            "interpretation": "Offset PSF fits test local false-positive/background behaviour. A high-SNR control may be a real neighbouring source; controls are not certified blank sky and require visual/catalogue review.",
        }
        report["catalogue_photometry_comparison"] = {
            "status": "MEASURED_PARTIAL_BAND_COVERAGE" if comparisons else "NOT_AVAILABLE",
            "measurement_count": len(comparisons),
            "per_detector_summary": residual_summary,
            "comparisons": comparisons,
            "interpretation": "2MASS/AllWISE effective-wavelength interpolation is only a broad-band SED consistency diagnostic. D1 lies below the shortest reference band; one D6 point falls within W2 and longer D6 points are not extrapolated. Review bandpass response, variability, crowding, background and catalogue uncertainties before setting scientific acceptance.",
        }
        psf_comparisons = [
            item.get("psf_reference_comparison", {})
            for item in samples if item.get("psf_reference_comparison", {}).get("status") == "COMPARED"
        ]
        report["psf_reference_comparison"] = {
            "status": "COMPARED" if len({item["detector"] for item in samples if item.get("psf_reference_comparison", {}).get("status") == "COMPARED"}) == 6 else "INCOMPLETE",
            "comparison_count": len(psf_comparisons),
            "per_detector": {
                detector: [
                    item["psf_reference_comparison"]
                    for item in samples if item["detector"] == detector and item.get("psf_reference_comparison", {}).get("status") == "COMPARED"
                ]
                for detector in (f"D{i}" for i in range(1, 7))
            },
        }
        core_checks_pass = core_campaign_checks_pass(
            report["detector_coverage"]["status"],
            report["psf_reference_comparison"]["status"],
            measured_by_detector,
        )
        report["overall_automated_status"] = (
            "PASS_WITH_REVIEW_FLAGS"
            if core_checks_pass and psf_residual_review_flags
            else "PASS" if core_checks_pass
            else "INCOMPLETE"
        )
        report["scientific_review_flags"] = psf_residual_review_flags
    except Exception as exc:
        report["overall_automated_status"] = "FAIL"
        report["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        output.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=_json_value) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2, ensure_ascii=False, default=_json_value))
        print(f"Science campaign report written to: {output}")

    return 0 if report.get("overall_automated_status") in {"PASS", "PASS_WITH_REVIEW_FLAGS"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
