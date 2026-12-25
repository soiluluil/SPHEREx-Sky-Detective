# Live SPHEREx DR1 science campaign — 2026-12-25

**Campaign status:** automated evidence PASS; independent scientific validation NOT PERFORMED.

- Workflow: [Live SPHEREx scientific validation #51775481340](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51775481340)
- Evidence artifact: [18 real DR1 FITS cutouts + machine-readable report (67.6 MB)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51775481340/artifacts/17843379769)
- Tested code commit: `1b4f561e98056833ecef585dce817aa162413545`
- Archive: official IRSA SIA2 / SPHEREx DR1
- Target: 2MASS 21282814-0559310, ICRS RA 322.117265°, Dec −5.991964°
- Reference catalogue matches: 2MASS exact coordinate match; AllWISE counterpart 0.150 arcsec away.

## FITS structural coverage

Eighteen official DR1 cutouts were retrieved: three observations for each of D1–D6. Every product passed the automated FITS structural screen for IMAGE, BUNIT, celestial WCS, FLAGS, VARIANCE and wavelength metadata.

| Detector | Products | FITS structural result | ePSF reference comparisons | Positive source fits |
|---|---:|---|---:|---:|
| D1 | 3 | PASS | 3/3 | 3 |
| D2 | 3 | PASS | 3/3 | 3 |
| D3 | 3 | PASS | 3/3 | 3 |
| D4 | 3 | PASS | 3/3 | 3 |
| D5 | 3 | PASS | 3/3 | 3 |
| D6 | 3 | PASS | 3/3 | 2 (one fit was correctly flagged degenerate) |
| **Total** | **18** | **6/6 detectors** | **18/18** | **17/18** |

All cutouts retained the expected science-image, quality, variance and wavelength information. The archive search returned 200 rows and reported that the result list was capped; this is a representative target campaign, not a full archive survey.

## Catalogue-based photometry diagnostic

The campaign matched the target against the 2MASS Point Source Catalog and AllWISE Source Catalog. Magnitudes were converted to flux density using catalogue zero points, then interpolated in log wavelength/log flux between the catalogue effective wavelengths.

Thirteen SPHEREx ePSF flux measurements fell within the available reference wavelength interval and were compared:

| Detector | Comparisons | Median fractional residual | Maximum absolute residual |
|---|---:|---:|---:|
| D2 | 3 | −4.59% | 17.24% |
| D3 | 3 | −1.02% | 6.52% |
| D4 | 3 | −2.53% | 6.18% |
| D5 | 3 | −0.06% | 1.14% |
| D6 | 1 | −1.40% | 1.40% |

D1 samples in this campaign are shorter than the 2MASS J reference point. One D6 point at 4.53 µm falls within the W2 reference interval; the two longer D6 points are not extrapolated. The 13 comparisons are therefore D2–D6, with no D1 comparison.

**Interpretation:** these are real-data SED consistency diagnostics, not a response-curve-integrated photometric calibration. Bandpass colour corrections, source variability, crowding, background, catalogue systematics and a larger isolated-star sample still need to be assessed by a qualified reviewer.

One D6 source fit returned a zero flux and zero uncertainty; the validator classifies it as `FIT_DEGENERATE`, not as a successful measurement. The other two D6 observations produced positive fits. This explicit failure is retained in the JSON report.

## PSF / official calibration comparison

The EPSF table embedded in each of the 18 science cutouts was compared numerically with the separately published official DR1 detector calibration FITS for the matching detector.

- Official calibration products downloaded for D1–D6.
- ePSF zone selected by the nearest detector-coordinate grid centre.
- Shape matched in all 12 comparisons.
- Maximum absolute pixel difference: **0.0** for all 18.
- RMS pixel difference: **0.0** for all 18.
- Normalized model sums: approximately 1.0.

This verifies that the ePSF calibration table embedded in these science cutouts matches the separately published official calibration file. It does **not** establish empirical PSF residual quality against a population of isolated stars, nor does it validate every detector zone, field position, release or source morphology.

## Wavelength and uncertainty caveats

Per-pixel wavelengths in this run were obtained from the SPHEREx WCS-WAVE lookup path described by the application as visualization accuracy (~1 nm). The campaign also used the product VARIANCE plane in the variance-weighted ePSF fit. These are reproducible algorithmic measurements, but the spectral wavelength map and flux comparison should not be presented as final instrument calibration without checking the official release conventions and independent reference calculations.

## Remaining independent sign-off

- **Independent scientific reviewer:** NOT PERFORMED. A qualified reviewer must inspect the raw FITS artifact, residuals, masks, variance convention, wavelength interpretation and catalogue assumptions, then sign a dated report.
- **Broader science matrix:** not complete. This campaign covers one target and DR1 only; more sky positions, isolated stars, blank-sky controls, crowded fields, quality-flag edge cases and additional release/product classes remain.
- **Photometry:** catalogue consistency diagnostic completed; bandpass-integrated calibration and a larger standard-star residual analysis remain.
- **PSF:** official calibration table identity verified; empirical stellar PSF residual distribution remains.

The overall automated campaign status is PASS for the scoped six-detector structural, ePSF-reference and minimum catalogue-diagnostic checks. The scientific release status remains **NOT_PERFORMED / awaiting independent review** until the outstanding quantitative controls and reviewer sign-off are completed.
