# Live SPHEREx DR1 science campaign — 2026-12-25

**Campaign status:** automated core checks PASS_WITH_REVIEW_FLAGS; independent scientific validation NOT PERFORMED.

- Workflow: [Live SPHEREx scientific validation #51781074524](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781074524)
- Evidence artifact: [18 real DR1 FITS cutouts + machine-readable report (67.6 MB)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51775481340/artifacts/17847006359)
- Tested code commit: `bed7992ee6f8a3416caf2e6f10f68b395aecfc96`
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

All cutouts retained the expected science-image, quality, variance and wavelength information. The archive search returned 200 rows and reported that the result list was capped (D1: 24, D2: 35, D3: 41, D4: 24, D5: 35, D6: 41 in the returned subset); this is a representative target campaign, not a full archive survey.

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
- Shape matched in all 18 comparisons.
- Maximum absolute pixel difference: **0.0** for all 18.
- RMS pixel difference: **0.0** for all 18.
- Normalized model sums: approximately 1.0.

This verifies that the ePSF calibration table embedded in these science cutouts matches the separately published official calibration file. It does **not** establish empirical PSF residual quality against a population of isolated stars, nor does it validate every detector zone, field position, release or source morphology.


## Off-source control diagnostic

Four offset ePSF fits were measured per science cutout, for **72/72 successful control measurements**:

- Median absolute control SNR: **1.13**.
- Controls above 5σ: **0**.
- Failed or unavailable controls: **0**.

These positions are local off-source candidates, not certified blank sky. A high-SNR control could contain a real neighbouring source; visual inspection and catalogue cross-match remain necessary before using them as null controls.

## Empirical target-fit residual diagnostics

The campaign records residual RMS, robust residual MAD and variance-weighted reduced chi-square for each target ePSF fit. Median per-detector results:

| Detector | Fits | Median residual RMS (native units) | Median reduced chi-square | Triage |
|---|---:|---:|---:|---|
| D1 | 3 | 0.2406 | 8.36 | Review flag |
| D2 | 3 | 0.2842 | 12.97 | Review flag |
| D3 | 3 | 0.5496 | 17.02 | Review flag |
| D4 | 3 | 0.0967 | 5.22 | Review flag |
| D5 | 3 | 0.0863 | 1.67 | No threshold flag |
| D6 | 3 | 0.0829 | 1.48 | No threshold flag |

A reduced chi-square of 5 is used only as a diagnostic triage trigger, not as a predeclared scientific acceptance threshold. D1–D4 are explicitly flagged for review of variance calibration, ePSF mismatch, crowding and background treatment. These are target-fit residual diagnostics from one field, not an isolated-standard-star population or independent PSF validation.

The machine-readable report marks the scoped campaign `PASS_WITH_REVIEW_FLAGS`, not an unqualified science PASS.

## Wavelength and uncertainty caveats

Per-pixel wavelengths in this run were obtained from the SPHEREx WCS-WAVE lookup path described by the application as visualization accuracy (~1 nm). The campaign also used the product VARIANCE plane in the variance-weighted ePSF fit. These are reproducible algorithmic measurements, but the spectral wavelength map and flux comparison should not be presented as final instrument calibration without checking the official release conventions and independent reference calculations.


## Latest rerun with PSF residual and off-source controls

The expanded validator was rerun on the latest PR commit `bed7992ee6f8a3416caf2e6f10f68b395aecfc96`:

- Workflow: [Live SPHEREx scientific validation #51781074524](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781074524)
- Artifact: [18 raw DR1 FITS cutouts and JSON report (67.6 MB)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781074524/artifacts/17847006359)
- Automated result: `PASS_WITH_REVIEW_FLAGS` (not scientific sign-off).
- Source-fit coverage: 17 measured fits, one degenerate fit.
- Off-source diagnostics: 72/72 offset ePSF fits measured; median absolute SNR 1.13; zero controls exceeded 5σ. These offsets are not certified blank sky and still need visual/catalogue screening.
- Target-fit residual diagnostics (three fits per detector):

| Detector | Median residual RMS (native units) | Median reduced chi-square |
|---|---:|---:|
| D1 | 0.2406 | 8.36 |
| D2 | 0.2842 | 12.97 |
| D3 | 0.5496 | 17.02 |
| D4 | 0.0967 | 5.22 |
| D5 | 0.0863 | 1.67 |
| D6 | 0.0829 | 1.48 |

Reduced chi-square exceeded the diagnostic triage level of 5 for D1–D4. This is a meaningful review flag: inspect variance calibration, PSF mismatch, crowding and background before drawing calibration conclusions. The threshold is a triage trigger, not a predeclared science acceptance criterion. Target-fit residuals do not substitute for an isolated-star population analysis.

The catalogue comparison remains 13 effective-wavelength SED diagnostics with partial band coverage, not bandpass-integrated calibration. D1 has no overlap and only one D6 comparison is within the WISE W2 interval.

## Remaining independent sign-off

- **Independent scientific reviewer:** NOT PERFORMED. A qualified reviewer must inspect the raw FITS artifact, residuals, masks, variance convention, wavelength interpretation and catalogue assumptions, then sign a dated report.
- **Broader science matrix:** not complete. This campaign covers one target and DR1 only; more sky positions, isolated stars, blank-sky controls, crowded fields, quality-flag edge cases and additional release/product classes remain.
- **Photometry:** catalogue consistency diagnostic completed; bandpass-integrated calibration and a larger standard-star residual analysis remain.
- **PSF:** official calibration table identity verified; empirical stellar PSF residual distribution remains.

The overall automated campaign status is PASS_WITH_REVIEW_FLAGS for the scoped six-detector structural, ePSF-reference and minimum catalogue-diagnostic checks. The D1–D4 target-fit residual flags require scientific review. The scientific release status remains **NOT_PERFORMED / awaiting independent review** until the outstanding quantitative controls and reviewer sign-off are completed.
