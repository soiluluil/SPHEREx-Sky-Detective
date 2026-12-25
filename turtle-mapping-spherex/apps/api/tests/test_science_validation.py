from __future__ import annotations

import importlib.util
import io
from pathlib import Path

import numpy as np
from astropy.io import fits
from astropy.wcs import WCS


SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "validate_science_products.py"
SPEC = importlib.util.spec_from_file_location("validate_science_products", SCRIPT)
VALIDATOR = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(VALIDATOR)


def make_fits(path: Path, include_wcs: bool = True) -> None:
    header = fits.Header()
    if include_wcs:
        wcs = WCS(naxis=2)
        wcs.wcs.crpix = [8, 8]
        wcs.wcs.cdelt = [-1 / 3600, 1 / 3600]
        wcs.wcs.crval = [180, 20]
        wcs.wcs.ctype = ["RA---TAN", "DEC--TAN"]
        header.update(wcs.to_header())
    header["BUNIT"] = "MJy/sr"
    image = fits.PrimaryHDU(np.ones((16, 16), dtype=np.float32), header=header)
    flags = fits.ImageHDU(np.zeros((16, 16), dtype=np.uint8), name="FLAGS")
    variance = fits.ImageHDU(np.ones((16, 16), dtype=np.float32), name="VARIANCE")
    wave = fits.ImageHDU(np.full((16, 16), 1.0, dtype=np.float32), name="CWAVE")
    wave.header["BUNIT"] = "um"
    fits.HDUList([image, flags, variance, wave]).writeto(path)


def test_structural_validator_reports_hash_wcs_units_and_quality_planes(tmp_path):
    path = tmp_path / "sample.fits"
    make_fits(path)

    report = VALIDATOR.inspect_product(path)

    assert report["structural_status"] == "PASS"
    assert len(report["sha256"]) == 64
    assert report["checks"]["surface_brightness_unit"] == "PASS"
    assert report["checks"]["flags_plane"] == "PASS"
    assert report["checks"]["variance_plane"] == "PASS"
    assert report["checks"]["wavelength_metadata"] == "PRESENT"
    assert report["scientific_validation"] == "NOT_PERFORMED"


def test_structural_validator_fails_when_celestial_wcs_is_missing(tmp_path):
    path = tmp_path / "no-wcs.fits"
    make_fits(path, include_wcs=False)

    report = VALIDATOR.inspect_product(path)

    assert report["structural_status"] == "FAIL"
    assert report["checks"]["celestial_wcs"] == "FAIL"
    assert report["scientific_validation"] == "NOT_PERFORMED"
