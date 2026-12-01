import asyncio
import hashlib
import io
from types import SimpleNamespace

from astropy.io import fits
from astropy.wcs import WCS
import numpy as np

from app import main


def test_catalog_overlay_uses_cutout_fits_wcs(tmp_path, monkeypatch):
    wcs = WCS(naxis=2)
    wcs.wcs.crpix = [16, 16]
    wcs.wcs.cdelt = [-1 / 3600, 1 / 3600]
    wcs.wcs.crval = [180, 20]
    wcs.wcs.ctype = ["RA---TAN", "DEC--TAN"]
    image = fits.ImageHDU(np.zeros((32, 32)), header=wcs.to_header(), name="IMAGE")
    stream = io.BytesIO()
    fits.HDUList([fits.PrimaryHDU(), image]).writeto(stream)
    raw = stream.getvalue()
    checksum = hashlib.sha256(raw).hexdigest()
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    (raw_dir / f"{checksum}.fits").write_bytes(raw)
    monkeypatch.setattr(main, "CACHE_DIR", tmp_path)
    payload = main.ProjectionRequest(fits_checksum_sha256=checksum, positions=[{"ra": 180, "dec": 20, "id": "center", "catalog": "gaia"}])
    request = SimpleNamespace(client=SimpleNamespace(host="test"))

    result = asyncio.run(main.project_catalog_positions(payload, request))

    assert result["projection"] == "FITS celestial WCS"
    assert result["image_shape"] == [32, 32]
    assert abs(result["positions"][0]["x"] - 15) < 1e-5
    assert abs(result["positions"][0]["y"] - 15) < 1e-5
    assert result["positions"][0]["catalog"] == "gaia"
