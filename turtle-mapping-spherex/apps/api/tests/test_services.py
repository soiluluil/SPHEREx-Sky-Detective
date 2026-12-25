import io
import unittest

import numpy as np
from astropy.io import fits

from app.archive import cutout_url, _normalize, _parse_response
from app.science import inspect_and_preview


class ArchiveAdapterTests(unittest.TestCase):
    def test_parse_csv_preserves_sia2_column_names(self):
        body = b"s_ra,s_dec,obs_id,access_url,em_min,em_max\n10.5,-2.0,obs-1,https://irsa.ipac.caltech.edu/ibe/data/spherex/dr1/a_D1.fits,1e-6,2e-6\n"
        rows = _parse_response(body, "text/csv")
        item = _normalize(rows[0], "spherex_dr1")
        self.assertEqual(item["archive_id"], "obs-1")
        self.assertEqual(item["detector"], "D1")
        self.assertAlmostEqual(item["wavelength_max_um"], 2.0)

    def test_cutout_url_is_built_from_irsa_spherex_access_url(self):
        source = "https://irsa.ipac.caltech.edu/ibe/data/spherex/dr1/level2/example.fits"
        result = cutout_url(source, 180.0, -20.5, 0.05)
        self.assertIn("center=180.00000000%2C-20.50000000", result)
        self.assertIn("size=0.100000", result)
        self.assertIn("gzip=false", result)
        self.assertTrue(result.startswith("https://irsa.ipac.caltech.edu/ibe/data/spherex/"))

    def test_cutout_url_rejects_untrusted_hosts_and_paths(self):
        with self.assertRaises(ValueError):
            cutout_url("https://example.com/ibe/data/spherex/example.fits", 1, 0, 0.01)
        with self.assertRaises(ValueError):
            cutout_url("https://irsa.ipac.caltech.edu/user/upload.fits", 1, 0, 0.01)

    def test_normalize_retains_archive_provenance_and_wavelength_units(self):
        row = {
            "access_url": "https://irsa.ipac.caltech.edu/ibe/data/spherex/qr3/level2/example_D3_file.fits",
            "obs_id": "observation-17", "t_min": 61000.0, "em_min": 1.0e-6, "em_max": 1.5e-6,
        }
        item = _normalize(row, "spherex_qr3")
        self.assertEqual(item["archive_id"], "observation-17")
        self.assertEqual(item["detector"], "D3")
        self.assertAlmostEqual(item["wavelength_min_um"], 1.0)
        self.assertAlmostEqual(item["wavelength_max_um"], 1.5)
        self.assertEqual(item["release"], "QR3")


class FitsPreviewTests(unittest.TestCase):
    def test_preview_reports_hdus_flags_and_display_only_warning(self):
        buffer = io.BytesIO()
        primary = fits.PrimaryHDU()
        image = fits.ImageHDU(np.arange(256, dtype=np.float32).reshape(16, 16), name="IMAGE")
        image.header["BUNIT"] = "MJy/sr"
        image.header["CTYPE1"] = "RA---TAN"
        image.header["CTYPE2"] = "DEC--TAN"
        flags = fits.ImageHDU(np.zeros((16, 16), dtype=np.uint8), name="FLAGS")
        variance = fits.ImageHDU(np.ones((16, 16), dtype=np.float32), name="VARIANCE")
        fits.HDUList([primary, image, flags, variance]).writeto(buffer)
        frame = inspect_and_preview(buffer.getvalue(), {"observation_id": "fixture-id", "source_url": "fixture"})
        self.assertTrue(frame["preview_url"].endswith(".png"))
        self.assertEqual(frame["fits_size_bytes"], len(buffer.getvalue()))
        self.assertTrue(frame["flags_available"])
        self.assertTrue(frame["variance_available"])
        self.assertEqual(frame["image_unit"], "MJy/sr")
        self.assertIn("has been applied", frame["science_warning"])


if __name__ == "__main__":
    unittest.main()
