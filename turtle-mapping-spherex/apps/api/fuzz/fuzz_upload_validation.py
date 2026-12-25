"""Atheris target for the application's FITS/raster/ZIP upload validators.

Run from apps/api:
  python -m pip install atheris
  python fuzz/fuzz_upload_validation.py -max_total_time=900 -max_len=1048576 fuzz/corpus
"""
from __future__ import annotations

import io
import inspect
import sys
import tempfile
import zipfile
from pathlib import Path

import atheris
from astropy.io import fits
from fastapi import HTTPException
from PIL import Image
import app.admin as admin

# Instrument only this application's Python module. Import-hook instrumenting
# Astropy/Pydantic/FastAPI can crash their native/dependency import paths.
for _value in vars(admin).values():
    if inspect.isfunction(_value) and _value.__module__ == admin.__name__:
        atheris.instrument_func(_value)

_validate_upload = admin._validate_upload

MAX_INPUT = 1024 * 1024
SUFFIXES = (".fits", ".png", ".tiff", ".zip")
_TEMP = tempfile.TemporaryDirectory(prefix="spherex-upload-fuzz-")
_TARGET = Path(_TEMP.name) / "fuzz-input"


def _seed_corpus(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    if any(directory.iterdir()):
        return

    hdu = fits.PrimaryHDU([[1, 2], [3, 4]])
    fits_buffer = io.BytesIO()
    hdu.writeto(fits_buffer)
    (directory / "seed-fits").write_bytes(b"\x00" + fits_buffer.getvalue())

    png_buffer = io.BytesIO()
    Image.new("RGB", (2, 2), (12, 34, 56)).save(png_buffer, format="PNG")
    (directory / "seed-png").write_bytes(b"\x01" + png_buffer.getvalue())

    tiff_buffer = io.BytesIO()
    Image.new("I", (2, 2), 1).save(tiff_buffer, format="TIFF")
    (directory / "seed-tiff").write_bytes(b"\x02" + tiff_buffer.getvalue())

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("fixture.txt", "fuzz seed")
    (directory / "seed-zip").write_bytes(b"\x03" + zip_buffer.getvalue())


def TestOneInput(data: bytes) -> None:
    if len(data) < 2 or len(data) > MAX_INPUT:
        return
    selector = data[0] % len(SUFFIXES)
    suffix = SUFFIXES[selector]
    _TARGET.write_bytes(data[1:])
    try:
        _validate_upload(_TARGET, "fuzz" + suffix)
    except HTTPException:
        # Rejected malformed/unsupported inputs are expected outcomes.
        return


def main() -> None:
    corpus = Path(sys.argv[-1]) if len(sys.argv) > 1 and not sys.argv[-1].startswith("-") else Path("fuzz/corpus")
    _seed_corpus(corpus)
    atheris.Setup(sys.argv, TestOneInput)
    atheris.Fuzz()


if __name__ == "__main__":
    main()
