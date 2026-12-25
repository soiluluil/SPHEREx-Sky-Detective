import csv
from pathlib import Path
import sys

import numpy as np
import pytest
from astropy.io import fits

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from scripts.convert_calspec_to_fnu import convert_calspec


def _make_calspec(path: Path, start_angstrom: float = 7000.0, end_angstrom: float = 51000.0, flux_unit: str = "erg / (s cm2 Angstrom)"):
    wavelength = np.linspace(start_angstrom, end_angstrom, 12)
    flux = np.full(wavelength.shape, 1.0e-12)
    columns = [
        fits.Column(name="WAVELENGTH", format="D", unit="Angstrom", array=wavelength),
        fits.Column(name="FLUX", format="D", unit=flux_unit, array=flux),
    ]
    table = fits.BinTableHDU.from_columns(columns, name="SCI")
    table.header["OBJECT"] = "SYNTHETIC-CALSPEC-CONTROL"
    fits.HDUList([fits.PrimaryHDU(), table]).writeto(path)


def test_calspec_conversion_writes_fnu_and_provenance(tmp_path):
    source = tmp_path / "synthetic-standard.fits"
    output = tmp_path / "reference.csv"
    _make_calspec(source)

    report = convert_calspec(source, output)

    assert report["scientific_status"] == "REFERENCE_SED_PREPARED_REQUIRES_TARGET_MATCH_AND_REVIEW"
    assert report["coverage_um"][0] <= 0.75
    assert report["coverage_um"][1] >= 5.0
    assert report["samples"] == 12
    assert Path(str(output) + ".json").is_file()
    with output.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 12
    assert all(float(row["fnu_jy"]) > 0 for row in rows)


def test_calspec_conversion_refuses_incomplete_spherex_coverage(tmp_path):
    source = tmp_path / "short-standard.fits"
    output = tmp_path / "must-not-exist.csv"
    _make_calspec(source, 8000.0, 25000.0)

    with pytest.raises(ValueError, match="Do not extrapolate"):
        convert_calspec(source, output)

    assert not output.exists()


def test_calspec_converter_accepts_stsci_flam_unit_alias(tmp_path):
    source = tmp_path / "gd153-model.fits"
    output = tmp_path / "gd153.csv"
    _make_calspec(source, flux_unit="FLAM")

    report = convert_calspec(source, output)

    assert report["provenance"]["source_flux_column_unit"] == "FLAM"
    assert report["provenance"]["interpreted_flux_unit"] == "erg / (Angstrom s cm2)"
    assert output.is_file()
