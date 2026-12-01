# Scientific method and limits

## Archive products

SPHEREx spectral-image products are multi-extension FITS files. The app keeps archive ID, collection/release, observation time, detector, wavelength bounds, source URL, units, flags/variance availability, WCS status, and a checksum where returned. A display stretch is visualization only. An available FLAGS extension is masked where nonzero, but flag bits are not decoded into named instrument conditions.

## Difference and stack

Frames are rejected unless detector matches, wavelength intervals overlap by at least 80%, image units are physically convertible, and celestial WCS is present. The later image is resampled to the earlier image grid using Astropy WCS transforms and bilinear interpolation. Per-pixel spectral maps must also overlap. Invalid pixels are masked; background medians are subtracted before the later-minus-earlier difference. Variance is propagated if both inputs include a recognizable variance plane.

PSF matching first uses the in-file ePSF second moment and falls back to pixel-valued FWHM headers. If neither is available, the output carries an explicit exploratory warning. This implementation does not solve spatially varying PSFs, photometric scale variations, correlated resampling noise, or instrument calibration. A warning-bearing product is not a discovery claim. Detector stacks never mix arrays; they use inverse-variance weighting if all selected frames provide variance, otherwise a masked median.

## Wavelength and candidate products

Spectrum extraction requires at least two distinct wavelength bands and per-pixel wavelength information. Same-shape `CWAVE`/`CBAND` calibration maps are preferred; a SPHEREx WCS-WAVE extension is a coarser fallback. Surface-brightness units convertible to MJy/sr are normalized before applying local ePSF or aperture photometry and WCS pixel solid angles; uncertainty is propagated when a variance plane is available. It does not interpolate absent wavelengths. Observations can be non-simultaneous, so the output remains observed band flux-density samples, not a continuous spectrum.

Source detection uses a local-maximum threshold over a variance plane, or robust MAD if variance is absent. Tracklets require at least three distinct epochs, one detector, and matching reported wavelength bounds. Linking is nearest-neighbor and does not fit a new orbit or check every artifact/catalog source. Results are labeled unverified candidates. A separate known-body tool retrieves a named object's published orbit from JPL SBDB and calculates Horizons geocentric positions at the detection epochs; residuals are a screening comparison, not confirmation. Spacecraft parallax and a new-object orbit solution are not modeled.

## Catalog overlays

Gaia DR3, AllWISE, and SIMBAD are fetched from their public TAP services and projected through the selected FITS WCS. Transient upstream errors are retried; successful responses are cached and can be served stale for up to a day during a network outage. Gaia proper motions are advanced to the selected exposure epoch when available. Source-to-catalog associations use one-to-one angular matches with reported astrometric uncertainties where available. They remain candidates because catalog epochs, passbands, resolution, parallax, and radial motion are not fully reconciled.

## Required next validation

Validate the implementation on representative official SPHEREx FITS files for each detector and release. Confirm extension names, CWAVE units, variance conventions, PSF width units, saturation/contamination flags, registered-star residuals, flux scale, and null/control fields. Keep all input IDs, timestamps, source URLs, checksums, and processing parameters with published results.
