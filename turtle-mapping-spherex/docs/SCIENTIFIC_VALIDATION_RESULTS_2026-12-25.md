# CALSPEC primary-standard campaign results — 2026-12-25

## Evidence and scope

This note records an offline re-analysis of the retained GitHub Actions artifacts for the SPHEREx DR1 campaigns on the three primary HST/CALSPEC white-dwarf standards. It is a diagnostic record, not a scientific certification or independent astronomy sign-off.

The source campaign artifacts contain the downloaded DR1 FITS products, the official CALSPEC `*_mod_012.fits` model and converted high-resolution F-nu CSV, the official IRSA fiducial response delivery, and the original campaign JSON. The bandpass values below were recalculated from those retained inputs using the same method implemented in `scripts/validate_reference_star_bandpass_campaign.py`: nearest 68-subchannel middle-pixel (Cent) response by weighted center, wavelength-axis shift to the measured CWAVE center, trapezoidal response-weighted F-nu integration, and no SED extrapolation.

The published IRSA response curves contain small negative interpolation/ringing samples. The loader now clips only negative samples within 2% of the positive peak; curves with larger negative excursions are rejected. The response curves are physical throughput functions and cannot be negative. This bounded treatment is unit-tested.

## Campaign coverage and empirical ePSF fit diagnostics

All three archived campaigns structurally validated all six detectors and had at least two measured source fits per detector.

| Standard | Measured FITS | Fits D1 / D2 / D3 / D4 / D5 / D6 | Median reduced chi-square D1 / D2 / D3 / D4 / D5 / D6 |
|---|---:|---|---|
| GD153 | 17 | 3 / 2 / 3 / 3 / 3 / 3 | 1.24 / 1.10 / 0.82 / 1.18 / 0.90 / 1.06 |
| GD71 | 14 | 3 / 2 / 2 / 3 / 2 / 2 | 16.15 / 28.30 / 25.58 / 11.75 / 1.86 / 1.80 |
| G191B2B | 16 | 3 / 3 / 2 / 3 / 3 / 2 | 18.81 / 27.67 / 25.76 / 8.90 / 1.60 / 1.06 |

The GD71 and G191B2B fits show strong D1–D4 residual/variance mismatch flags. These require investigation of variance calibration, PSF mismatch, crowding, background and source selection. GD153's reduced chi-square values are close to unity, but this small sample does not establish population-level calibration performance.

## Bandpass-integrated flux residuals

Residual is defined as measured SPHEREx fitted flux divided by the CALSPEC bandpass-integrated model flux, minus one. Values are detector-wise medians across the available fitted observations; only 2–3 measurements contribute per detector.

| Standard | D1 | D2 | D3 | D4 | D5 | D6 | Comparisons |
|---|---:|---:|---:|---:|---:|---:|---:|
| GD153 | +4.27% | +1.22% | +5.54% | +2.93% | +38.56% | +7.01% | 17 |
| GD71 | −3.15% | −2.88% | −10.68% | −9.21% | +5.00% | −0.57% | 14 |
| G191B2B | +1.41% | +1.88% | +8.71% | +7.37% | +15.81% | +12.71% | 16 |

These residuals are not acceptance scores. They indicate non-negligible detector-dependent offsets and outliers (notably GD153 D5 and G191B2B D5). Measurement uncertainties shown in the machine-readable report do not include the full CALSPEC model, response-curve, correlated-noise, crowding, background or selection uncertainties. The sample sizes are deliberately small and cannot support a robust calibration correction.

## Workflow-gate correction

The live campaign's `INCOMPLETE` status previously depended on having at least four 2MASS/AllWISE catalogue interpolation points. That condition was unrelated to the required core checks and incorrectly rejected campaigns that had:
- structurally valid data in all six detectors;
- at least one measured source fit in every detector; and
- successful embedded-vs-official DR1 ePSF reference comparisons.

The core campaign gate now uses those three criteria. Catalogue SED comparison remains explicitly partial/diagnostic and no longer blocks a valid six-detector campaign solely because a catalogue band does not cover a detector wavelength. Residual triage flags remain visible as `PASS_WITH_REVIEW_FLAGS`, not silently converted to a scientific pass.

## Required independent review

A qualified astronomy reviewer must still:
1. inspect the actual FITS cutouts and residual maps, especially GD71/G191B2B D1–D4 and the GD153/G191B2B D5 flux offsets;
2. verify source isolation, background treatment, variance model, wavelength/channel mapping, and the CALSPEC/IRSA model pedigree;
3. evaluate larger samples across observations, epochs, detector locations and brightness levels;
4. assess systematic and correlated uncertainties before proposing any correction; and
5. record a named, dated independent sign-off with methods, exclusions and limitations.

Until that review is completed, the repository status remains diagnostic-only. No scientific acceptance threshold or detector correction is inferred from these limited campaigns.
