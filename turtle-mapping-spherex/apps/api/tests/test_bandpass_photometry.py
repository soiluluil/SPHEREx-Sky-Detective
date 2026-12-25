from __future__ import annotations

import importlib.util
import sys
import tarfile
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "validate_bandpass_photometry.py"
SPEC = importlib.util.spec_from_file_location("validate_bandpass_photometry", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)
integrate_bandpass_fnu = MODULE.integrate_bandpass_fnu
load_response_curve = MODULE.load_response_curve

CAMPAIGN_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "validate_reference_star_bandpass_campaign.py"
sys.path.insert(0, str(CAMPAIGN_SCRIPT.parent))
CAMPAIGN_SPEC = importlib.util.spec_from_file_location("validate_reference_star_bandpass_campaign", CAMPAIGN_SCRIPT)
CAMPAIGN_MODULE = importlib.util.module_from_spec(CAMPAIGN_SPEC)
assert CAMPAIGN_SPEC and CAMPAIGN_SPEC.loader
CAMPAIGN_SPEC.loader.exec_module(CAMPAIGN_MODULE)


def test_bandpass_integration_recovers_flat_fnu():
    wave = np.linspace(0.9, 1.1, 101)
    response_wave = np.linspace(0.95, 1.05, 31)
    response = np.exp(-0.5 * ((response_wave - 1.0) / 0.02) ** 2)

    result = integrate_bandpass_fnu(
        wave, np.full_like(wave, 12.5), response_wave, response
    )

    assert result["bandpass_averaged_fnu_jy"] == pytest.approx(12.5)
    assert result["effective_wavelength_um"] == pytest.approx(1.0, abs=1e-4)
    assert result["extrapolation"] == "none"


def test_bandpass_center_shift_is_applied_without_changing_response_shape():
    sed_wave = np.linspace(0.9, 1.3, 1001)
    sed_flux = 10.0 * sed_wave
    response_wave = np.linspace(0.98, 1.02, 101)
    response = np.exp(-0.5 * ((response_wave - 1.0) / 0.008) ** 2)

    native = integrate_bandpass_fnu(sed_wave, sed_flux, response_wave, response)
    shifted = integrate_bandpass_fnu(
        sed_wave, sed_flux, response_wave, response, target_center_um=1.1
    )

    assert shifted["effective_wavelength_um"] == pytest.approx(1.1, abs=1e-4)
    assert shifted["bandpass_averaged_fnu_jy"] > native["bandpass_averaged_fnu_jy"]


def test_bandpass_integration_refuses_sed_extrapolation():
    with pytest.raises(ValueError, match="does not cover"):
        integrate_bandpass_fnu(
            [1.0, 1.05, 1.1], [1.0, 1.0, 1.0],
            [0.95, 1.0, 1.05], [0.2, 1.0, 0.2],
        )


def test_response_curve_loader_reads_official_delivery_layout(tmp_path):
    csv_path = tmp_path / "FiducialSpec Band1 SubCh01 68 Cent.csv"
    csv_path.write_text(
        "Wavelength um,NormTransmission\n0.9,0.0\n0.95,1.0\n1.0,0.0\n",
        encoding="utf-8",
    )
    tar_path = tmp_path / "responses.tar"
    with tarfile.open(tar_path, "w") as archive:
        archive.add(csv_path, arcname="MiddlePixel/SubChannel68/Band1/" + csv_path.name)

    wave, response, member = load_response_curve(
        tar_path, band=1, subchannel=1, resolution=68, response_kind="Cent"
    )

    assert wave.tolist() == [0.9, 0.95, 1.0]
    assert response.tolist() == [0.0, 1.0, 0.0]
    assert member.endswith(csv_path.name)


def test_response_curve_loader_clips_small_negative_interpolation_noise(tmp_path):
    csv_path = tmp_path / "FiducialSpec_Band1_SubCh01_68_Cent.csv"
    csv_path.write_text(
        "Wavelength_um,NormTransmission\n0.9,-0.005\n0.95,1.0\n1.0,-0.01\n",
        encoding="utf-8",
    )
    tar_path = tmp_path / "responses.tar"
    with tarfile.open(tar_path, "w") as archive:
        archive.add(csv_path, arcname="MiddlePixel/SubChannel68/Band1/" + csv_path.name)

    wave, response, _ = load_response_curve(
        tar_path, band=1, subchannel=1, resolution=68, response_kind="Cent"
    )

    assert response.tolist() == [0.0, 1.0, 0.0]


def test_response_curve_loader_rejects_large_negative_excursions(tmp_path):
    csv_path = tmp_path / "FiducialSpec_Band1_SubCh01_68_Cent.csv"
    csv_path.write_text(
        "Wavelength_um,NormTransmission\n0.9,-0.05\n0.95,1.0\n1.0,0.0\n",
        encoding="utf-8",
    )
    tar_path = tmp_path / "responses.tar"
    with tarfile.open(tar_path, "w") as archive:
        archive.add(csv_path, arcname="MiddlePixel/SubChannel68/Band1/" + csv_path.name)

    with pytest.raises(ValueError, match="below 2% of peak"):
        load_response_curve(
            tar_path, band=1, subchannel=1, resolution=68, response_kind="Cent"
        )


def test_response_band_is_selected_from_measured_wavelength_not_detector_number():
    def curve(center):
        wave = np.array([center - 0.01, center, center + 0.01])
        response = np.array([0.0, 1.0, 0.0])
        return wave, response, f"Band response centred at {center}"

    curves_by_band = {
        2: {1: curve(1.45), 2: curve(1.48), 3: curve(1.51)},
        3: {1: curve(1.62), 2: curve(1.65), 3: curve(1.68)},
    }

    band, subchannel, wave, response, member, native_center = (
        CAMPAIGN_MODULE._select_response_across_bands(curves_by_band, 1.651172)
    )

    assert band == 3
    assert subchannel == 2
    assert native_center == pytest.approx(1.65)
    assert "1.65" in member


def test_response_band_selection_rejects_wavelength_between_bands():
    def curve(center):
        wave = np.array([center - 0.01, center, center + 0.01])
        return wave, np.array([0.0, 1.0, 0.0]), f"Band response centred at {center}"

    curves_by_band = {
        2: {1: curve(1.45), 2: curve(1.48), 3: curve(1.51)},
        3: {1: curve(1.62), 2: curve(1.65), 3: curve(1.68)},
    }

    with pytest.raises(ValueError, match="not close to any Band 1-6"):
        CAMPAIGN_MODULE._select_response_across_bands(curves_by_band, 1.565)


def test_bandpass_report_status_exposes_partial_comparison_failures():
    status = CAMPAIGN_MODULE._comparison_status
    assert status(12, 0) == "DIAGNOSTIC_ONLY"
    assert status(12, 1) == "PARTIAL_WITH_FAILURES"
    assert status(0, 0) == "NO_COMPARISONS"
