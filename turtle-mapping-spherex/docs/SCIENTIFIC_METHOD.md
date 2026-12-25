# Scientific method and limits

## Archive products

SPHEREx spectral-image products are multi-extension FITS files. The app keeps archive ID, collection/release, observation time, detector, wavelength bounds, source URL, units, flags/variance availability, WCS status, and a checksum where returned. A display stretch is visualization only. The SPHEREx Level-2 FLAGS plane is treated as a bit field using the documented SSDC-DP-017 v2.1 bit assignments. The application reports per-bit counts, retains nominal and SOURCE-only pixels under a conservative exploratory policy, and excludes all other/unknown flagged pixels from the shared quality mask. Local-background samples use only unflagged pixels. This is not a universal science mask; see [SPHEREx Data Quality](SPHEREX_DATA_QUALITY.md). The DR1 VARIANCE plane represents per-pixel variance in (MJy/sr)^2, not standard deviation; positivity checks do not certify its calibration or account for correlated resampling noise.

## Difference and stack

Frames are rejected unless detector matches, wavelength intervals overlap by at least 80%, image units are physically convertible, and celestial WCS is present. The later image is resampled to the earlier image grid using Astropy WCS transforms and bilinear interpolation. Per-pixel spectral maps must also overlap. Invalid pixels are masked; background medians are subtracted before the later-minus-earlier difference. Variance is propagated if both inputs include a recognizable variance plane.

PSF matching first uses the in-file ePSF second moment and falls back to pixel-valued FWHM headers. If neither is available, the output carries an explicit exploratory warning. This implementation does not solve spatially varying PSFs, photometric scale variations, correlated resampling noise, or instrument calibration. A warning-bearing product is not a discovery claim. Detector stacks never mix arrays; they use inverse-variance weighting if all selected frames provide variance, otherwise a masked median.

## Wavelength and candidate products

Spectrum extraction requires at least two distinct wavelength bands and per-pixel wavelength information. Same-shape `CWAVE`/`CBAND` calibration maps are preferred; a SPHEREx WCS-WAVE extension is a coarser fallback. Surface-brightness units convertible to MJy/sr are normalized before applying local ePSF or aperture photometry and WCS pixel solid angles; uncertainty is propagated when a variance plane is available. It does not interpolate absent wavelengths. Observations can be non-simultaneous, so the output remains observed band flux-density samples, not a continuous spectrum.

Source detection uses a local-maximum threshold over a variance plane, or robust MAD if variance is absent. Tracklets require at least three distinct epochs, one detector, and matching reported wavelength bounds. Linking is nearest-neighbor and does not fit a new orbit or check every artifact/catalog source. Results are labeled unverified candidates. A separate known-body tool retrieves a named object's published orbit from JPL SBDB and calculates Horizons geocentric positions at the detection epochs; residuals are a screening comparison, not confirmation. Spacecraft parallax and a new-object orbit solution are not modeled.

## Catalog overlays

Gaia DR3, AllWISE, and SIMBAD are fetched from their public TAP services and projected through the selected FITS WCS. Transient upstream errors are retried; successful responses are cached and can be served stale for up to a day during a network outage. Gaia proper motions are advanced to the selected exposure epoch when available. Source-to-catalog associations use one-to-one angular matches with reported astrometric uncertainties where available. They remain candidates because catalog epochs, passbands, resolution, parallax, and radial motion are not fully reconciled.

## Required next validation

The repository includes a response-weighted integration utility at `scripts/validate_bandpass_photometry.py`; it requires the official IRSA fiducial response tarball, a high-resolution reference spectrum, and the correct detector/sub-channel mapping. Its output is diagnostic only and has not replaced the existing catalogue interpolation in the live campaign. The live target-fit report also retains radial and quadrant residual diagnostics to help triage D1–D4, but those metrics do not identify a unique cause.

Validate the implementation on representative official SPHEREx FITS files for each detector and release. Confirm extension names, CWAVE units, variance conventions, PSF width units, saturation/contamination flags, registered-star residuals, flux scale, and null/control fields. Keep all input IDs, timestamps, source URLs, checksums, and processing parameters with published results.

## Detector-to-band assignment in CALSPEC comparisons

For each measured FITS source, the response band is derived from its measured CWAVE by nearest matching the official 68-subchannel middle-pixel response curves across all six SPHEREx bands. Detector IDs are not assumed to equal wavelength-band numbers. A CWAVE outside the local channel-spacing tolerance is recorded as a failed comparison; any failed measured comparison makes the bandpass report `PARTIAL_WITH_FAILURES` and fails the automated campaign step.
