from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
from astropy.wcs import WCS

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "validate_live_science_campaign.py"
SPEC = importlib.util.spec_from_file_location("validate_live_science_campaign", SCRIPT)
CAMPAIGN = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(CAMPAIGN)


def test_epsf_residual_report_preserves_radial_and_quadrant_structure():
    wcs = WCS(naxis=2)
    wcs.wcs.crpix = [16, 16]
    wcs.wcs.cdelt = [-1 / 3600, 1 / 3600]
    wcs.wcs.crval = [180, 20]
    wcs.wcs.ctype = ["RA---TAN", "DEC--TAN"]

    yy, xx = np.indices((11, 11), dtype=float)
    psf = np.exp(-((xx - 5) ** 2 + (yy - 5) ** 2) / 2.0)
    psf /= psf.sum()
    data = np.full((32, 32), 7.0, dtype=float)
    data[10:21, 10:21] += psf * 1e12
    valid = np.ones(data.shape, dtype=bool)
    variance = np.ones(data.shape, dtype=float)

    result = CAMPAIGN._epsf_residual_metrics(
        data, valid, variance, wcs.celestial, 15.0, 15.0, psf
    )

    assert result is not None
    assert len(result["radial_residual_profile"]) >= 3
    assert result["quadrant_residual_medians_native_units"]
    assert "core_to_wing_residual_rms_ratio" in result
    assert "reduced_chi_square" in result
    assert "fit_quality_2p5px_mean_abs_normalized_residual" in result
    assert "triage only" in result["interpretation"]
