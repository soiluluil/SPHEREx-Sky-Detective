#!/usr/bin/env python3
"""Structurally validate a batch of local SPHEREx FITS products.

This tool checks file integrity, image/WCS metadata, units, and the presence and
basic numerical health of quality/variance/wavelength planes. It does NOT
validate instrument calibration, photometric accuracy, PSF fidelity, or science
claims. Those require official reference products and an independent reviewer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from astropy import units as u
from astropy.io import fits
from astropy.wcs import WCS

SCIENCE_NAMES = {"IMAGE", "SCI", "PRIMARY"}
FLAG_NAMES = {"FLAGS", "DQ", "MASK"}
VARIANCE_NAMES = {"VARIANCE", "VAR", "UNCERTAINTY"}
WAVELENGTH_NAMES = {"CWAVE", "WAVELENGTH", "WAVE", "WCS-WAVE"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _named_image(hdus: fits.HDUList, names: set[str]):
    return next(
        (
            hdu for hdu in hdus
            if hdu.data is not None
            and getattr(hdu.data, "ndim", 0) == 2
            and str(hdu.name).upper() in names
        ),
        None,
    )


def inspect_product(path: Path) -> dict[str, Any]:
    result: dict[str, Any] = {
        "path": str(path),
        "sha256": sha256_file(path),
        "size_bytes": path.stat().st_size,
        "checks": {},
        "limitations": [
            "Structural checks are not instrument calibration validation.",
            "FLAGS bit meanings are not inferred from numeric values.",
            "WCS round-trip consistency does not establish absolute astrometric accuracy.",
            "Wavelength plane presence does not establish spectral calibration accuracy.",
        ],
    }
    with fits.open(path, memmap=False, lazy_load_hdus=False, checksum=True) as hdus:
        image = _named_image(hdus, SCIENCE_NAMES)
        if image is None:
            image = next(
                (hdu for hdu in hdus if hdu.data is not None and getattr(hdu.data, "ndim", 0) == 2),
                None,
            )
        if image is None:
            raise ValueError("No two-dimensional image plane found.")

        data = np.asarray(image.data)
        finite_fraction = float(np.isfinite(data).sum() / data.size) if data.size else 0.0
        result.update({
            "hdu_names": [str(hdu.name).upper() for hdu in hdus],
            "image_hdu": str(image.name).upper(),
            "image_shape": list(data.shape),
            "image_dtype": str(data.dtype),
            "finite_pixel_fraction": finite_fraction,
            "image_unit": image.header.get("BUNIT"),
        })
        result["checks"]["image_plane"] = "PASS" if data.ndim == 2 and data.size and finite_fraction > 0 else "FAIL"

        unit_text = image.header.get("BUNIT")
        if unit_text:
            try:
                parsed = u.Unit(str(unit_text))
                target = u.Unit("MJy / sr")
                result["unit_convertible_to_MJy_sr"] = bool(parsed.is_equivalent(target))
                result["checks"]["surface_brightness_unit"] = "PASS" if parsed.is_equivalent(target) else "REVIEW"
            except Exception:
                result["unit_convertible_to_MJy_sr"] = False
                result["checks"]["surface_brightness_unit"] = "REVIEW"
        else:
            result["unit_convertible_to_MJy_sr"] = None
            result["checks"]["surface_brightness_unit"] = "NOT_AVAILABLE"

        try:
            celestial = WCS(image.header, fobj=hdus).celestial
            if not celestial.has_celestial:
                raise ValueError("No celestial WCS axes.")
            x = (data.shape[1] - 1) / 2
            y = (data.shape[0] - 1) / 2
            world = celestial.pixel_to_world(x, y)
            x_back, y_back = celestial.world_to_pixel(world)
            roundtrip = float(np.hypot(float(x_back) - x, float(y_back) - y))
            result["wcs"] = {
                "center_ra_deg": float(world.ra.deg),
                "center_dec_deg": float(world.dec.deg),
                "center_roundtrip_error_pixel": roundtrip,
            }
            result["checks"]["celestial_wcs"] = "PASS" if np.isfinite(roundtrip) and roundtrip <= 1e-3 else "REVIEW"
        except Exception as exc:
            result["wcs_error"] = f"{type(exc).__name__}: {exc}"
            result["checks"]["celestial_wcs"] = "FAIL"

        flags = _named_image(hdus, FLAG_NAMES)
        if flags is not None and flags.data.shape == data.shape:
            values, counts = np.unique(np.asarray(flags.data), return_counts=True)
            result["flags"] = {
                "hdu": str(flags.name).upper(),
                "unique_values": [int(value) for value in values[:64]],
                "counts_for_listed_values": [int(count) for count in counts[:64]],
                "unique_value_count": int(values.size),
                "interpretation": "Not decoded; compare with official release documentation.",
            }
            result["checks"]["flags_plane"] = "PASS"
        else:
            result["flags"] = None
            result["checks"]["flags_plane"] = "NOT_AVAILABLE"

        variance = _named_image(hdus, VARIANCE_NAMES)
        if variance is not None and variance.data.shape == data.shape:
            var = np.asarray(variance.data, dtype=np.float64)
            valid_var = np.isfinite(var) & (var > 0)
            result["variance"] = {
                "hdu": str(variance.name).upper(),
                "positive_finite_fraction": float(valid_var.sum() / var.size) if var.size else 0.0,
                "interpretation": "Numerical sanity only; variance convention is not inferred.",
            }
            result["checks"]["variance_plane"] = "PASS" if valid_var.any() else "REVIEW"
        else:
            result["variance"] = None
            result["checks"]["variance_plane"] = "NOT_AVAILABLE"

        wavelength = _named_image(hdus, WAVELENGTH_NAMES)
        result["wavelength"] = {
            "extensions_present": sorted(WAVELENGTH_NAMES.intersection(result["hdu_names"])),
            "image_plane_shape": list(wavelength.data.shape) if wavelength is not None else None,
            "unit": wavelength.header.get("BUNIT") if wavelength is not None else None,
            "note": "Presence/shape only; spectral calibration and axis semantics require official documentation.",
        }
        result["checks"]["wavelength_metadata"] = "PRESENT" if result["wavelength"]["extensions_present"] else "NOT_AVAILABLE"

    required = ("image_plane", "celestial_wcs")
    result["structural_status"] = "PASS" if all(result["checks"].get(key) == "PASS" for key in required) else "FAIL"
    result["scientific_validation"] = "NOT_PERFORMED"
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fits_files", nargs="+", type=Path, help="Local FITS products to inspect")
    parser.add_argument("--output", type=Path, default=Path("artifacts/science-product-validation.json"))
    args = parser.parse_args()

    products = []
    for path in args.fits_files:
        try:
            products.append(inspect_product(path))
        except Exception as exc:
            products.append({
                "path": str(path),
                "structural_status": "FAIL",
                "error": f"{type(exc).__name__}: {exc}",
                "scientific_validation": "NOT_PERFORMED",
            })

    report = {
        "schema_version": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "validator": "validate_science_products.py",
        "overall_structural_status": "PASS" if products and all(p.get("structural_status") == "PASS" for p in products) else "FAIL",
        "scientific_validation": "NOT_PERFORMED",
        "product_count": len(products),
        "products": products,
        "interpretation": "This report is a structural screening aid, not proof of calibration or scientific validity.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"Report written to: {args.output}")
    return 0 if report["overall_structural_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
