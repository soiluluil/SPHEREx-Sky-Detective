#!/usr/bin/env python3
"""Integrate a high-resolution reference SED through an official SPHEREx response curve.

This computes a bandpass-averaged F_nu diagnostic. It does not by itself perform
absolute calibration or validate a catalogue/source SED.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import tarfile
from pathlib import Path, PurePosixPath

import numpy as np


def _strict_curve(wavelength, values, label: str):
    wave = np.asarray(wavelength, dtype=float)
    signal = np.asarray(values, dtype=float)
    if wave.ndim != 1 or signal.ndim != 1 or wave.size != signal.size or wave.size < 3:
        raise ValueError(f"{label} must contain at least three paired samples.")
    if not np.isfinite(wave).all() or not np.isfinite(signal).all():
        raise ValueError(f"{label} contains non-finite samples.")
    order = np.argsort(wave)
    wave, signal = wave[order], signal[order]
    if np.any(np.diff(wave) <= 0):
        raise ValueError(f"{label} wavelengths must be unique and strictly increasing.")
    return wave, signal


def load_response_curves(tar_path: Path, *, band: int,
                         resolution: int = 68, response_kind: str = "Cent"):
    """Load all available middle-pixel/mean-all-pixel curves for one band in one tar pass."""
    if band not in range(1, 7):
        raise ValueError("band must be between 1 and 6.")
    if resolution not in {17, 34, 51, 68}:
        raise ValueError("resolution must be 17, 34, 51, or 68.")
    if response_kind not in {"Cent", "Allpix"}:
        raise ValueError("response_kind must be Cent or Allpix.")

    folder = "MiddlePixel" if response_kind == "Cent" else "MeanAllPixel"
    directory = f"/{folder}/SubChannel{resolution}/Band{band}/"
    pattern = re.compile(
        rf"FiducialSpec.*Band\s*{band}.*SubCh0*(\d+)(?=\D|$).*{response_kind}\.csv$",
        re.IGNORECASE,
    )
    curves = {}
    with tarfile.open(tar_path, mode="r:*") as archive:
        for member in archive.getmembers():
            if not member.isfile() or directory not in ("/" + member.name):
                continue
            match = pattern.search(PurePosixPath(member.name).name)
            if not match:
                continue
            subchannel = int(match.group(1))
            if subchannel not in range(1, resolution + 1):
                continue
            stream = archive.extractfile(member)
            if stream is None:
                raise ValueError(f"Unable to read response curve {member.name}.")
            text = io.TextIOWrapper(stream, encoding="utf-8-sig", newline="")
            reader = csv.DictReader(text)
            if not reader.fieldnames:
                raise ValueError(f"Response CSV {member.name} has no header.")
            normalized = {name.strip().lower().replace(" ", "").replace("_", ""): name for name in reader.fieldnames}
            wave_key = next((normalized[k] for k in ("wavelengthum", "wavelength") if k in normalized), None)
            response_key = next((normalized[k] for k in ("normtransmission", "transmission", "response") if k in normalized), None)
            if not wave_key or not response_key:
                raise ValueError(f"Unexpected response CSV columns in {member.name}: {reader.fieldnames}")
            rows = list(reader)
            wave = [float(row[wave_key]) for row in rows]
            response = [float(row[response_key]) for row in rows]
            wave, response = _strict_curve(wave, response, "SPHEREx response curve")
            peak = float(np.max(response))
            if peak <= 0:
                continue
            # IRSA's sampled fiducial response CSVs contain small negative
            # interpolation/ringing values around the baseline. Throughput is
            # physical and cannot be negative: clip only values within 2% of
            # the positive peak. Larger negative excursions are rejected.
            negative_floor = -0.02 * peak
            if float(np.min(response)) < negative_floor:
                raise ValueError(
                    f"Response has negative excursions below 2% of peak: {member.name}"
                )
            response = np.maximum(response, 0.0)
            if not np.any(response > 0):
                continue
            if subchannel in curves:
                raise ValueError(f"Duplicate Band {band} SubChannel {subchannel} response files.")
            curves[subchannel] = (wave, response, member.name)
    return curves


def load_response_curve(tar_path: Path, *, band: int, subchannel: int,
                        resolution: int = 68, response_kind: str = "Cent"):
    """Read one IRSA MiddlePixel/MeanAllPixel fiducial CSV from the published tar."""
    if subchannel not in range(1, resolution + 1):
        raise ValueError("subchannel must fit the selected resolution.")
    curves = load_response_curves(
        tar_path, band=band, resolution=resolution, response_kind=response_kind
    )
    if subchannel not in curves:
        raise ValueError(
            f"Expected one {response_kind} response for Band {band}, "
            f"SubChannel{resolution}, channel {subchannel}; found 0."
        )
    return curves[subchannel]


def integrate_bandpass_fnu(spectrum_wavelength_um, spectrum_fnu_jy,
                           response_wavelength_um, response_transmission,
                           *, target_center_um: float | None = None):
    """Compute ∫T(λ)Fν(λ)dλ / ∫T(λ)dλ without extrapolating the reference SED.

    For an individual source measurement, use the official middle-pixel (Cent)
    curve. Shift its wavelength axis to the measured local CWAVE center when
    appropriate; do not use an all-pixel average unless combining channel samples.
    """
    sed_wave, sed_flux = _strict_curve(
        spectrum_wavelength_um, spectrum_fnu_jy, "Reference spectrum"
    )
    response_wave, response = _strict_curve(
        response_wavelength_um, response_transmission, "Response curve"
    )
    if np.any(sed_flux <= 0):
        raise ValueError("Reference F_nu samples must be positive for this log-safe SED input.")
    if np.any(response < 0) or not np.any(response > 0):
        raise ValueError("Response transmission must be non-negative and not identically zero.")

    native_center = float(np.trapezoid(response_wave * response, response_wave) / np.trapezoid(response, response_wave))
    shifted_wave = response_wave.copy()
    if target_center_um is not None:
        center = float(target_center_um)
        if not np.isfinite(center) or center <= 0:
            raise ValueError("target_center_um must be a finite positive wavelength.")
        shifted_wave += center - native_center

    active = response > 0
    required_min, required_max = float(shifted_wave[active].min()), float(shifted_wave[active].max())
    if sed_wave[0] > required_min or sed_wave[-1] < required_max:
        raise ValueError(
            "Reference spectrum does not cover the full non-zero response support; "
            "extrapolation is intentionally disabled."
        )

    sampled_fnu = np.interp(shifted_wave, sed_wave, sed_flux)
    denominator = float(np.trapezoid(response, shifted_wave))
    if not np.isfinite(denominator) or denominator <= 0:
        raise ValueError("Response integral is not positive.")
    integrated = float(np.trapezoid(response * sampled_fnu, shifted_wave) / denominator)
    effective_wavelength = float(
        np.trapezoid(shifted_wave * response, shifted_wave) / denominator
    )
    return {
        "bandpass_averaged_fnu_jy": integrated,
        "effective_wavelength_um": effective_wavelength,
        "native_response_center_um": native_center,
        "applied_center_shift_um": float(shifted_wave[0] - response_wave[0]),
        "response_support_um": [required_min, required_max],
        "integration_method": "trapezoidal integral of F_nu(lambda) weighted by normalized transmission",
        "extrapolation": "none",
    }


def load_reference_spectrum(path: Path):
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames:
            raise ValueError("Reference spectrum CSV has no header.")
        normalized = {name.strip().lower().replace(" ", "").replace("_", ""): name for name in reader.fieldnames}
        wave_key = next((normalized[k] for k in ("wavelengthum", "wavelength") if k in normalized), None)
        flux_key = next((normalized[k] for k in ("fnujy", "fluxdensityjy", "fluxjy") if k in normalized), None)
        if not wave_key or not flux_key:
            raise ValueError("Reference CSV requires wavelength_um and fnu_jy columns.")
        rows = list(reader)
    return _strict_curve(
        [float(row[wave_key]) for row in rows],
        [float(row[flux_key]) for row in rows],
        "Reference spectrum",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--response-tar", required=True, type=Path)
    parser.add_argument("--spectrum-csv", required=True, type=Path,
                        help="High-resolution reference SED with wavelength_um,fnu_jy columns.")
    parser.add_argument("--band", required=True, type=int, choices=range(1, 7))
    parser.add_argument("--subchannel", required=True, type=int)
    parser.add_argument("--resolution", type=int, choices=(17, 34, 51, 68), default=68)
    parser.add_argument("--response-kind", choices=("Cent", "Allpix"), default="Cent")
    parser.add_argument("--target-center-um", type=float)
    parser.add_argument("--output", type=Path, default=Path("artifacts/bandpass-photometry.json"))
    args = parser.parse_args()

    response_wave, response, response_path = load_response_curve(
        args.response_tar, band=args.band, subchannel=args.subchannel,
        resolution=args.resolution, response_kind=args.response_kind,
    )
    sed_wave, sed_flux = load_reference_spectrum(args.spectrum_csv)
    result = integrate_bandpass_fnu(
        sed_wave, sed_flux, response_wave, response,
        target_center_um=args.target_center_um,
    )
    result.update({
        "band": args.band, "subchannel": args.subchannel,
        "resolution": args.resolution, "response_kind": args.response_kind,
        "response_file": response_path,
        "response_tar_sha256": hashlib.sha256(args.response_tar.read_bytes()).hexdigest(),
        "reference_spectrum_file": str(args.spectrum_csv),
        "reference_spectrum_sha256": hashlib.sha256(args.spectrum_csv.read_bytes()).hexdigest(),
        "reference_spectrum_samples": int(sed_wave.size),
        "scientific_validation": "DIAGNOSTIC_ONLY_REQUIRES_REVIEW",
    })
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
