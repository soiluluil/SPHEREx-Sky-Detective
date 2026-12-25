#!/usr/bin/env python3
"""Compare a real SPHEREx campaign's fitted fluxes with a CALSPEC SED.

The target identity/coordinates are checked before comparison. For each
measurement, the closest official 68-subchannel middle-pixel response curve is
selected by its weighted center, shifted to the local CWAVE center, and
integrated without extrapolation. Results are diagnostics, not calibration
acceptance or independent scientific sign-off.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from astropy import units as u
from astropy.coordinates import SkyCoord

from validate_bandpass_photometry import (
    integrate_bandpass_fnu,
    load_reference_spectrum,
    load_response_curves,
)


def _select_response(curves: dict, band: int, target_center_um: float):
    candidates = []
    for subchannel, (wave, response, member) in curves.items():
        denominator = float(np.trapezoid(response, wave))
        if denominator <= 0:
            continue
        center = float(np.trapezoid(wave * response, wave) / denominator)
        candidates.append((abs(center - target_center_um), subchannel, wave, response, member, center))
    if not candidates:
        raise ValueError(f"No official 68-channel middle-pixel responses found for Band {band}.")
    candidates.sort(key=lambda item: item[0])
    best = candidates[0]
    centers = np.asarray([item[5] for item in candidates], dtype=float)
    spacing = float(np.median(np.diff(np.sort(centers)))) if centers.size > 1 else 0.0
    if spacing > 0 and best[0] > spacing * 0.75:
        raise ValueError(
            f"Measured CWAVE {target_center_um:.6f} um is not close to a Band {band} "
            "fiducial channel center; check detector/channel mapping."
        )
    return best


def _select_response_across_bands(curves_by_band: dict[int, dict], target_center_um: float):
    """Choose the nearest official channel across all six wavelength bands.

    Detector IDs are not a safe proxy for the SPHEREx wavelength band. The
    measured CWAVE and the official response curves determine the band.
    """
    candidates = []
    spacings = {}
    for band, curves in curves_by_band.items():
        centers = []
        for subchannel, (wave, response, member) in curves.items():
            denominator = float(np.trapezoid(response, wave))
            if denominator <= 0:
                continue
            center = float(np.trapezoid(wave * response, wave) / denominator)
            centers.append((center, subchannel, wave, response, member))
        if not centers:
            continue
        ordered = np.sort(np.asarray([item[0] for item in centers], dtype=float))
        spacing = float(np.median(np.diff(ordered))) if ordered.size > 1 else 0.0
        spacings[band] = spacing
        for center, subchannel, wave, response, member in centers:
            candidates.append((abs(center - target_center_um), band, subchannel, wave, response, member, center))
    if not candidates:
        raise ValueError("No official 68-subchannel middle-pixel responses found across Bands 1-6.")
    candidates.sort(key=lambda item: item[0])
    best = candidates[0]
    spacing = spacings[best[1]]
    if spacing > 0 and best[0] > spacing * 0.75:
        raise ValueError(
            f"Measured CWAVE {target_center_um:.6f} um is not close to any Band 1-6 "
            "fiducial channel center; check detector/channel mapping and wavelength metadata."
        )
    return best[1:]


def _comparison_status(comparison_count: int, failed_count: int) -> str:
    if comparison_count <= 0:
        return "NO_COMPARISONS"
    if failed_count > 0:
        return "PARTIAL_WITH_FAILURES"
    return "DIAGNOSTIC_ONLY"


def build_report(campaign: dict, reference_csv: Path, response_tar: Path, *,
                 expected_target: str, expected_ra: float, expected_dec: float,
                 max_separation_arcsec: float = 2.0) -> dict:
    target = campaign.get("target") or {}
    name = str(target.get("name", ""))
    if expected_target.casefold() not in name.casefold():
        raise ValueError(f"Campaign target {name!r} does not identify {expected_target!r}.")
    if "ra_deg" not in target or "dec_deg" not in target:
        raise ValueError("Campaign report is missing target coordinates.")
    actual = SkyCoord(float(target["ra_deg"]) * u.deg, float(target["dec_deg"]) * u.deg)
    expected = SkyCoord(expected_ra * u.deg, expected_dec * u.deg)
    separation = float(actual.separation(expected).arcsec)
    if separation > max_separation_arcsec:
        raise ValueError(
            f"Campaign target is {separation:.3f} arcsec from the expected standard; "
            "refusing a possibly mismatched reference SED."
        )

    sed_wave, sed_flux = load_reference_spectrum(reference_csv)
    cache = {}
    curves_by_band = {
        band: load_response_curves(response_tar, band=band, resolution=68, response_kind="Cent")
        for band in range(1, 7)
    }
    comparisons = []
    failures = []
    for sample in campaign.get("products", []):
        if sample.get("source_fit_status") != "MEASURED":
            continue
        detector = str(sample.get("detector", ""))
        archive_id = sample.get("archive_id")
        if len(detector) != 2 or detector[0] != "D" or detector[1] not in "123456":
            failures.append({
                "detector": detector, "archive_id": archive_id,
                "error": "ValueError: measured source fit has an invalid detector identifier.",
            })
            continue
        wavelength = (sample.get("wavelength") or {}).get("center_um")
        photometry = sample.get("photometry") or {}
        measured_ujy = photometry.get("flux_ujy")
        uncertainty_ujy = photometry.get("uncertainty_ujy")
        if wavelength is None or measured_ujy is None:
            missing = "wavelength center" if wavelength is None else "measured flux"
            failures.append({
                "detector": detector, "archive_id": archive_id,
                "error": f"ValueError: measured source fit is missing {missing}.",
            })
            continue
        try:
            center = float(wavelength)
            measured_jy = float(measured_ujy) * 1e-6
            if not np.isfinite(center) or center <= 0 or not np.isfinite(measured_jy) or measured_jy <= 0:
                raise ValueError("Measured wavelength/flux is not finite and positive.")
            key = round(center, 5)
            if key not in cache:
                cache[key] = _select_response_across_bands(curves_by_band, center)
            band, subchannel, response_wave, response, response_file, native_center = cache[key]
            integrated = integrate_bandpass_fnu(
                sed_wave, sed_flux, response_wave, response,
                target_center_um=center,
            )
            residual = measured_jy / integrated["bandpass_averaged_fnu_jy"] - 1.0
            uncertainty_jy = (
                float(uncertainty_ujy) * 1e-6
                if uncertainty_ujy is not None and float(uncertainty_ujy) > 0 else None
            )
            comparisons.append({
                "detector": detector,
                "band": band,
                "subchannel_68": subchannel,
                "archive_id": sample.get("archive_id"),
                "wavelength_um": center,
                "native_response_center_um": native_center,
                "response_file": response_file,
                "measured_flux_jy": measured_jy,
                "measured_uncertainty_jy": uncertainty_jy,
                "calspec_bandpass_fnu_jy": integrated["bandpass_averaged_fnu_jy"],
                "fractional_residual": residual,
                "residual_sigma_using_measurement_error_only": (
                    (measured_jy - integrated["bandpass_averaged_fnu_jy"]) / uncertainty_jy
                    if uncertainty_jy else None
                ),
                "fit_snr": photometry.get("fit_snr"),
                "response_support_um": integrated["response_support_um"],
                "extrapolation": "none",
            })
        except Exception as exc:
            failures.append({
                "detector": detector, "archive_id": sample.get("archive_id"),
                "error": f"{type(exc).__name__}: {str(exc)[:220]}",
            })

    per_detector = {}
    for detector in (f"D{i}" for i in range(1, 7)):
        values = [item["fractional_residual"] for item in comparisons if item["detector"] == detector]
        per_detector[detector] = {
            "comparison_count": len(values),
            "median_fractional_residual": float(np.median(values)) if values else None,
            "median_absolute_deviation": (
                float(np.median(np.abs(np.asarray(values) - np.median(values)))) if values else None
            ),
        }

    return {
        "schema_version": 1,
        "status": _comparison_status(len(comparisons), len(failures)),
        "target": {
            "name": name, "ra_deg": float(target["ra_deg"]),
            "dec_deg": float(target["dec_deg"]),
            "separation_from_expected_standard_arcsec": separation,
        },
        "reference_sed": {
            "file": reference_csv.name,
            "sha256": hashlib.sha256(reference_csv.read_bytes()).hexdigest(),
            "samples": int(sed_wave.size),
            "coverage_um": [float(sed_wave[0]), float(sed_wave[-1])],
        },
        "response_delivery": {
            "file": response_tar.name,
            "sha256": hashlib.sha256(response_tar.read_bytes()).hexdigest(),
            "response_kind": "Cent",
            "resolution": 68,
        },
        "comparison_count": len(comparisons),
        "failed_comparison_count": len(failures),
        "per_detector": per_detector,
        "comparisons": comparisons,
        "failures": failures,
        "limitations": [
            "This compares selected fitted fluxes with the CALSPEC reference SED through fiducial laboratory response curves; it is a diagnostic, not a replacement for the official pipeline calibration model.",
            "The reported measurement-only sigma omits CALSPEC model uncertainty, response-curve uncertainty, correlated image noise, crowding, background and selection effects.",
            "Only campaign observations that passed the source-fit path are compared; exclusions and failed fits remain in the report.",
            "The campaign target must be an actual observation of the named CALSPEC standard at the expected coordinates.",
            "No acceptance threshold is inferred from the observed residuals. Qualified independent astronomy review is still required.",
        ],
        "independent_scientific_reviewer": "NOT_PERFORMED",
        "scientific_acceptance": "NOT_PERFORMED",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-report", required=True, type=Path)
    parser.add_argument("--reference-csv", required=True, type=Path)
    parser.add_argument("--response-tar", required=True, type=Path)
    parser.add_argument("--expected-target", default="GD153")
    parser.add_argument("--expected-ra", type=float, default=194.2593757424)
    parser.add_argument("--expected-dec", type=float, default=22.0298202283)
    parser.add_argument("--max-separation-arcsec", type=float, default=2.0)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    campaign = json.loads(args.campaign_report.read_text(encoding="utf-8"))
    report = build_report(
        campaign, args.reference_csv, args.response_tar,
        expected_target=args.expected_target, expected_ra=args.expected_ra,
        expected_dec=args.expected_dec,
        max_separation_arcsec=args.max_separation_arcsec,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "DIAGNOSTIC_ONLY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
