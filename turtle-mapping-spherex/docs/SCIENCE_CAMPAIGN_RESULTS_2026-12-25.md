# Live SPHEREx DR1 science campaign — 2026-12-25

**Campaign status:** automated evidence PASS; independent scientific validation NOT PERFORMED.

- Workflow: [Live SPHEREx scientific validation #51774803274](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51774803274)
- Evidence artifact: [12 real DR1 FITS cutouts + machine-readable report (45 MB)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51774803274/artifacts/17844771458)
- Tested code commit: `d9a1e6d0f3e2d686bc7e75f8e95e04aa19cfa2a8`
- Archive: official IRSA SIA2 / SPHEREx DR1
- Target: 2MASS 21282814-0559310, ICRS RA 322.117265°, Dec −5.991964°
- Reference catalogue matches: 2MASS exact coordinate match; AllWISE counterpart 0.150 arcsec away.

## FITS structural coverage

Twelve official DR1 cutouts were retrieved: two observations for each of D1–D6. Every product passed the automated FITS structural screen for IMAGE, BUNIT, celestial WCS, FLAGS, VARIANCE and wavelength metadata.

| Detector | Products | FITS structural result | ePSF reference comparisons | Positive source fits |
|---|---:|---|---:|---:|
| D1 | 2 | PASS | 2/2 | 2 |
| D2 | 2 | PASS | 2/2 | 2 |
| D3 | 2 | PASS | 2/2 | 2 |
| D4 | 2 | PASS | 2/2 | 2 |
| D5 | 2 | PASS | 2/2 | 2 |
| D6 | 2 | PASS | 2/2 | 1 (one fit was correctly flagged degenerate) |
| **Total** | **12** | **6/6 detectors** | **12/12** | **11/12** |

All cutouts retained the expected science-image, quality, variance and wavelength information. The archive search returned 200 rows and reported that the result list was capped; this is a representative target campaign, not a full archive survey.

## Catalogue-based photometry diagnostic

The campaign matched the target against the 2MASS Point Source Catalog and AllWISE Source Catalog. Magnitudes were converted to flux density using catalogue zero points, then interpolated in log wavelength/log flux between the catalogue effective wavelengths.

Eight SPHEREx ePSF flux measurements fell within the available reference wavelength interval and were compared:

| Detector | Comparisons | Median fractional residual | Maximum absolute residual |
|---|---:|---:|---:|
| D2 | 2 | −9.03% | 13.47% |
| D3 | 2 | −3.33% | 6.52% |
| D4 | 2 | −3.61% | 6.18% |
| D5 | 2 | +0.14% | 1.14% |

D1 samples in this campaign are shorter than the 2MASS J reference point. D6 samples are longer than the AllWISE W2 effective wavelength. Those points were not extrapolated and are not included in the eight comparisons.

**Interpretation:** these are real-data SED consistency diagnostics, not a response-curve-integrated photometric calibration. Bandpass colour corrections, source variability, crowding, background, catalogue systematics and a larger isolated-star sample still need to be assessed by a qualified reviewer.

One D6 source fit returned a zero flux and zero uncertainty; the validator classifies it as `FIT_DEGENERATE`, not as a successful measurement. The second D6 observation produced a positive fit. This explicit failure is retained in the JSON report.

## PSF / official calibration comparison

The EPSF table embedded in each of the 12 science cutouts was compared numerically with the separately published official DR1 detector calibration FITS for the matching detector.

- Official calibration products downloaded for D1–D6.
- ePSF zone selected by the nearest detector-coordinate grid centre.
- Shape matched in all 12 comparisons.
- Maximum absolute pixel difference: **0.0** for all 12.
- RMS pixel difference: **0.0** for all 12.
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
