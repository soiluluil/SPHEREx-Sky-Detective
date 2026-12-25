"""Conservative FITS inspection and display-only preview generation."""

from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import Path
from typing import Any

import numpy as np
from astropy.io import fits
from astropy.wcs import WCS
from astropy.nddata import Cutout2D
from astropy.coordinates import SkyCoord
from astropy import units as u
from PIL import Image
from astropy.visualization import ZScaleInterval

CACHE_DIR = Path(__file__).resolve().parents[1] / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _prune_cache(directory: Path, max_bytes: int, keep: Path) -> None:
    """Keep derived products bounded when the archive is browsed repeatedly."""
    files = [p for p in directory.glob("*") if p.is_file() and p != keep]
    total = sum(p.stat().st_size for p in files) + (keep.stat().st_size if keep.exists() else 0)
    for path in sorted(files, key=lambda p: p.stat().st_mtime):
        if total <= max_bytes:
            break
        try:
            size = path.stat().st_size
            path.unlink()
            total -= size
        except FileNotFoundError:
            pass


def make_cutout_fits(fits_bytes:bytes,ra:float,dec:float,radius_deg:float,max_side:int=2048)->bytes:
    """Create a WCS-centered, size-limited cutout from a published private FITS upload."""
    with fits.open(BytesIO(fits_bytes),memmap=False,lazy_load_hdus=False) as source:
        image=next((h for h in source if h.data is not None and getattr(h.data,"ndim",0)==2 and str(h.name).upper() in {"IMAGE","SCI","PRIMARY"}),None)
        if image is None:image=next((h for h in source if h.data is not None and getattr(h.data,"ndim",0)==2),None)
        if image is None:raise ValueError("FITS product has no 2-D image plane.")
        wcs=WCS(image.header).celestial
        if not wcs.has_celestial:raise ValueError("Uploaded FITS has no celestial WCS and cannot be sky-cut out.")
        target=SkyCoord(ra=ra*u.deg,dec=dec*u.deg,frame="icrs")
        size=radius_deg*2*u.deg
        cut=Cutout2D(image.data,position=target,size=size,wcs=wcs,mode="partial",fill_value=np.nan)
        if max(cut.data.shape)>max_side:raise ValueError("Requested sky cutout exceeds the 2048-pixel side limit; reduce the field radius.")
        out=fits.HDUList([h.copy() for h in source])
        for h in out:
            if h.data is None or getattr(h.data,"shape",None)!=image.data.shape:continue
            flag_plane=str(h.name).upper() in {"FLAGS","DQ","MASK"}
            values=np.asarray(h.data) if flag_plane else np.asarray(h.data,dtype=np.float32)
            fill=1 if flag_plane else np.nan
            plane=Cutout2D(values,position=target,size=size,wcs=wcs,mode="partial",fill_value=fill)
            h.data=plane.data
            h.header.update(plane.wcs.to_header())
        buffer=BytesIO();out.writeto(buffer);out.close()
        return buffer.getvalue()


def _find_hdu(hdus: fits.HDUList, names: set[str]):
    for hdu in hdus:
        if str(hdu.header.get("EXTNAME", "")).strip().upper() in names and hdu.data is not None:
            return hdu
    return None


# SPHEREx Explanatory Supplement SSDC-DP-017 v2.1 (2026-11-10),
# Table 16: Level-2 spectral-image flag bit assignments.
SPHEREX_FLAG_BITS = {
    "TRANSIENT": 0,
    "OVERFLOW": 1,
    "SUR_ERROR": 2,
    "NONFUNC": 6,
    "DICHROIC": 7,
    "MISSING_DATA": 9,
    "HOT": 10,
    "COLD": 11,
    "FULLSAMPLE": 12,
    "PHANMISS": 14,
    "NONLINEAR": 15,
    "PERSIST": 17,
    "OUTLIER": 19,
    "CROSSTALK": 20,
    "SOURCE": 21,
    "GHOST": 22,
    "GHOST_FPA": 23,
    "GHOST_EXT": 24,
    "STREAK": 25,
    "BLOOM": 26,
    "SNOWBALL": 27,
    "HALO": 28,
    "SATELLITE_HALO": 29,
}
SOURCE_FLAG_MASK = np.uint64(1 << SPHEREX_FLAG_BITS["SOURCE"])
KNOWN_FLAG_MASK = np.uint64(sum(1 << bit for bit in SPHEREX_FLAG_BITS.values()))


def quality_mask(flags: np.ndarray) -> np.ndarray:
    """Return the conservative display/analysis mask used by this workbench.

    Nominal pixels and SOURCE-only pixels are retained. Any other set bit is
    excluded, including combinations of SOURCE with a bad-quality flag.
    This is an application policy, not a substitute for a use-case-specific
    mask approved against the official SPHEREx release documentation.
    """
    values = np.asarray(flags, dtype=np.uint64)
    return (values & ~SOURCE_FLAG_MASK) == 0


def summarize_spherex_flags(flags: np.ndarray) -> dict[str, Any]:
    """Count documented SPHEREx Level-2 flag bits without guessing unknown bits."""
    values = np.asarray(flags, dtype=np.uint64)
    summary = {
        name: int(np.count_nonzero(values & np.uint64(1 << bit)))
        for name, bit in SPHEREX_FLAG_BITS.items()
    }
    unknown_mask = values & ~KNOWN_FLAG_MASK
    summary["UNKNOWN_BITS"] = int(np.count_nonzero(unknown_mask))
    summary["PIXELS_WITH_ANY_FLAG"] = int(np.count_nonzero(values))
    return summary


def _safe_header_value(header: fits.Header, *keys: str) -> Any:
    for key in keys:
        value = header.get(key)
        if value is not None:
            return str(value)
    return None


def inspect_and_preview(fits_bytes: bytes, observation: dict[str, Any], stretch: str = "asinh", brightness: int = 0, contrast: int = 100) -> dict[str, Any]:
    digest = sha256(fits_bytes).hexdigest()
    preview_name = f"{digest}-{stretch}-{brightness+50:03d}-{contrast:03d}.png"
    preview_path = CACHE_DIR / preview_name
    raw_dir=CACHE_DIR/"raw"; raw_dir.mkdir(exist_ok=True)
    raw_path=raw_dir/f"{digest}.fits"
    if not raw_path.exists(): raw_path.write_bytes(fits_bytes)
    _prune_cache(raw_dir, 1024 * 1024 * 1024, raw_path)
    try:
        with fits.open(BytesIO(fits_bytes), memmap=False, ignore_missing_end=True) as hdus:
            image_hdu = _find_hdu(hdus, {"IMAGE", "SCI", "PRIMARY"})
            if image_hdu is None:
                image_hdu = next((h for h in hdus if h.data is not None and getattr(h.data, "ndim", 0) == 2), None)
            if image_hdu is None or image_hdu.data is None or image_hdu.data.ndim != 2:
                raise ValueError("No two-dimensional science image was found in this FITS cutout")
            data = np.asarray(image_hdu.data, dtype=np.float32)
            valid = np.isfinite(data)
            flags_hdu = _find_hdu(hdus, {"FLAGS", "DQ", "MASK"})
            variance_hdu = _find_hdu(hdus, {"VARIANCE", "VAR", "UNCERTAINTY"})
            if flags_hdu is not None and flags_hdu.data is not None and flags_hdu.data.shape == data.shape:
                valid &= quality_mask(flags_hdu.data)
            finite = data[valid]
            if finite.size < 16:
                valid = np.isfinite(data)
                finite = data[valid]
            if finite.size == 0:
                raise ValueError("This cutout has no finite image pixels to preview")
            if stretch not in {"asinh","linear","zscale"}: raise ValueError("Unknown display stretch.")
            if stretch=="zscale": low,high=ZScaleInterval(contrast=.25,n_samples=1000).get_limits(finite)
            else: low, high = np.nanpercentile(finite, [1.0, 99.5])
            if not np.isfinite(high) or high <= low:
                high = low + 1.0
            scaled = np.zeros(data.shape, dtype=np.uint8)
            norm = np.clip((data - low) / (high - low), 0, 1)
            if stretch=="asinh": norm = np.arcsinh(10 * norm) / np.arcsinh(10)
            norm=np.clip((norm-.5)*(contrast/100)+.5+brightness/100,0,1)
            scaled[np.isfinite(data)] = np.asarray(norm[np.isfinite(data)] * 255, dtype=np.uint8)
            rgb = np.stack([scaled, np.asarray(scaled * 0.78, dtype=np.uint8), np.asarray(scaled * 0.54, dtype=np.uint8)], axis=-1)
            image = Image.fromarray(rgb, "RGB")
            image.thumbnail((900, 900), Image.Resampling.LANCZOS)
            image.save(preview_path, format="PNG", optimize=True)
            _prune_cache(CACHE_DIR, 512 * 1024 * 1024, preview_path)
            header = image_hdu.header
            wcs_center_ra_deg = None
            wcs_center_dec_deg = None
            wcs_center_offset_arcsec = None
            try:
                celestial_wcs = WCS(header).celestial
                has_celestial_wcs = bool(celestial_wcs.has_celestial)
                if has_celestial_wcs:
                    center_coord = celestial_wcs.pixel_to_world((data.shape[1] - 1) / 2, (data.shape[0] - 1) / 2)
                    wcs_center_ra_deg = float(center_coord.ra.deg)
                    wcs_center_dec_deg = float(center_coord.dec.deg)
                    requested_ra = observation.get("requested_ra_deg")
                    requested_dec = observation.get("requested_dec_deg")
                    if requested_ra is not None and requested_dec is not None:
                        requested_coord = SkyCoord(ra=float(requested_ra) * u.deg, dec=float(requested_dec) * u.deg, frame="icrs")
                        wcs_center_offset_arcsec = float(requested_coord.separation(center_coord).arcsec)
            except Exception:
                has_celestial_wcs = False
            names = [str(h.header.get("EXTNAME", "PRIMARY")) for h in hdus]
            return {
                **observation,
                "preview_url": f"/api/v1/previews/{preview_name}",
                "fits_checksum_sha256": digest,
                "fits_size_bytes": len(fits_bytes),
                "fits_hdus": names,
                "image_shape": list(data.shape),
                "image_unit": _safe_header_value(header, "BUNIT"),
                "has_celestial_wcs": has_celestial_wcs,
                "wcs_center_ra_deg": wcs_center_ra_deg,
                "wcs_center_dec_deg": wcs_center_dec_deg,
                "wcs_center_offset_arcsec": wcs_center_offset_arcsec,
                "flags_available": flags_hdu is not None,
                "variance_available": variance_hdu is not None,
                "quality_status": "Documented SPHEREx Level-2 bits counted; nominal and SOURCE-only pixels retained by conservative application policy" if flags_hdu is not None else "no recognizable flag extension",
                "flag_bit_counts": summarize_spherex_flags(flags_hdu.data) if flags_hdu is not None and flags_hdu.data is not None and flags_hdu.data.shape == data.shape else None,
                "display_stretch": stretch,
                "science_warning": "Display preview only; no WCS registration, photometric scaling, PSF matching, or validated subtraction has been applied.",
            }
    except (OSError, ValueError, TypeError) as exc:
        raise ValueError(f"Unable to inspect FITS cutout: {exc}") from exc
