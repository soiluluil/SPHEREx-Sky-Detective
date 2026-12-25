#!/usr/bin/env python3
"""Convert an STScI CALSPEC FITS spectrum to the validator's F_nu CSV format.

CALSPEC is an HST absolute-flux standard library. This utility preserves the
source checksum and FITS provenance, converts the FITS table's wavelength and
flux units with Astropy, and refuses spectra that do not cover the requested
wavelength interval. It does not establish that a chosen star was observed by
SPHEREx or that its CALSPEC segment is appropriate for a calibration claim.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from astropy import units as u
from astropy.io import fits


def convert_calspec(input_fits: Path, output_csv: Path, *, min_um: float = 0.75,
                    max_um: float = 5.0) -> dict:
    if not input_fits.is_file():
        raise FileNotFoundError(input_fits)
    if not (0 < min_um < max_um):
        raise ValueError("Coverage bounds must be positive and increasing.")

    with fits.open(input_fits, memmap=False, checksum=True) as hdus:
        selected = None
        for hdu in hdus:
            columns = getattr(getattr(hdu, "columns", None), "names", None) or []
            lookup = {str(name).strip().upper(): name for name in columns}
            if "WAVELENGTH" in lookup and "FLUX" in lookup and hdu.data is not None:
                selected = (hdu, lookup["WAVELENGTH"], lookup["FLUX"])
                break
        if selected is None:
            raise ValueError("No CALSPEC binary table with WAVELENGTH and FLUX columns was found.")

        hdu, wave_name, flux_name = selected
        wave_column = hdu.columns[wave_name]
        flux_column = hdu.columns[flux_name]
        raw_wave_unit = str(wave_column.unit or "Angstrom").strip()
        raw_flux_unit = str(flux_column.unit or "FLAM").strip()
        wave_unit = u.AA if raw_wave_unit.upper() in {"A", "ANGSTROMS", "ANGSTROM"} else u.Unit(raw_wave_unit)
        normalized_flux_unit = raw_flux_unit.upper().replace(" ", "")
        if normalized_flux_unit in {
            "FLAM", "ERG/S/CM2/ANGSTROM", "ERGS/CM2/S/A",
            "ERGCM-2S-1ANGSTROM-1", "ERG/S/CM^2/ANGSTROM",
        }:
            flux_unit = u.erg / (u.s * u.cm**2 * u.AA)
        else:
            flux_unit = u.Unit(raw_flux_unit)
        wavelength = np.asarray(hdu.data[wave_name], dtype=float) * wave_unit
        flux_lambda = np.asarray(hdu.data[flux_name], dtype=float) * flux_unit
        wavelength_um = wavelength.to_value(u.um)
        flux_nu_jy = flux_lambda.to_value(u.Jy, equivalencies=u.spectral_density(wavelength))
        provenance = {
            "object": str(hdu.header.get("OBJECT", hdus[0].header.get("OBJECT", ""))).strip(),
            "telescope": str(hdu.header.get("TELESCOP", hdus[0].header.get("TELESCOP", ""))).strip(),
            "instrument": str(hdu.header.get("INSTRUME", "")).strip(),
            "extname": str(hdu.name),
            "source_wavelength_column_unit": raw_wave_unit,
            "source_flux_column_unit": raw_flux_unit,
            "interpreted_wavelength_unit": str(wave_unit),
            "interpreted_flux_unit": str(flux_unit),
            "source_header_history": [str(x) for x in hdu.header.get("HISTORY", [])],
        }

    valid = np.isfinite(wavelength_um) & np.isfinite(flux_nu_jy) & (wavelength_um > 0) & (flux_nu_jy > 0)
    wavelength_um = wavelength_um[valid]
    flux_nu_jy = flux_nu_jy[valid]
    order = np.argsort(wavelength_um)
    wavelength_um = wavelength_um[order]
    flux_nu_jy = flux_nu_jy[order]
    if wavelength_um.size < 3 or np.any(np.diff(wavelength_um) <= 0):
        raise ValueError("CALSPEC spectrum must contain at least three unique positive samples.")
    if wavelength_um[0] > min_um or wavelength_um[-1] < max_um:
        raise ValueError(
            f"Reference SED covers {wavelength_um[0]:.6g}–{wavelength_um[-1]:.6g} um; "
            f"the requested {min_um}–{max_um} um interval is not fully covered. "
            "Do not extrapolate or silently splice a model spectrum."
        )

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["wavelength_um", "fnu_jy"])
        writer.writerows(zip(wavelength_um.tolist(), flux_nu_jy.tolist()))

    report = {
        "source_file": input_fits.name,
        "source_sha256": hashlib.sha256(input_fits.read_bytes()).hexdigest(),
        "output_file": output_csv.name,
        "output_sha256": hashlib.sha256(output_csv.read_bytes()).hexdigest(),
        "samples": int(wavelength_um.size),
        "coverage_um": [float(wavelength_um[0]), float(wavelength_um[-1])],
        "required_coverage_um": [min_um, max_um],
        "conversion": "F_lambda to F_nu using Astropy spectral_density equivalency",
        "provenance": provenance,
        "scientific_status": "REFERENCE_SED_PREPARED_REQUIRES_TARGET_MATCH_AND_REVIEW",
    }
    output_csv.with_suffix(output_csv.suffix + ".json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-fits", required=True, type=Path)
    parser.add_argument("--output-csv", required=True, type=Path)
    parser.add_argument("--min-um", type=float, default=0.75)
    parser.add_argument("--max-um", type=float, default=5.0)
    args = parser.parse_args()
    print(json.dumps(convert_calspec(
        args.input_fits, args.output_csv, min_um=args.min_um, max_um=args.max_um
    ), indent=2))


if __name__ == "__main__":
    main()
