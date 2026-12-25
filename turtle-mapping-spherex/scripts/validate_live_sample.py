#!/usr/bin/env python3
"""Validate the documented SPHEREx DR1 tutorial through a running workbench API.

This verifies retrieval and rendering only. It deliberately does not claim
photometric calibration, scientific discovery, or instrument-level validation.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import httpx
from PIL import Image

SAMPLE = "spherex-dr1-d2"
RA = 304.693508808
DEC = 42.4436872991
WAVELENGTH_EXTENSIONS = {"CWAVE", "CBAND", "WCS-WAVE"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="Workbench base URL")
    parser.add_argument("--output", default=None, help="JSON report path (default: artifacts/<UTC timestamp>.json)")
    parser.add_argument("--timeout", type=float, default=300.0, help="HTTP timeout in seconds for live archive retrieval")
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/") + "/"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = Path(args.output) if args.output else Path("artifacts") / f"spherex-live-validation-{stamp}.json"
    report = {
        "schema_version": 1,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "base_url": base_url.rstrip("/"),
        "sample": SAMPLE,
        "expected_observation": "2025W19_1B_0166_1",
        "expected_detector": "D2",
        "checks": {},
        "scientific_validation": "NOT_PERFORMED",
        "limitations": [
            "This report verifies a live archive retrieval and browser-preview artifact only.",
            "It does not validate calibration, photometric accuracy, PSF models, flag semantics, or scientific discoveries.",
            "A successful API response is not an independent scientific validation."
        ],
    }

    try:
        with httpx.Client(timeout=args.timeout, follow_redirects=False) as client:
            search = client.get(
                urljoin(base_url, "api/v1/search"),
                params={"ra": RA, "dec": DEC, "radius": 0.05, "max_frames": 1, "sample": SAMPLE},
            )
            search.raise_for_status()
            search_data = search.json()
            observations = search_data.get("observations", [])
            observation = next(
                (item for item in observations if item.get("archive_id") == report["expected_observation"]),
                None,
            )
            report["checks"]["sample_search"] = {
                "status": "PASS" if observation else "FAIL",
                "http_status": search.status_code,
                "request_id": search_data.get("request_id"),
                "observation_count": len(observations),
                "archive_id": observation.get("archive_id") if observation else None,
                "detector": observation.get("detector") if observation else None,
                "source_url": observation.get("source_url") if observation else None,
            }
            if not observation or observation.get("detector") != report["expected_detector"]:
                raise RuntimeError("The expected allow-listed tutorial observation and detector were not returned.")

            cutout = client.post(
                urljoin(base_url, "api/v1/cutouts"),
                json={
                    "request_id": search_data["request_id"],
                    "frame_ids": [observation["observation_id"]],
                    "ra": RA,
                    "dec": DEC,
                    "radius": 0.05,
                },
            )
            cutout.raise_for_status()
            cutout_data = cutout.json()
            failures = cutout_data.get("failures", [])
            frames = cutout_data.get("frames", [])
            if failures or not frames:
                report["checks"]["fits_retrieval"] = {
                    "status": "FAIL",
                    "http_status": cutout.status_code,
                    "failures": failures,
                }
                raise RuntimeError("The live FITS cutout could not be retrieved or inspected.")

            frame = frames[0]
            hdu_names = [str(name).upper() for name in frame.get("fits_hdus", [])]
            wavelength_extensions = sorted(WAVELENGTH_EXTENSIONS.intersection(hdu_names))
            fits_check = {
                "status": "PASS" if frame.get("fits_checksum_sha256") and frame.get("fits_size_bytes") and frame.get("image_shape") and frame.get("has_celestial_wcs") else "FAIL",
                "retrieval_source": frame.get("retrieval_source"),
                "sha256": frame.get("fits_checksum_sha256"),
                "size_bytes": frame.get("fits_size_bytes"),
                "hdu_names": hdu_names,
                "image_shape": frame.get("image_shape"),
                "image_unit": frame.get("image_unit"),
                "has_celestial_wcs": frame.get("has_celestial_wcs"),
                "wcs_center_ra_deg": frame.get("wcs_center_ra_deg"),
                "wcs_center_dec_deg": frame.get("wcs_center_dec_deg"),
                "wcs_center_offset_arcsec": frame.get("wcs_center_offset_arcsec"),
                "flags_available": frame.get("flags_available"),
                "variance_available": frame.get("variance_available"),
                "wavelength_extensions_present": wavelength_extensions,
                "wavelength_extension_check": "PRESENT" if wavelength_extensions else "NOT_REPORTED",
                "quality_status": frame.get("quality_status"),
                "science_warning": frame.get("science_warning"),
            }
            report["checks"]["fits_retrieval_and_metadata"] = fits_check
            if os.getenv("SPHEREX_FORCE_CLOUD_MIRROR", "false").lower() in {"1", "true", "yes"} and fits_check["retrieval_source"] != "aws_s3_mirror":
                raise RuntimeError("The live workflow was configured to verify the AWS cloud mirror but another retrieval source was used.")
            if fits_check["status"] != "PASS":
                raise RuntimeError("FITS metadata is missing checksum, byte count, image dimensions, or celestial WCS.")
            offset = fits_check["wcs_center_offset_arcsec"]
            if offset is None or offset > 30:
                raise RuntimeError(
                    "FITS WCS center is not within 30 arcsec of the requested sky position "
                    f"(offset={offset})."
                )

            preview_url = frame.get("preview_url")
            if not preview_url:
                raise RuntimeError("The API did not return a preview URL.")
            preview = client.get(urljoin(base_url, preview_url.lstrip("/")))
            preview.raise_for_status()
            if not preview.content.startswith(b"\x89PNG\r\n\x1a\n"):
                raise RuntimeError("The preview endpoint did not return a PNG image.")
            from io import BytesIO
            with Image.open(BytesIO(preview.content)) as image:
                image.verify()
            with Image.open(BytesIO(preview.content)) as image:
                preview_metadata = {
                    "http_status": preview.status_code,
                    "content_type": preview.headers.get("content-type"),
                    "size_bytes": len(preview.content),
                    "format": image.format,
                    "dimensions": list(image.size),
                }
            report["checks"]["preview_render"] = {"status": "PASS", **preview_metadata}
            report["overall_status"] = "PASS"
    except Exception as exc:
        report["overall_status"] = "FAIL"
        report["error"] = f"{type(exc).__name__}: {exc}"

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\nReport written to: {output}")
    return 0 if report["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
