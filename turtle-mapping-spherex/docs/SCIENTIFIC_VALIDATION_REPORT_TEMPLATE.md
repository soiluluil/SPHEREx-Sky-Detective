# SPHEREx scientific validation report template

> Status: TEMPLATE — no scientific validation result is implied by this document. Complete one report per frozen validation campaign and attach raw machine-readable evidence.

## 1. Campaign identity

| Field | Value |
|---|---|
| Campaign ID / version | [fill] |
| Status | NOT_STARTED / IN_PROGRESS / PASS / FAIL / BLOCKED |
| Application Git commit | [full SHA] |
| Container image digest (if used) | [digest] |
| Start / end UTC | [timestamps] |
| Operator | [name / role] |
| Independent scientific reviewer | [name / affiliation / role] |
| Target SPHEREx release(s) | [DR / QR release identifiers] |
| Instrument/archive documentation revision | [URLs, revision/date] |

## 2. Dataset provenance and coverage

Use one row per actual FITS product. Do not invent observation IDs or infer coverage from a sample count.

| Release | Detector | Product class | Observation / product ID | Official source URL | Retrieval UTC | Bytes | SHA-256 | License / redistribution note |
|---|---|---|---|---|---|---:|---|---|
| [release] | [D1–D6] | [product] | [ID] | [URL] | [UTC] | [n] | [hash] | [note] |

Coverage summary:

| Release | D1 | D2 | D3 | D4 | D5 | D6 | Product classes / gaps |
|---|---|---|---|---|---|---|---|
| [release] | NOT_STARTED | NOT_STARTED | NOT_STARTED | NOT_STARTED | NOT_STARTED | NOT_STARTED | [notes] |

## 3. Structural FITS validation

For each product, record FITS parser/library version, HDU names, dimensions, dtype, finite-pixel fraction, BUNIT, required extensions, and any warnings. Attach the output from `scripts/validate_science_matrix.py` and preserve the original file checksum.

| Product ID | FITS opens | HDU/shape | Units | FLAGS | VARIANCE | WCS-WAVE / wavelength metadata | Result |
|---|---|---|---|---|---|---|---|
| [ID] | [status] | [details] | [details] | [details] | [details] | [details] | [PASS/FAIL] |

Structural success does not establish calibration correctness.

## 4. Quantitative scientific checks

Predeclare the reference, method, units, uncertainty model, sample selection, and numerical tolerance before evaluating outcomes.

| Test | Reference / method | Metric and units | Predeclared tolerance | Measured result | Uncertainty | Status |
|---|---|---|---|---|---|---|
| WCS / astrometry | [reference catalogue / method] | [median, scatter, outliers; arcsec] | [documented threshold] | [result] | [uncertainty] | [state] |
| Wavelength mapping | [official release reference] | [coverage / residual] | [threshold] | [result] | [uncertainty] | [state] |
| FLAGS / DQ semantics | [official bit definitions] | [per-bit counts / mask test] | [criteria] | [result] | [n/a] | [state] |
| VARIANCE propagation | [reference calculation] | [relative residual / units] | [threshold] | [result] | [uncertainty] | [state] |
| Aperture photometry | [reference product / source] | [flux and residual; units] | [threshold] | [result] | [uncertainty] | [state] |
| PSF photometry / fidelity | [reference PSF / stars] | [FWHM, encircled energy, residual] | [threshold] | [result] | [uncertainty] | [state] |
| Empirical target-fit residuals | [per-product ePSF + planar-background fit] | [native-unit RMS, robust MAD, reduced chi-square] | [predeclared range] | [per-detector distribution] | [variance plane / uncertainty] | [state] |
| Off-source controls | [offset PSF fits, visually/catalogue-screened blank positions] | [control SNR distribution, >5σ false-positive candidates] | [predeclared threshold] | [result] | [uncertainty] | [state] |
| Image registration | [stable sources] | [residual distribution; arcsec/pixel] | [threshold] | [result] | [uncertainty] | [state] |
| Difference / stacking | [positive and negative controls] | [recovery, false positives, noise] | [threshold] | [result] | [uncertainty] | [state] |
| Source detection | [injected and blank controls] | [completeness / false-positive rate] | [threshold] | [result] | [uncertainty] | [state] |
| Tracklet controls | [synthetic and known-body controls] | [recovery / rejection metrics] | [threshold] | [result] | [uncertainty] | [state] |

## 5. Negative controls and exclusions

Record visually/catalogue-screened blank-sky controls, offset PSF controls (which may contain real neighbouring sources), masked-edge, malformed, incompatible-detector, missing-metadata and insufficient-epoch controls. List every excluded product with a reason. Do not silently discard failed or inconvenient cases.

## 6. Reproducibility

- Input FITS checksums and archive provenance: [artifact]
- Parameters/configuration: [artifact]
- Software, Python and dependency versions: [artifact]
- Application Git SHA and container digest: [artifact]
- Output checksums and evidence JSON: [artifact]
- Exact reproduction command: [command]
- Known limitations and deviations: [notes]

## 7. Results, failures and interpretation

Summarise pass/fail counts by release, detector and product class. Explain outliers, missing data, systematics and uncertainty. Separate display-stretch observations from quantitative scientific measurements. Candidate detections and tracklets must remain candidates unless independently confirmed.

## 8. Reviewer sign-off

| Role | Name | Date UTC | Decision | Comments / report link |
|---|---|---|---|---|
| Operator | [name] | [date] | [decision] | [link] |
| Independent scientific reviewer | [name] | [date] | [decision] | [link] |

Overall status must remain IN_PROGRESS until all claimed release/detector cells and required quantitative checks have been reviewed. A live FITS retrieval or structural validator pass alone cannot set the campaign to PASS.
