#!/usr/bin/env python3
"""Batch-screen official SPHEREx FITS products and summarize detector coverage.

Structural screening only. It does not certify calibration, photometry, PSF fidelity,
or the scientific interpretation of any product.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from astropy.io import fits

from validate_science_products import inspect_product


DETECTOR_KEYS = ("DETECTOR", "DET_ID", "INSTRUME", "INSTRUMENT")


def detector_for(path: Path) -> str:
    with fits.open(path, memmap=False) as hdus:
        for hdu in hdus:
            for key in DETECTOR_KEYS:
                value = hdu.header.get(key)
                if value:
                    text = str(value).strip().upper()
                    if text.startswith("D") and text[1:].isdigit():
                        return text
                    if text.isdigit() and 1 <= int(text) <= 6:
                        return f"D{text}"
    return "UNKNOWN"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fits_dir", type=Path)
    parser.add_argument("--output", type=Path, default=Path("artifacts/science-matrix.json"))
    parser.add_argument("--require-detectors", type=int, default=1)
    args = parser.parse_args()
    paths = sorted(p for p in args.fits_dir.rglob("*") if p.is_file() and p.suffix.lower() in {".fits", ".fit", ".fts"})
    products = []
    for path in paths:
        try:
            item = inspect_product(path)
            item["detector"] = detector_for(path)
            products.append(item)
        except Exception as exc:
            products.append({"path": str(path), "detector": "UNKNOWN", "structural_status": "FAIL",
                             "error": f"{type(exc).__name__}: {exc}", "scientific_validation": "NOT_PERFORMED"})
    detector_counts = Counter(p.get("detector", "UNKNOWN") for p in products)
    observed = sorted(d for d in detector_counts if d != "UNKNOWN")
    report = {
        "schema_version": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "input_directory": str(args.fits_dir),
        "product_count": len(products),
        "detector_counts": dict(sorted(detector_counts.items())),
        "distinct_known_detectors": observed,
        "minimum_detector_coverage": args.require_detectors,
        "coverage_status": "PASS" if len(observed) >= args.require_detectors else "INSUFFICIENT",
        "overall_structural_status": "PASS" if products and all(p.get("structural_status") == "PASS" for p in products) else "FAIL",
        "scientific_validation": "NOT_PERFORMED",
        "products": products,
        "limitations": [
            "Detector labels are read from FITS headers; UNKNOWN entries require manual provenance review.",
            "A detector count does not prove representative sampling of observations or releases.",
            "Structural checks do not validate calibration, PSF, photometry, astrometric accuracy, or flag semantics.",
            "Use official reference products and an independent scientific reviewer for acceptance.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["overall_structural_status"] == "PASS" and report["coverage_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
