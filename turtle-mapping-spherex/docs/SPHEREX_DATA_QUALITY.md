# SPHEREx Level-2 FLAGS and VARIANCE conventions

## Authority and version scope

The bit assignments below follow the SPHEREx Explanatory Supplement, SSDC Data Product Specification SSDC-DP-017, version 2.1 (2026-11-10), Section 3.2.5, Table 16. The conventions are documented for SPHEREx Level-2 spectral-image products; do not apply them blindly to unrelated FITS products or other releases without checking that release's documentation.

Official reference: [SPHEREx Explanatory Supplement, SSDC-DP-017 v2.1](https://irsa.ipac.caltech.edu/data/SPHEREx/docs/SPHEREx_Expsupp.pdf).

## FLAGS is a bit field, not a categorical integer

A pixel may have more than one flag simultaneously. Test a bit with a bitwise AND against `1 << bit_number`; do not compare the complete pixel value to one flag value. The application now reports counts for each documented bit and separately counts pixels containing unknown bits.

| Flag | Bit | Interpretation in the official supplement |
|---|---:|---|
| TRANSIENT | 0 | Transient detected during sample-up-the-ramp processing |
| OVERFLOW | 1 | Overflow threshold reached |
| SUR_ERROR | 2 | On-board sample-up-the-ramp data handling/checksum error |
| NONFUNC | 6 | Permanently unusable pixel |
| DICHROIC | 7 | Low-throughput/incompatible dichroic corner pixel |
| MISSING_DATA | 9 | On-board data missing before SSDC ingest |
| HOT | 10 | Exposure-specific hot/noisy pixel |
| COLD | 11 | Exposure-specific low-response pixel |
| FULLSAMPLE | 12 | Informational full-sample-history flag; not usable for science per supplement |
| PHANMISS | 14 | Missing phantom pixels prevent correction |
| NONLINEAR | 15 | Unreliable nonlinearity correction |
| PERSIST | 17 | Persistence contamination above Level-2 threshold |
| OUTLIER | 19 | Outlier-pixel detection flag |
| CROSSTALK | 20 | Ordinary crosstalk contamination |
| SOURCE | 21 | Pixel mapped to a known source |
| GHOST | 22 | Optical ghost from a bright source in the exposure |
| GHOST_FPA | 23 | Cross-detector optical ghost flag (noted as currently unused/subsumed) |
| GHOST_EXT | 24 | Optical ghost from a bright source outside the field |
| STREAK | 25 | Detected streak, presumably from an object in Earth orbit |
| BLOOM | 26 | Source blooming |
| SNOWBALL | 27 | Snowball event |
| HALO | 28 | Transient-event halo; caution for science use |
| SATELLITE_HALO | 29 | Satellite-streak halo; not recommended for science use |

The table is a decoding aid, not a universal acceptance mask. Some flags have context-dependent meaning and the official supplement describes combinations for particular pipeline steps.

## Current application policy

The shared `quality_mask` is deliberately conservative:

- Retain a pixel with no set flag.
- Retain a pixel with only SOURCE (bit 21) set. A known-source pixel can be the target being measured; its source mask must not be mistaken for a detector defect.
- Reject SOURCE combined with any other set bit, any other documented flag, and any unknown bit.
- For local-background estimation, the analysis path uses only pixels with FLAGS equal to zero, so SOURCE pixels are not used as background samples.

This policy is used for application previews and exploratory analysis. It is not a claim that every retained pixel is suitable for every scientific measurement. A science campaign must state its target-specific mask policy, preserve the original FLAGS plane, and review relevant flag combinations against the official release documentation.

## VARIANCE convention

For the DR1/QR3 Level-2 spectral-image products, the `VARIANCE` extension is a per-pixel variance estimate. The image is calibrated surface brightness in MJy/sr; the corresponding variance is in (MJy/sr)^2. It is not a standard-deviation image. The supplement describes variance estimation and updates through the Level-2 processing chain; numerical positivity checks alone do not validate its calibration or covariance model.

When propagating independent-pixel variance through a linear weighted sum, use squared coefficients. For resampling weights `a_i`, the independent-noise approximation is `Var(sum(a_i * x_i)) = sum(a_i^2 * Var(x_i))`. Correlated noise introduced by resampling and other systematics require separate treatment. Do not silently square a VARIANCE plane or treat it as sigma.

The application must keep variance-based uncertainties distinct from any additional systematic uncertainty model. Missing, non-finite, non-positive, or undocumented variance should be surfaced as a limitation rather than silently treated as a validated noise model.

## Evidence boundary

A successful decode, mask operation, or finite-positive variance check is software/data-structure evidence only. It does not establish correct scientific calibration, photometric accuracy, PSF fidelity, or suitability for a particular target. See the [Scientific Validation Protocol](SCIENTIFIC_VALIDATION_PROTOCOL.md) and [Scientific Validation Report Template](SCIENTIFIC_VALIDATION_REPORT_TEMPLATE.md) for the required quantitative and independent-review evidence.


## Official fiducial response curves

IRSA publishes laboratory-derived normalized SPHEREx transmission curves in [SPHEREx Spectral Calibrations](https://irsa.ipac.caltech.edu/data/SPHEREx/docs/spherex_spectral_calibrations.html). The accompanying [delivery specification](https://irsa.ipac.caltech.edu/data/SPHEREx/docs/SPHERExSpectralFiles_202607.pdf) describes 17, 34, 51 and 68 sub-channel resolutions. The middle-pixel (`Cent`) response is recommended for an individual measurement; the all-pixel (`Allpix`) curve represents a channel-averaged response. For off-centre pixels, the middle-pixel curve is shifted in wavelength to the local calibrated centre.

The repository's `scripts/validate_bandpass_photometry.py` implements the normalized response-weighted F_nu integral for a supplied high-resolution reference spectrum and refuses wavelength extrapolation. Its output is explicitly diagnostic-only. The calibration package is a fiducial laboratory product and should not be mistaken for the full per-pixel pipeline calibration or an absolute photometric zero point.
