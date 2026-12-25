import importlib.util
import json
import sys
import tarfile
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location(
    "validate_reference_star_bandpass_campaign",
    ROOT / "scripts" / "validate_reference_star_bandpass_campaign.py",
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_reference_campaign_matches_gd153_and_integrates_official_curve(tmp_path):
    response_dir = tmp_path / "MiddlePixel" / "SubChannel68" / "Band1"
    response_dir.mkdir(parents=True)
    response_file = response_dir / "FiducialSpec_Band1_SubCh01_68_Cent.csv"
    response_file.write_text(
        "Wavelength um,NormTransmission\n0.95,0\n1.00,1\n1.05,0\n",
        encoding="utf-8",
    )
    tar_path = tmp_path / "response.tar"
    with tarfile.open(tar_path, "w") as archive:
        archive.add(response_file, arcname="MiddlePixel/SubChannel68/Band1/" + response_file.name)

    sed_path = tmp_path / "gd153.csv"
    sed_path.write_text(
        "wavelength_um,fnu_jy\n0.9,10\n1.0,10\n1.1,10\n",
        encoding="utf-8",
    )
    campaign = {
        "target": {"name": "GD153 HST/CALSPEC", "ra_deg": 194.2593757424, "dec_deg": 22.0298202283},
        "products": [{
            "detector": "D1", "archive_id": "fixture",
            "source_fit_status": "MEASURED",
            "wavelength": {"center_um": 1.0},
            "photometry": {"flux_ujy": 10_000_000, "uncertainty_ujy": 1000, "fit_snr": 10},
        }],
    }

    report = MODULE.build_report(
        campaign, sed_path, tar_path, expected_target="GD153",
        expected_ra=194.2593757424, expected_dec=22.0298202283,
    )

    assert report["status"] == "DIAGNOSTIC_ONLY"
    assert report["comparison_count"] == 1
    assert report["comparisons"][0]["subchannel_68"] == 1
    assert report["comparisons"][0]["fractional_residual"] == pytest.approx(0.0)
    assert report["scientific_acceptance"] == "NOT_PERFORMED"


def test_reference_campaign_rejects_wrong_star_coordinates(tmp_path):
    sed_path = tmp_path / "gd153.csv"
    sed_path.write_text("wavelength_um,fnu_jy\n0.9,10\n1.0,10\n1.1,10\n", encoding="utf-8")
    tar_path = tmp_path / "empty.tar"
    with tarfile.open(tar_path, "w"):
        pass
    campaign = {"target": {"name": "GD153", "ra_deg": 10, "dec_deg": 10}, "products": []}

    with pytest.raises(ValueError, match="expected standard"):
        MODULE.build_report(
            campaign, sed_path, tar_path, expected_target="GD153",
            expected_ra=194.2593757424, expected_dec=22.0298202283,
        )


@pytest.mark.parametrize(
    ("comparison_count", "failed_count", "expected"),
    [
        (0, 0, "NO_COMPARISONS"),
        (0, 2, "NO_COMPARISONS"),
        (1, 0, "DIAGNOSTIC_ONLY"),
        (3, 1, "PARTIAL_WITH_FAILURES"),
    ],
)
def test_comparison_status_does_not_hide_rejected_measurements(
    comparison_count, failed_count, expected
):
    assert MODULE._comparison_status(comparison_count, failed_count) == expected


def test_reference_campaign_records_measured_samples_that_cannot_be_compared(tmp_path):
    response_dir = tmp_path / "MiddlePixel" / "SubChannel68" / "Band1"
    response_dir.mkdir(parents=True)
    response_file = response_dir / "FiducialSpec_Band1_SubCh01_68_Cent.csv"
    response_file.write_text(
        "Wavelength um,NormTransmission\\n0.95,0\\n1.00,1\\n1.05,0\\n",
        encoding="utf-8",
    )
    tar_path = tmp_path / "response.tar"
    with tarfile.open(tar_path, "w") as archive:
        archive.add(response_file, arcname="MiddlePixel/SubChannel68/Band1/" + response_file.name)

    sed_path = tmp_path / "gd153.csv"
    sed_path.write_text(
        "wavelength_um,fnu_jy\\n0.9,10\\n1.0,10\\n1.1,10\\n",
        encoding="utf-8",
    )
    base = {
        "source_fit_status": "MEASURED",
        "wavelength": {"center_um": 1.0},
        "photometry": {"flux_ujy": 10_000_000, "uncertainty_ujy": 1000},
    }
    campaign = {
        "target": {
            "name": "GD153 HST/CALSPEC",
            "ra_deg": 194.2593757424,
            "dec_deg": 22.0298202283,
        },
        "products": [
            {**base, "detector": "D1", "archive_id": "valid"},
            {
                **base,
                "detector": "D2",
                "archive_id": "missing-wavelength",
                "wavelength": {},
            },
            {**base, "detector": "D7", "archive_id": "invalid-detector"},
        ],
    }

    report = MODULE.build_report(
        campaign, sed_path, tar_path, expected_target="GD153",
        expected_ra=194.2593757424, expected_dec=22.0298202283,
    )

    assert report["status"] == "PARTIAL_WITH_FAILURES"
    assert report["comparison_count"] == 1
    assert report["failed_comparison_count"] == 2
    assert {failure["archive_id"] for failure in report["failures"]} == {
        "missing-wavelength",
        "invalid-detector",
    }
