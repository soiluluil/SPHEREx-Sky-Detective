import io
import unittest

import numpy as np
from astropy.io import fits
from astropy.wcs import WCS

from app.advanced_science import (difference, stack, spectrum, detect_sources, tracklets, _compatibility, _native_epsf, _fit_epsf_flux, _pixel_solid_angles_sr)


def fixture_fits(offset=0.0, wavelength_map=True, wavelength_shift=0.0, epsf=False):
    w=WCS(naxis=2);w.wcs.crpix=[16,16];w.wcs.cdelt=[-1/3600,1/3600];w.wcs.crval=[180,20];w.wcs.ctype=["RA---TAN","DEC--TAN"]
    y,x=np.indices((32,32));image=np.ones((32,32),np.float32)*10
    image+=100*np.exp(-((x-(16+offset))**2+(y-16)**2)/4)
    primary=fits.PrimaryHDU(image,header=w.to_header());primary.header["BUNIT"]="MJy/sr";primary.header["PSFFWHM"]=2.0;primary.header["PSFUNIT"]="pixels"
    flags=fits.ImageHDU(np.zeros((32,32),np.uint8),name="FLAGS")
    variance=fits.ImageHDU(np.ones((32,32),np.float32),name="VARIANCE")
    hs=[primary,flags,variance]
    if wavelength_map:
        wave=np.tile(np.linspace(.8,1.8,32,dtype=np.float32)+wavelength_shift,(32,1))
        wh=fits.ImageHDU(wave,name="CWAVE");wh.header["BUNIT"]="um";hs.append(wh)
        band=fits.ImageHDU(np.full((32,32),.2,dtype=np.float32),name="CBAND");band.header["BUNIT"]="um";hs.append(band)
    if epsf:
        grid=np.zeros((33,33),np.float32);yy,xx=np.indices(grid.shape);grid=np.exp(-((xx-16)**2+(yy-16)**2)/30)
        columns=[fits.Column(name="XCENTER",format="D",array=[16.]),fits.Column(name="YCENTER",format="D",array=[16.]),fits.Column(name="EPSF",format="1089E",dim="(33,33)",array=[grid.ravel()])]
        epsf_hdu=fits.BinTableHDU.from_columns(columns,name="EPSF");epsf_hdu.header["OVSMPX"]=5;epsf_hdu.header["OVSMPY"]=5;hs.append(epsf_hdu)
    stream=io.BytesIO();fits.HDUList(hs).writeto(stream);return stream.getvalue()


class ScienceProductTests(unittest.TestCase):
    def setUp(self):
        self.meta_a={"observation_id":"a","detector":"D1","release":"DR1","wavelength_min_um":.8,"wavelength_max_um":1.8,"observation_time_start":"2026-01-01T00:00:00+00:00"}
        self.meta_b={**self.meta_a,"observation_id":"b","observation_time_start":"2026-01-02T00:00:00+00:00"}

    def test_difference_is_wcs_registered_masked_and_has_variance(self):
        result=difference(fixture_fits(),fixture_fits(1),self.meta_a,self.meta_b)
        with fits.open(io.BytesIO(result["fits_bytes"])) as output:
            self.assertEqual(output[0].header["DIFFMETH"],"WCS bilinear; median background")
            self.assertIn("DIFF_VARIANCE",output)
        self.assertTrue(result["parameters"]["wcs_registered"] if "wcs_registered" in result["parameters"] else result["parameters"]["valid_pixels"]>0)
        self.assertTrue(result["preview_url"].endswith(".png"))

    def test_difference_rejects_cross_detector_comparison(self):
        with self.assertRaisesRegex(ValueError,"same detector"):
            difference(fixture_fits(),fixture_fits(),self.meta_a,{**self.meta_b,"detector":"D2"})

    def test_difference_requires_overlapping_pixel_wavelength_maps(self):
        with self.assertRaisesRegex(ValueError,"per-pixel wavelength and bandwidth maps"):
            difference(fixture_fits(wavelength_map=False),fixture_fits(wavelength_map=False),self.meta_a,self.meta_b)

    def test_compatible_surface_brightness_units_get_converted(self):
        from astropy.io.fits import Header
        reference, source = Header(), Header()
        reference["BUNIT"]="MJy/sr";source["BUNIT"]="mJy/sr"
        result=_compatibility(self.meta_a,self.meta_b,reference,source)
        self.assertAlmostEqual(result["unit_scale_to_reference"],1e-9)

    def test_detector_stack_preserves_variance_hdu(self):
        result=stack([(fixture_fits(),self.meta_a),(fixture_fits(),self.meta_b)])
        with fits.open(io.BytesIO(result["fits_bytes"])) as output:
            self.assertIn("VARIANCE",output)
        self.assertEqual(result["parameters"]["frame_count"],2)

    def test_spectrum_requires_actual_pixel_wavelength_map(self):
        result=spectrum([(fixture_fits(),self.meta_a),(fixture_fits(wavelength_shift=.1),self.meta_b)],180,20,3)
        self.assertGreaterEqual(len({x["wavelength_um"] for x in result["points"]}),2)
        with self.assertRaisesRegex(ValueError,"valid SPHEREx spectral WCS"):
            spectrum([(fixture_fits(wavelength_map=False),self.meta_a),(fixture_fits(wavelength_map=False),self.meta_b)],180,20,3)

    def test_spectrum_uses_real_format_epsf_and_pixel_area(self):
        result=spectrum([(fixture_fits(epsf=True),self.meta_a),(fixture_fits(epsf=True,wavelength_shift=.1),self.meta_b)],180,20,3)
        self.assertTrue(all("ePSF" in p["fit_method"] for p in result["points"]))
        self.assertTrue(all(p["flux"] > 0 and p["uncertainty"] > 0 for p in result["points"]))

    def test_detection_and_tracklet_require_three_epochs(self):
        detection=detect_sources(fixture_fits(),self.meta_a,threshold_sigma=5)
        self.assertTrue(detection["detections"])
        self.assertGreater(detection["detections"][0]["astrometric_error_arcsec"],0)
        with self.assertRaisesRegex(ValueError,"three usable epochs"):
            tracklets([detection,detection])
        detections=[{**detection,"time":f"2026-01-0{i}T00:00:00Z"} for i in (1,2,3)]
        candidates=tracklets(detections)
        self.assertIn("warning",candidates)

    def test_tracklet_reports_linear_motion_candidate_without_claiming_orbit(self):
        detections=[]
        for day,ra in enumerate((180.0,180.001,180.002),1):
            detections.append({"time":f"2026-01-0{day}T00:00:00Z","detector":"D1","wavelength_min_um":.8,"wavelength_max_um":1.8,
                "detections":[{"ra":ra,"dec":20.0,"snr":8.0}]})
        result=tracklets(detections,match_arcsec=10)
        self.assertEqual(len(result["candidates"]),1)
        self.assertIn("orbit unverified",result["candidates"][0]["status"])
        self.assertGreater(result["candidates"][0]["motion_arcsec_per_day"],0)


    def test_null_difference_control_has_near_zero_residual(self):
        result=difference(fixture_fits(),fixture_fits(),self.meta_a,self.meta_b)
        with fits.open(io.BytesIO(result["fits_bytes"])) as output:
            residual=np.asarray(output[0].data,dtype=float)
            self.assertLess(float(np.nanmax(np.abs(residual))),1e-5)
            self.assertEqual(output[0].header["DIFFMETH"],"WCS bilinear; median background")

    def test_injected_source_detection_recovers_known_sky_position(self):
        from astropy.coordinates import SkyCoord
        from astropy import units as u
        payload=fixture_fits()
        detection=detect_sources(payload,self.meta_a,threshold_sigma=5)
        self.assertTrue(detection["detections"])
        expected_wcs=WCS(fits.getheader(io.BytesIO(payload),0))
        expected_ra,expected_dec=expected_wcs.pixel_to_world_values(16.0,16.0)
        measured=detection["detections"][0]
        separation=SkyCoord(expected_ra*u.deg,expected_dec*u.deg).separation(
            SkyCoord(measured["ra"]*u.deg,measured["dec"]*u.deg)
        ).arcsec
        self.assertLessEqual(float(separation),1.0)
        self.assertGreaterEqual(measured["snr"],5.0)

    def test_linear_tracklet_recovers_injected_motion_rate(self):
        detections=[]
        for day,ra in enumerate((180.0,180.001,180.002),1):
            detections.append({"time":f"2026-01-0{day}T00:00:00Z","detector":"D1","wavelength_min_um":.8,"wavelength_max_um":1.8,
                "detections":[{"ra":ra,"dec":20.0,"snr":8.0}]})
        result=tracklets(detections,match_arcsec=10)
        self.assertEqual(len(result["candidates"]),1)
        expected=0.001*3600*np.cos(np.deg2rad(20.0))
        self.assertAlmostEqual(result["candidates"][0]["motion_arcsec_per_day"],expected,places=3)
        self.assertLess(result["candidates"][0]["linear_fit_residual_arcsec_rms"],1e-6)


    def test_epsf_weighted_photometry_recovers_injected_flux_and_uncertainty(self):
        with fits.open(io.BytesIO(fixture_fits(epsf=True))) as hdus:
            header = hdus[0].header
            wcs = WCS(header).celestial
            psf = _native_epsf(hdus, header, 16.0, 16.0)
            self.assertIsNotNone(psf)
            self.assertAlmostEqual(float(psf.sum()), 1.0, places=6)

            yy, xx = np.mgrid[11:22, 11:22]
            solid_angle = _pixel_solid_angles_sr(wcs, xx.astype(float), yy.astype(float))
            expected_flux_ujy = 25.0
            image = np.full((32, 32), 100.0, dtype=float)
            image[11:22, 11:22] += expected_flux_ujy * 1e-12 * psf / solid_angle
            variance = np.full(image.shape, 1e-4, dtype=float)
            valid = np.ones(image.shape, dtype=bool)
            background_mask = np.ones(image.shape, dtype=bool)

            measured = _fit_epsf_flux(
                image, valid, variance, wcs, 16.0, 16.0, psf, background_mask
            )
            self.assertIsNotNone(measured)
            flux_ujy, uncertainty_ujy, _, used_pixels = measured
            self.assertAlmostEqual(flux_ujy, expected_flux_ujy, delta=1e-5)
            self.assertGreater(uncertainty_ujy, 0)
            self.assertEqual(used_pixels, psf.size)


if __name__=="__main__":unittest.main()
