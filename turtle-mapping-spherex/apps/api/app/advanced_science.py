"""Conservative scientific products for compatible SPHEREx FITS cutouts.

Every operation retains inputs and parameters. Missing calibration, WCS, variance,
or PSF evidence is surfaced as a warning and blocks a research-grade claim.
"""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import Any
from datetime import datetime

import numpy as np
from astropy import units as u
from astropy.coordinates import SkyCoord
from astropy.io import fits
from astropy.wcs import WCS
from scipy.ndimage import maximum_filter, map_coordinates
from scipy.signal import fftconvolve
from PIL import Image

from .science import CACHE_DIR, quality_mask


def _science(hdus: fits.HDUList):
    for hdu in hdus:
        if hdu.data is not None and getattr(hdu.data, "ndim", 0) == 2 and str(hdu.name).upper() in {"IMAGE", "SCI", "PRIMARY"}:
            return hdu
    return next((h for h in hdus if h.data is not None and getattr(h.data, "ndim", 0) == 2), None)


def _planes(payload: bytes):
    hdus = fits.open(BytesIO(payload), memmap=False, ignore_missing_end=False)
    science = _science(hdus)
    if science is None:
        hdus.close()
        raise ValueError("FITS contains no 2-D science image.")
    image = np.asarray(science.data, dtype=np.float32)
    wcs = WCS(science.header).celestial
    if not wcs.has_celestial:
        hdus.close()
        raise ValueError("A celestial WCS is required for image registration.")
    valid = np.isfinite(image)
    background_valid = valid.copy()
    flags = next((h for h in hdus if h.data is not None and str(h.name).upper() in {"FLAGS", "DQ", "MASK"}), None)
    variance = next((h for h in hdus if h.data is not None and str(h.name).upper() in {"VARIANCE", "VAR", "UNCERTAINTY"}), None)
    if flags is not None and flags.data.shape == image.shape:
        flags_array = np.asarray(flags.data)
        valid &= quality_mask(flags_array)
        background_valid &= flags_array == 0
    var = np.asarray(variance.data, dtype=np.float32) if variance is not None and variance.data.shape == image.shape else None
    if var is not None:
        valid &= np.isfinite(var) & (var > 0)
    header = science.header.copy()
    data_hdus = list(hdus)
    return hdus, image, valid, var, wcs, header, data_hdus, background_valid


def _bilinear_control_grid(x_axis, y_axis, grid, x, y):
    """Interpolate FITS 1-based WCS-WAVE control points in (y, x, value) order."""
    ix = np.clip(np.searchsorted(x_axis, x, side="right") - 1, 0, len(x_axis) - 2)
    iy = np.clip(np.searchsorted(y_axis, y, side="right") - 1, 0, len(y_axis) - 2)
    x0, x1 = x_axis[ix], x_axis[ix + 1]
    y0, y1 = y_axis[iy], y_axis[iy + 1]
    tx = np.clip((x - x0) / np.maximum(x1 - x0, 1e-12), 0, 1)
    ty = np.clip((y - y0) / np.maximum(y1 - y0, 1e-12), 0, 1)
    return ((1 - ty) * ((1 - tx) * grid[iy, ix] + tx * grid[iy, ix + 1]) +
            ty * ((1 - tx) * grid[iy + 1, ix] + tx * grid[iy + 1, ix + 1]))


def _wavelength_maps(hdus: fits.HDUList, shape: tuple[int, int]):
    """Prefer calibrated CWAVE/CBAND; otherwise use SPHEREx WCS-WAVE (~1 nm)."""
    wave_hdu = next((h for h in hdus if h.data is not None and str(h.name).upper() in {"CWAVE", "WAVELENGTH", "WAVE"} and getattr(h.data, "ndim", 0) == 2), None)
    band_hdu = next((h for h in hdus if h.data is not None and str(h.name).upper() in {"CBAND", "BANDWIDTH"} and getattr(h.data, "ndim", 0) == 2), None)
    if wave_hdu is not None and wave_hdu.data.shape == shape:
        wave = np.asarray(wave_hdu.data, dtype=np.float32)
        band = np.asarray(band_hdu.data, dtype=np.float32) if band_hdu is not None and band_hdu.data.shape == shape else None
        wave_unit = str(wave_hdu.header.get("BUNIT", "um")).strip() or "um"
        band_unit = str(band_hdu.header.get("BUNIT", wave_unit)).strip() if band_hdu is not None else wave_unit
        try:
            wave = (wave * u.Unit(wave_unit)).to_value(u.um).astype(np.float32)
            if band is not None: band = (band * u.Unit(band_unit)).to_value(u.um).astype(np.float32)
        except Exception as exc:
            raise ValueError("SPHEREx wavelength image units are not convertible to microns.") from exc
        return wave, band, "calibrated CWAVE/CBAND image planes"

    image_hdu = _science(hdus)
    wcs_error = None
    try:
        spectral_wcs = WCS(header=image_hdu.header, fobj=hdus, key="W")
        spectral_wcs.sip = None
        yy, xx = np.indices(shape, dtype=np.float64)
        wavelength, bandwidth = spectral_wcs.pixel_to_world(xx, yy)
        wave = np.asarray(wavelength.to_value(u.um), dtype=np.float32)
        band = np.asarray(bandwidth.to_value(u.um), dtype=np.float32)
        if wave.shape == shape and band.shape == shape and np.isfinite(wave).any():
            return wave, band, "SPHEREx WCS-WAVE lookup (visualization accuracy; ~1 nm)"
        wcs_error = ValueError("SPHEREx WCS-WAVE returned empty or mismatched wavelength arrays.")
    except Exception as exc:
        wcs_error = exc

    # Explicit table interpolation covers older Astropy/WAVE-TAB readers.
    table = next((h for h in hdus if h.data is not None and str(h.name).upper() == "WCS-WAVE" and getattr(h.data, "names", None)), None)
    if table is not None:
        names = {name.upper(): name for name in table.data.names}
        if {"X", "Y", "VALUES"}.issubset(names) and len(table.data):
            x_axis = np.asarray(table.data[names["X"]][0], dtype=float).ravel()
            y_axis = np.asarray(table.data[names["Y"]][0], dtype=float).ravel()
            values = np.asarray(table.data[names["VALUES"]][0], dtype=float)
            if len(x_axis) > 1 and len(y_axis) > 1 and values.shape == (len(y_axis), len(x_axis), 2):
                yy, xx = np.indices(shape, dtype=float)
                wave = _bilinear_control_grid(x_axis, y_axis, values[..., 0], xx + 1, yy + 1)
                band = _bilinear_control_grid(x_axis, y_axis, values[..., 1], xx + 1, yy + 1)
                return wave.astype(np.float32), band.astype(np.float32), "SPHEREx WCS-WAVE control-grid interpolation (~1 nm)"
    if wcs_error is not None:
        raise ValueError("No valid SPHEREx spectral WCS or per-pixel wavelength and bandwidth maps were found.") from wcs_error
    return None, None, None


def _native_epsf(hdus: fits.HDUList, header, x: float, y: float):
    """Select the nearest in-file SPHEREx ePSF zone and sample its oversampled model."""
    table = next((h for h in hdus if h.data is not None and str(h.name).upper() == "EPSF" and getattr(h.data, "names", None)), None)
    if table is None:
        return None
    names = {name.upper(): name for name in table.data.names}
    if not {"XCENTER", "YCENTER", "EPSF"}.issubset(names):
        return None
    x_parent = 1 + x - float(header.get("CRPIX1A", 1))
    y_parent = 1 + y - float(header.get("CRPIX2A", 1))
    xs = np.asarray(table.data[names["XCENTER"]], dtype=float)
    ys = np.asarray(table.data[names["YCENTER"]], dtype=float)
    row = int(np.argmin((xs - x_parent) ** 2 + (ys - y_parent) ** 2))
    epsf = np.asarray(table.data[names["EPSF"]][row], dtype=np.float32)
    if epsf.ndim != 2 or not np.isfinite(epsf).any():
        return None
    epsf = np.maximum(np.nan_to_num(epsf), 0)
    total = float(epsf.sum())
    if total <= 0:
        return None
    epsf /= total
    sx, sy = max(1, int(table.header.get("OVSMPX", 5))), max(1, int(table.header.get("OVSMPY", 5)))
    radius = 5
    px = np.arange(int(np.floor(x)) - radius, int(np.floor(x)) + radius + 1)
    py = np.arange(int(np.floor(y)) - radius, int(np.floor(y)) + radius + 1)
    xx, yy = np.meshgrid(px, py)
    center_x, center_y = (epsf.shape[1] - 1) / 2, (epsf.shape[0] - 1) / 2
    sampled = map_coordinates(epsf, [center_y + (yy - y) * sy, center_x + (xx - x) * sx], order=3, mode="constant", cval=0)
    sampled = np.maximum(sampled, 0)
    if sampled.sum() <= 0:
        return None
    return sampled / sampled.sum()


def _pixel_solid_angles_sr(wcs: WCS, x: np.ndarray, y: np.ndarray):
    """Local spherical pixel solid angle derived from the celestial WCS Jacobian."""
    ra0, dec0 = wcs.pixel_to_world_values(x, y)
    # Full pixel steps are required; half-steps would return one quarter area.
    rax, decx = wcs.pixel_to_world_values(x + 1.0, y)
    ray, decy = wcs.pixel_to_world_values(x, y + 1.0)
    center = SkyCoord(ra0 * u.deg, dec0 * u.deg)
    dx_e, dx_n = center.spherical_offsets_to(SkyCoord(rax * u.deg, decx * u.deg))
    dy_e, dy_n = center.spherical_offsets_to(SkyCoord(ray * u.deg, decy * u.deg))
    return np.abs(dx_e.to_value(u.rad) * dy_n.to_value(u.rad) - dx_n.to_value(u.rad) * dy_e.to_value(u.rad))


def _fit_epsf_flux(data, valid, variance, wcs, x, y, psf, background_mask):
    """Variance-weighted ePSF amplitude and local planar background fit."""
    if psf is None:
        return None
    radius = psf.shape[0] // 2
    x0, y0 = int(np.floor(x)) - radius, int(np.floor(y)) - radius
    x1, y1 = x0 + psf.shape[1], y0 + psf.shape[0]
    cx0, cx1 = max(0, x0), min(data.shape[1], x1)
    cy0, cy1 = max(0, y0), min(data.shape[0], y1)
    if cx0 >= cx1 or cy0 >= cy1:
        return None
    model = psf[cy0-y0:cy1-y0, cx0-x0:cx1-x0]
    yy, xx = np.mgrid[cy0:cy1, cx0:cx1]
    good = valid[cy0:cy1, cx0:cx1] & np.isfinite(model)
    if variance is not None:
        var = variance[cy0:cy1, cx0:cx1]
        good &= np.isfinite(var) & (var > 0)
        weights = np.divide(1.0, var, out=np.zeros_like(var, dtype=float), where=good)
    else:
        weights = np.ones(model.shape, dtype=float)
    if good.sum() < 12:
        return None
    solid_angle = _pixel_solid_angles_sr(wcs, xx[good].astype(float), yy[good].astype(float))
    psf_intensity = np.divide(model[good], solid_angle, out=np.zeros_like(solid_angle), where=solid_angle > 0)
    design = np.column_stack((psf_intensity, np.ones(good.sum()), xx[good]-x, yy[good]-y))
    values = data[cy0:cy1, cx0:cx1][good]
    weighted = design * np.sqrt(weights[good])[:, None]
    coefficients, _, _, _ = np.linalg.lstsq(weighted, values * np.sqrt(weights[good]), rcond=None)
    covariance = np.linalg.pinv(weighted.T @ weighted)
    background_pixels = background_mask[cy0:cy1, cx0:cx1] & good
    local_background = float(np.median(data[cy0:cy1, cx0:cx1][background_pixels])) if background_pixels.sum() >= 5 else float(coefficients[1])
    return float(coefficients[0] * 1e12), float(np.sqrt(max(covariance[0, 0], 0)) * 1e12), local_background, int(good.sum())


def _mapped(image, valid, variance, source_wcs, target_wcs, shape):
    yy,xx=np.indices(shape,dtype=np.float64)
    world=target_wcs.pixel_to_world_values(xx,yy)
    sx,sy=source_wcs.world_to_pixel_values(*world)
    safe_x=np.where(np.isfinite(sx),sx,0);safe_y=np.where(np.isfinite(sy),sy,0)
    x0=np.floor(safe_x).astype(np.int64);y0=np.floor(safe_y).astype(np.int64)
    fx=sx-x0;fy=sy-y0
    data=np.zeros(shape,dtype=np.float64);support=np.zeros(shape,dtype=np.float64)
    mapped_var=np.zeros(shape,dtype=np.float64) if variance is not None else None
    inside=np.isfinite(sx)&np.isfinite(sy)&(sx>=0)&(sx<image.shape[1]-1)&(sy>=0)&(sy<image.shape[0]-1)
    for dx,dy,weight in ((0,0,(1-fx)*(1-fy)),(1,0,fx*(1-fy)),(0,1,(1-fx)*fy),(1,1,fx*fy)):
        xi=np.clip(x0+dx,0,image.shape[1]-1);yi=np.clip(y0+dy,0,image.shape[0]-1)
        pixel_valid=valid[yi,xi]&inside
        contribution=np.where(pixel_valid,weight,0)
        data+=np.where(pixel_valid,image[yi,xi],0)*contribution
        support+=contribution
        if mapped_var is not None:mapped_var+=np.where(pixel_valid,variance[yi,xi],0)*contribution**2
    good=inside&(support>.999)
    data=np.divide(data,support,out=np.full(shape,np.nan),where=good).astype(np.float32)
    if mapped_var is not None:
        mapped_var=np.divide(mapped_var,support**2,out=np.full(shape,np.nan),where=good).astype(np.float32)
        good &= np.isfinite(mapped_var)&(mapped_var>0)
    return data,good,mapped_var


def _compatibility(meta_a: dict[str, Any], meta_b: dict[str, Any], head_a, head_b):
    if not meta_a.get("detector") or meta_a.get("detector") != meta_b.get("detector"):
        raise ValueError("Select frames from the same detector array. Detector arrays are never blindly merged.")
    lo_a, hi_a = meta_a.get("wavelength_min_um"), meta_a.get("wavelength_max_um")
    lo_b, hi_b = meta_b.get("wavelength_min_um"), meta_b.get("wavelength_max_um")
    if None in (lo_a, hi_a, lo_b, hi_b):
        raise ValueError("Both observations need reported wavelength coverage before comparison.")
    overlap = max(0.0, min(float(hi_a), float(hi_b)) - max(float(lo_a), float(lo_b)))
    union = max(float(hi_a), float(hi_b)) - min(float(lo_a), float(lo_b))
    if union <= 0 or overlap / union < 0.8:
        raise ValueError("Wavelength coverage overlaps by less than 80%; these frames cannot be subtracted or stacked.")
    unit_a, unit_b = str(head_a.get("BUNIT", "")).strip(), str(head_b.get("BUNIT", "")).strip()
    if not unit_a or not unit_b:
        raise ValueError("Image units are missing; no pixel subtraction or stack is safe.")
    try:
        unit_factor = float((1 * u.Unit(unit_b)).to_value(u.Unit(unit_a)))
    except Exception as exc:
        raise ValueError("Image units are physically incompatible; no pixel subtraction or stack is safe.") from exc
    return {"wavelength_overlap_fraction": round(overlap / union, 4), "units": unit_a, "unit_scale_to_reference": unit_factor}


def _spectral_overlap_mask(hdus_a, shape_a, wcs_a, hdus_b, shape_b, wcs_b):
    """Return pixels whose calibrated channel intervals overlap after WCS registration."""
    wave_a, band_a, method_a = _wavelength_maps(hdus_a, shape_a)
    wave_b, band_b, method_b = _wavelength_maps(hdus_b, shape_b)
    if wave_a is None or wave_b is None or band_a is None or band_b is None:
        raise ValueError("Both FITS cutouts need per-pixel wavelength and bandwidth maps (CWAVE/CBAND or WCS-WAVE) for comparison.")
    wave_b_source, band_b_source = wave_b, band_b
    wave_b, valid_b, _ = _mapped(wave_b_source, np.isfinite(wave_b_source) & np.isfinite(band_b_source), None, wcs_b, wcs_a, shape_a)
    band_b, valid_width_b, _ = _mapped(band_b_source, np.isfinite(wave_b_source) & np.isfinite(band_b_source), None, wcs_b, wcs_a, shape_a)
    valid = np.isfinite(wave_a) & np.isfinite(band_a) & valid_b & valid_width_b & (band_a > 0) & (band_b > 0)
    overlaps = valid & (np.abs(wave_a - wave_b) <= (band_a + band_b) / 2)
    if overlaps.sum() < max(100, int(np.prod(shape_a) * .1)):
        raise ValueError("The FITS wavelength maps have less than 10% overlapping channel coverage after WCS registration.")
    return overlaps, {"wavelength_map_a": method_a, "wavelength_map_b": method_b, "wavelength_pixels": int(overlaps.sum())}


def _fwhm(header):
    for key in ("PSFFWHM", "FWHM", "PSF_FWHM", "SEEING"):
        value = header.get(key)
        try:
            if value is not None and float(value) > 0:
                return float(value)
        except (TypeError, ValueError):
            pass
    return None


def _gaussian_kernel(sigma: float):
    radius=max(1,int(np.ceil(4*sigma)));axis=np.arange(-radius,radius+1,dtype=float)
    kernel=np.exp(-.5*(axis/sigma)**2);kernel/=kernel.sum()
    return np.outer(kernel,kernel)


def _convolve_masked(data,mask,variance,sigma):
    if sigma<.08:return data,mask,variance
    kernel=_gaussian_kernel(sigma)
    support=fftconvolve(mask.astype(float),kernel,mode="same")
    output=fftconvolve(np.where(mask,data,0),kernel,mode="same")
    good=mask&(support>.999)
    output=np.divide(output,support,out=np.full(data.shape,np.nan),where=support>.999).astype(np.float32)
    out_var=None
    if variance is not None:
        var_kernel=kernel**2
        raw=fftconvolve(np.where(mask,variance,0),var_kernel,mode="same")
        out_var=np.divide(raw,support**2,out=np.full(data.shape,np.nan),where=support>.999).astype(np.float32)
        good &= np.isfinite(out_var)&(out_var>0)
    return output,good,out_var


def _epsf_sigma(hdus,header,shape):
    psf=_native_epsf(hdus,header,(shape[1]-1)/2,(shape[0]-1)/2)
    if psf is None:return None
    yy,xx=np.indices(psf.shape,dtype=float);total=psf.sum()
    cx=float((xx*psf).sum()/total);cy=float((yy*psf).sum()/total)
    variance=.5*float((((xx-cx)**2+(yy-cy)**2)*psf).sum()/total)
    return np.sqrt(max(variance,0))


def _match_gaussian_psf(a,mask_a,var_a,b,mask_b,var_b,head_a,head_b,hdus_a=None,hdus_b=None):
    epsf_a=_epsf_sigma(hdus_a,head_a,a.shape) if hdus_a is not None else None
    epsf_b=_epsf_sigma(hdus_b,head_b,b.shape) if hdus_b is not None else None
    if epsf_a is not None and epsf_b is not None:
        target=max(epsf_a,epsf_b)
        sigma_a=np.sqrt(max(target**2-epsf_a**2,0));sigma_b=np.sqrt(max(target**2-epsf_b**2,0))
        a,mask_a,var_a=_convolve_masked(a,mask_a,var_a,sigma_a)
        b,mask_b,var_b=_convolve_masked(b,mask_b,var_b,sigma_b)
        return a,mask_a,var_a,b,mask_b,var_b,"Local SPHEREx ePSF second moments matched with Gaussian kernels; spatially varying wings remain approximate"
    fa,fb=_fwhm(head_a),_fwhm(head_b)
    unit_a=str(head_a.get("PSFUNIT",head_a.get("FWHMUNIT",""))).lower()
    unit_b=str(head_b.get("PSFUNIT",head_b.get("FWHMUNIT",""))).lower()
    if fa is None or fb is None or unit_a not in {"pixel","pixels","pix"} or unit_b not in {"pixel","pixels","pix"}:
        return a,mask_a,var_a,b,mask_b,var_b,"PSF width missing or not in pixels; residuals are exploratory"
    target=max(fa,fb)/2.354820045
    sigma_a=np.sqrt(max(target**2-(fa/2.354820045)**2,0));sigma_b=np.sqrt(max(target**2-(fb/2.354820045)**2,0))
    a,mask_a,var_a=_convolve_masked(a,mask_a,var_a,sigma_a)
    b,mask_b,var_b=_convolve_masked(b,mask_b,var_b,sigma_b)
    return a,mask_a,var_a,b,mask_b,var_b,"Gaussian PSF-matched to the broader input using header FWHM in pixels"


def _png(array: np.ndarray, diverging=False):
    finite = array[np.isfinite(array)]
    if finite.size == 0:
        raise ValueError("No valid pixels remain after masking and alignment.")
    if diverging:
        limit = float(np.nanpercentile(np.abs(finite), 99.5)) or 1.0
        norm = np.clip(array / limit, -1, 1)
        norm = np.nan_to_num(norm, nan=0.0, posinf=0.0, neginf=0.0)
        rgb = np.zeros((*array.shape, 3), dtype=np.uint8)
        pos, neg = np.clip(norm, 0, 1), np.clip(-norm, 0, 1)
        rgb[..., 0] = (255 * np.maximum(pos, 0.08 * (1 - np.abs(norm)))).astype(np.uint8)
        rgb[..., 1] = (190 * (1 - np.abs(norm))).astype(np.uint8)
        rgb[..., 2] = (255 * np.maximum(neg, 0.08 * (1 - np.abs(norm)))).astype(np.uint8)
        rgb[~np.isfinite(array)] = 0
    else:
        low, high = np.nanpercentile(finite, [1, 99.5])
        if high <= low: high = low + 1
        norm = np.clip((array - low) / (high - low), 0, 1)
        norm = np.arcsinh(10 * norm) / np.arcsinh(10)
        gray = np.nan_to_num(norm * 255).astype(np.uint8)
        rgb = np.stack([gray, gray, gray], axis=-1)
    image = Image.fromarray(rgb, "RGB")
    image.thumbnail((1400, 1400), Image.Resampling.LANCZOS)
    digest = sha256(rgb.tobytes()).hexdigest()[:24]
    path = CACHE_DIR / f"{digest}.png"
    image.save(path, format="PNG", optimize=True)
    return f"/api/v1/previews/{path.name}"


def difference(a_bytes: bytes, b_bytes: bytes, meta_a: dict[str, Any], meta_b: dict[str, Any]):
    a = _planes(a_bytes); b = _planes(b_bytes)
    try:
        _, im_a, mask_a, var_a, wcs_a, head_a, hdus_a = a[:7]
        _, im_b, mask_b, var_b, wcs_b, head_b, hdus_b = b[:7]
        bg_a,bg_b=a[7],b[7]
        info = _compatibility(meta_a, meta_b, head_a, head_b)
        bg_level_a=float(np.nanmedian(im_a[bg_a])) if bg_a.sum()>=20 else float(np.nanmedian(im_a[mask_a]))
        bg_level_b=float(np.nanmedian(im_b[bg_b])) if bg_b.sum()>=20 else float(np.nanmedian(im_b[mask_b]))
        im_b = im_b * info["unit_scale_to_reference"]
        bg_level_b *= info["unit_scale_to_reference"]
        if var_b is not None: var_b = var_b * info["unit_scale_to_reference"] ** 2
        spectral_valid, spectral_info = _spectral_overlap_mask(hdus_a, im_a.shape, wcs_a, hdus_b, im_b.shape, wcs_b)
        im_b, mask_b, var_b = _mapped(im_b, mask_b, var_b, wcs_b, wcs_a, im_a.shape)
        im_a,mask_a,var_a,im_b,mask_b,var_b,psf_status=_match_gaussian_psf(im_a,mask_a,var_a,im_b,mask_b,var_b,head_a,head_b,hdus_a,hdus_b)
        valid = mask_a & mask_b & spectral_valid
        if valid.sum() < max(100, int(im_a.size * 0.1)):
            raise ValueError("Less than 10% of the reference image has valid common coverage.")
        difference_image = np.where(valid, (im_b - bg_level_b) - (im_a - bg_level_a), np.nan)
        uncertainty = None
        if var_a is not None and var_b is not None:
            uncertainty = np.sqrt(np.maximum(var_a + var_b, 0))
        product = fits.PrimaryHDU(difference_image.astype(np.float32), header=head_a)
        product.header["DIFFMETH"] = "WCS bilinear; median background"
        product.header["SRCFRAME"] = str(meta_a.get("observation_id", "A"))[:68]
        product.header["REFRAME"] = str(meta_b.get("observation_id", "B"))[:68]
        product.header["PSFNOTE"] = psf_status[:68]
        output_hdus = fits.HDUList([product,fits.ImageHDU((~valid).astype(np.uint8),name="DIFF_MASK")])
        if uncertainty is not None:
            output_hdus.append(fits.ImageHDU(uncertainty.astype(np.float32), name="DIFF_VARIANCE"))
        out = BytesIO(); output_hdus.writeto(out); output_hdus.close()
        fits_bytes = out.getvalue()
        return {"preview_url": _png(difference_image, True), "fits_bytes": fits_bytes,
                "parameters": {**info, **spectral_info, "method": "bilinear WCS reprojection, overlapping per-pixel bandpasses, invalid-pixel mask, per-frame median background subtraction", "sign": "later minus earlier", "valid_pixels": int(valid.sum()), "total_pixels": int(valid.size), "variance_propagated": uncertainty is not None, "psf_status": psf_status},
                "warnings": ["This is a comparison product, not a discovery classification.", psf_status]}
    finally:
        a[0].close(); b[0].close()


def stack(frames: list[tuple[bytes, dict[str, Any]]]):
    if len(frames) < 2 or len(frames) > 6:
        raise ValueError("Select between two and six compatible frames to stack.")
    planes = [_planes(payload) for payload, _ in frames]
    try:
        base = planes[0]; base_meta = frames[0][1]
        target_image, target_mask, target_var, target_wcs, base_header = base[1], base[2], base[3], base[4], base[5]
        unit_factors=[1.0]
        for i,p in enumerate(planes[1:],1):
            compatibility=_compatibility(base_meta,frames[i][1],base_header,p[5]);unit_factors.append(compatibility["unit_scale_to_reference"])
        background_levels=[float(np.nanmedian(p[1][p[7]]*unit_factors[i])) if p[7].sum()>=20 else float(np.nanmedian(p[1][p[2]]*unit_factors[i])) for i,p in enumerate(planes)]
        arrays = [target_image-background_levels[0]]; masks = [target_mask]; variances = [target_var]
        spectral_reference, spectral_info = _spectral_overlap_mask(base[0],target_image.shape,target_wcs,base[0],target_image.shape,target_wcs)
        masks[0] &= spectral_reference
        for i, p in enumerate(planes[1:], 1):
            _compatibility(base_meta, frames[i][1], base_header, p[5])
            spectral_valid,_ = _spectral_overlap_mask(base[0],target_image.shape,target_wcs,p[0],p[1].shape,p[4])
            arr, mask, var = _mapped(p[1], p[2], p[3], p[4], target_wcs, target_image.shape)
            arr *= unit_factors[i]
            if var is not None: var *= unit_factors[i] ** 2
            mask &= spectral_valid
            if mask.sum()<max(100,int(target_image.size*.1)):raise ValueError("A selected observation has less than 10% overlap with the stack reference image.")
            arrays.append(arr-background_levels[i]); masks.append(mask); variances.append(var)
        psfs=[_epsf_sigma(p[0],p[5],p[1].shape) for p in planes]
        psf_status="PSF unavailable; stack is exploratory"
        if all(value is not None for value in psfs):
            target=max(psfs)
            for i,(arr,mask,var) in enumerate(zip(arrays,masks,variances)):
                sigma=np.sqrt(max(target**2-psfs[i]**2,0))
                arrays[i],masks[i],variances[i]=_convolve_masked(arr,mask,var,sigma)
            psf_status="Local SPHEREx ePSF second moments matched with Gaussian kernels; spatially varying wings remain approximate"
        else:
            psfs=[_fwhm(p[5]) for p in planes]
            psf_units=[str(p[5].get("PSFUNIT",p[5].get("FWHMUNIT",""))).lower() for p in planes]
            if all(value is not None for value in psfs) and all(unit in {"pixel","pixels","pix"} for unit in psf_units):
                target=max(psfs)/2.354820045
                for i,(arr,mask,var) in enumerate(zip(arrays,masks,variances)):
                    arrays[i],masks[i],variances[i]=_convolve_masked(arr,mask,var,np.sqrt(max(target**2-(psfs[i]/2.354820045)**2,0)))
                psf_status="Gaussian FWHM-matched to broadest header width"
        valid_all = np.stack(masks)
        data_all = np.stack(arrays)
        if all(v is not None for v in variances):
            weights = np.stack([np.where(m & np.isfinite(v) & (v > 0), 1 / v, 0) for m,v in zip(masks,variances)])
            denom = weights.sum(axis=0)
            result = np.divide((np.nan_to_num(data_all) * weights).sum(axis=0), denom, out=np.full(target_image.shape, np.nan), where=denom > 0)
            uncertainty = np.divide(1, denom, out=np.full(target_image.shape, np.nan), where=denom > 0)
            method = "inverse-variance weighted mean"
        else:
            with np.errstate(invalid="ignore"):
                result = np.nanmedian(np.where(valid_all, data_all, np.nan), axis=0)
            uncertainty = None; method = "masked median; variance incomplete"
        result[valid_all.sum(axis=0) == 0] = np.nan
        hdu = fits.PrimaryHDU(result.astype(np.float32), header=base_header)
        hdu.header["STKMETH"] = method
        out_flags=(valid_all.sum(axis=0)==0).astype(np.uint8)
        hdus=fits.HDUList([hdu,fits.ImageHDU(out_flags,name="STACK_MASK")])
        if uncertainty is not None:hdus.append(fits.ImageHDU(uncertainty.astype(np.float32),name="VARIANCE"))
        output = BytesIO(); hdus.writeto(output)
        return {"preview_url": _png(result), "fits_bytes": output.getvalue(), "parameters": {"method": method, "frame_count": len(frames), "same_detector": True, "wcs_registered": True, **spectral_info, "variance_propagated": uncertainty is not None,"psf_status":psf_status},
                "warnings": ["Only the selected detector and overlapping wavelength coverage were combined.",psf_status]}
    finally:
        for p in planes: p[0].close()


def spectrum(frames: list[tuple[bytes, dict[str, Any]]], ra: float, dec: float, aperture_px: float = 3.0):
    if not frames or len(frames) > 24 or aperture_px < 1 or aperture_px > 20:
        raise ValueError("Provide one to 24 cutouts and an aperture radius between 1 and 20 pixels.")
    points = []
    for payload, meta in frames:
        p = _planes(payload)
        try:
            hdus, data, mask, variance, wcs, header = p[:6]
            background_mask = p[7]
            waves, widths, wave_method = _wavelength_maps(hdus, data.shape)
            if waves is None:
                continue
            image_unit=str(header.get("BUNIT", "")).strip()
            try:
                unit_scale=float((1 * u.Unit(image_unit)).to_value(u.MJy / u.sr))
            except Exception as exc:
                raise ValueError("Spectrum flux requires a surface-brightness BUNIT convertible to MJy/sr.") from exc
            # Normalize supported FITS surface-brightness units before applying WCS pixel solid angle.
            calibrated_data=data * unit_scale
            calibrated_variance=variance * unit_scale**2 if variance is not None else None
            x, y = wcs.world_to_pixel_values(ra, dec)
            if not np.isfinite(x+y) or x < 0 or y < 0 or x >= data.shape[1] or y >= data.shape[0]:
                continue
            wave_at_source = float(map_coordinates(waves, [[y], [x]], order=1, mode="nearest")[0])
            band_at_source = float(map_coordinates(widths, [[y], [x]], order=1, mode="nearest")[0]) if widths is not None else None
            if not np.isfinite(wave_at_source) or wave_at_source <= 0:
                continue
            psf = _native_epsf(hdus, header, float(x), float(y))
            fit = _fit_epsf_flux(calibrated_data, mask, calibrated_variance, wcs, float(x), float(y), psf, background_mask)
            method = "SPHEREx local ePSF weighted fit"
            if fit is None:
                yy, xx = np.indices(data.shape); rr = np.hypot(xx-x, yy-y)
                aperture = mask & (rr <= aperture_px)
                annulus = background_mask & (rr >= aperture_px*1.8) & (rr <= aperture_px*2.8)
                if aperture.sum() < 3 or annulus.sum() < 5:
                    continue
                background = float(np.nanmedian(calibrated_data[annulus]))
                solid_angle = _pixel_solid_angles_sr(wcs, xx[aperture].astype(float), yy[aperture].astype(float))
                flux = float(np.sum((calibrated_data[aperture]-background) * solid_angle) * 1e12)
                error = float(np.sqrt(np.sum(calibrated_variance[aperture] * solid_angle**2)) * 1e12) if calibrated_variance is not None else None
                used_pixels = int(aperture.sum())
                method = "aperture sum with local background and WCS pixel solid angle; no ePSF"
            else:
                flux, error, background, used_pixels = fit
            points.append({"wavelength_um":wave_at_source,"bandwidth_um":band_at_source,
                "wavelength_min_um":wave_at_source-band_at_source/2 if band_at_source else None,
                "wavelength_max_um":wave_at_source+band_at_source/2 if band_at_source else None,
                "flux":flux,"uncertainty":error,"unit":"uJy","image_unit":image_unit,"normalized_image_unit":"MJy/sr","input_to_mjy_sr_scale":unit_scale,
                "background_mjy_sr":background,"fit_method":method,"fit_pixels":used_pixels,
                "time":meta.get("observation_time_start"),"detector":meta.get("detector"),
                "observation_id":meta.get("observation_id"),"source_url":meta.get("source_url"),
                "wavelength_source":wave_method})
        finally: p[0].close()
    points.sort(key=lambda x:(x["wavelength_um"],x.get("time") or ""))
    if len({x["wavelength_um"] for x in points}) < 2:
        raise ValueError("At least two cutouts with valid SPHEREx spectral WCS and source coverage are required for a spectrum.")
    return {"ra": ra, "dec": dec, "aperture_radius_pixels": aperture_px, "points": points,
            "warnings": ["Fluxes use the in-file spatial ePSF when available; aperture fallback is marked per point.",
                "WCS-WAVE is an approximate visualization lookup (~1 nm); use separate CWAVE/CBAND calibration maps for precision science.",
                "These are independent exposure measurements, not an interpolated continuous spectrum."]}


def detect_sources(payload: bytes, meta: dict[str, Any], threshold_sigma: float = 5.0):
    if not 3 <= threshold_sigma <= 12: raise ValueError("Detection threshold must be between 3 and 12 sigma.")
    p = _planes(payload)
    try:
        _, data, valid, variance, wcs, header = p[:6]
        background_mask=p[7]
        if background_mask.sum()<max(20,int(data.size*.01)):background_mask=valid
        background = float(np.nanmedian(data[background_mask])); residual = data-background
        if variance is not None:
            snr = np.divide(residual, np.sqrt(variance), out=np.zeros_like(data), where=valid & (variance > 0))
        else:
            mad = float(np.nanmedian(np.abs(residual[valid] - np.nanmedian(residual[valid])))) * 1.4826 or 1.0
            snr = residual / mad
        peaks = (snr >= threshold_sigma) & valid & (snr == maximum_filter(snr, size=5))
        yx = np.argwhere(peaks)
        result=[]
        for y,x in yx[:1000]:
            ra,dec = wcs.pixel_to_world_values(float(x),float(y))
            peak_snr=float(snr[y,x]);fwhm_pix=_fwhm(header)
            psf_unit=str(header.get("PSFUNIT",header.get("FWHMUNIT",""))).lower()
            if fwhm_pix is None or psf_unit not in {"pixel","pixels","pix"}:
                sampled_psf=_native_epsf(p[0],header,float(x),float(y))
                if sampled_psf is not None:
                    py,px=np.indices(sampled_psf.shape,dtype=float);normal=sampled_psf.sum()
                    cx=float((px*sampled_psf).sum()/normal);cy=float((py*sampled_psf).sum()/normal)
                    sigma_pix=float(np.sqrt((((px-cx)**2+(py-cy)**2)*sampled_psf).sum()/(2*normal)))
                    fwhm_pix=2.354820045*sigma_pix
            positional_error=None
            if fwhm_pix is not None and peak_snr>0:
                center=SkyCoord(float(ra)*u.deg,float(dec)*u.deg,frame="icrs")
                ra_x,dec_x=wcs.pixel_to_world_values(float(x)+1,float(y));ra_y,dec_y=wcs.pixel_to_world_values(float(x),float(y)+1)
                scale_x=center.separation(SkyCoord(ra_x*u.deg,dec_x*u.deg)).arcsec
                scale_y=center.separation(SkyCoord(ra_y*u.deg,dec_y*u.deg)).arcsec
                scale=np.sqrt(scale_x*scale_y)
                positional_error=max(.001,float(fwhm_pix/(2.354820045*peak_snr)*scale))
            result.append({"x":float(x),"y":float(y),"ra":float(ra)%360,"dec":float(dec),"snr":peak_snr,"flux":float(data[y,x]-background),"astrometric_error_arcsec":positional_error,"position_error_model":"Gaussian FWHM/(2.355·SNR)" if positional_error is not None else None})
        return {"observation_id":meta.get("observation_id"),"time":meta.get("observation_time_start"),"detector":meta.get("detector"),"wavelength_min_um":meta.get("wavelength_min_um"),"wavelength_max_um":meta.get("wavelength_max_um"),"detections":result,"threshold_sigma":threshold_sigma,"method":"local maxima on quality-accepted pixels; SOURCE-only flag retained; local background excludes SOURCE pixels; variance plane when present, robust MAD otherwise","warning":"Automated detections require artifact review; they are not object classifications."}
    finally: p[0].close()


def tracklets(detection_sets: list[dict[str, Any]], match_arcsec: float = 30):
    if len(detection_sets) < 3: raise ValueError("Candidate tracklets require at least three usable epochs.")
    ordered=sorted(detection_sets,key=lambda x:x.get("time") or "")
    if len({x.get("time") for x in ordered})<3: raise ValueError("At least three distinct observation times are required for a tracklet.")
    if len({x.get("detector") for x in ordered}) != 1: raise ValueError("Tracklet inputs must use one detector array.")
    if len({(x.get("wavelength_min_um"),x.get("wavelength_max_um")) for x in ordered})!=1:raise ValueError("Tracklet inputs must use the same reported wavelength coverage.")
    def as_days(value):
        stamp=datetime.fromisoformat(str(value).replace("Z","+00:00"))
        return stamp.timestamp()/86400
    active=[[{**d,"epoch":0,"time":ordered[0].get("time")}]
            for d in ordered[0]["detections"]]
    # Greedy one-to-one nearest-neighbour matching in angular coordinates.
    for epoch,obs in enumerate(ordered[1:],1):
        candidates=[]
        now=as_days(obs.get("time"))
        for track in active:
            last=track[-1]
            if epoch-last["epoch"]>1: continue
            base_ra=float(track[0]["ra"]);base_dec=float(track[0]["dec"])
            def tangent(point):
                dra=np.deg2rad(((float(point["ra"])-base_ra+180)%360)-180)
                dec0=np.deg2rad(base_dec);dec=np.deg2rad(float(point["dec"]))
                denominator=np.sin(dec0)*np.sin(dec)+np.cos(dec0)*np.cos(dec)*np.cos(dra)
                if denominator<=0:return (np.inf,np.inf)
                east=np.cos(dec)*np.sin(dra)/denominator*np.rad2deg(1)
                north=(np.cos(dec0)*np.sin(dec)-np.sin(dec0)*np.cos(dec)*np.cos(dra))/denominator*np.rad2deg(1)
                return east,north
            if len(track)>=2:
                t0=as_days(track[0]["time"]);t1=as_days(last["time"])
                p0=np.asarray(tangent(track[0]));p1=np.asarray(tangent(last))
                velocity=(p1-p0)/max(t1-t0,1e-9)
                predicted=p0+velocity*(now-t0)
            else:predicted=np.asarray(tangent(last))
            for det in obs["detections"]:
                measured=np.asarray(tangent(det));sep=3600*float(np.linalg.norm(measured-predicted))
                if sep<=match_arcsec: candidates.append((sep,track,det))
        used_tracks=set(); used_det=set()
        for sep,track,det in sorted(candidates,key=lambda x:x[0]):
            if id(track) in used_tracks or id(det) in used_det: continue
            track.append({**det,"epoch":epoch,"time":obs.get("time")}); used_tracks.add(id(track)); used_det.add(id(det))
        active=[t for t in active if len(t)>=2 and t[-1]["epoch"]==epoch]
        active.extend([[{**d,"epoch":epoch,"time":obs.get("time")}] for d in obs["detections"] if id(d) not in used_det])
    candidates=[]
    for track in active:
        if len(track)<3: continue
        try:
            days=np.asarray([as_days(p["time"]) for p in track],dtype=float);days-=days[0]
            base_ra=track[0]["ra"]; dec0=float(np.mean([p["dec"] for p in track])); cosdec=np.cos(np.deg2rad(dec0))
            dra=np.asarray([((p["ra"]-base_ra+180)%360)-180 for p in track])*cosdec
            de=np.asarray([p["dec"]-track[0]["dec"] for p in track])
            east=float(np.polyfit(days,dra,1)[0])*3600;north=float(np.polyfit(days,de,1)[0])*3600
            speed=float(np.hypot(east,north));pa=float(np.degrees(np.arctan2(east,north))%360)
            residual_east=dra-np.polyval(np.polyfit(days,dra,1),days)
            residual_north=de-np.polyval(np.polyfit(days,de,1),days)
            residual_rms=float(np.sqrt(np.mean(residual_east**2+residual_north**2))*3600)
        except (ValueError,TypeError,KeyError,ZeroDivisionError):speed=None;pa=None
        if speed is None or speed<0.1 or residual_rms>match_arcsec:continue
        candidates.append({"candidate_id":sha256(repr([(p["ra"],p["dec"],p["time"]) for p in track]).encode()).hexdigest()[:12],"positions":track,"epoch_count":len(track),"status":"linear-motion candidate; orbit unverified","mean_snr":float(np.mean([p["snr"] for p in track])),"motion_arcsec_per_day":speed,"position_angle_deg":pa,"linear_fit_residual_arcsec_rms":residual_rms})
    return {"candidates":candidates,"match_radius_arcsec":match_arcsec,"warning":"Candidates require catalog cross-match and human artifact review. Linear motion is fitted; no orbit is fitted or validated."}
