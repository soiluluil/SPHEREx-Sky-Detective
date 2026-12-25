# Scientific validation protocol

This protocol defines acceptance checks for the workbench against official SPHEREx products. A passing software test does not establish scientific correctness.

## Structural screening across detectors

Download representative official FITS products from each supported detector and intended release into a local directory, preserving archive provenance. Run:

```bash
cd turtle-mapping-spherex
python scripts/validate_science_matrix.py /path/to/official-products --require-detectors 6 --output artifacts/science-matrix.json
```

The matrix reports FITS checksum/size, HDUs, image dimensions and finite pixels, BUNIT convertibility, celestial WCS round-trip, FLAGS distribution without guessing bit meanings, variance sanity, wavelength extension presence, and detector counts inferred from headers. It fails if the requested detector coverage is not met. It does not fetch or invent observation IDs; the input directory must contain real products whose provenance is retained.

## Required representative product matrix

For every detector/release combination, record:
- Archive collection/release, observation/product ID, detector, source URL and retrieval UTC.
- FITS SHA-256, byte count, HDU names, dimensions, data types and units.
- WCS reference-star residuals and independent astrometric comparison.
- CWAVE/CBAND or WCS-WAVE units and wavelength coverage against official documentation.
- FLAGS/DQ bit meanings against the official release documentation.
- VARIANCE convention and propagation against reference examples.
- Aperture/PSF photometry against suitable reference measurements, with uncertainty and units.
- Image registration residual distributions, background behaviour, PSF matching and stack/difference controls.
- Input/output checksums, software commit, parameters and runtime versions.

## Bandpass-integrated photometry diagnostic

The repository includes `scripts/validate_bandpass_photometry.py`, which integrates a supplied high-resolution reference F_nu spectrum through an official IRSA SPHEREx fiducial transmission curve:

```bash
python scripts/validate_bandpass_photometry.py \
  --response-tar /path/to/SPHERExSpectralFiles_202607.tar \
  --spectrum-csv /path/to/reference_sed.csv \
  --band <detector-band> --subchannel <channel-index> --resolution 68 --response-kind Cent \
  --target-center-um <local-CWAVE-center>
```

The reference spectrum CSV must contain `wavelength_um,fnu_jy` samples and cover the entire non-zero response support. The tool refuses extrapolation and records checksums for both inputs. The official [IRSA spectral calibration delivery](https://irsa.ipac.caltech.edu/data/SPHEREx/docs/spherex_spectral_calibrations.html) provides normalized response curves at 17, 34, 51 and 68 sub-channels per detector. For an individual measurement, use the middle-pixel (`Cent`) curve and shift it to the local measured CWAVE center; use `Allpix` only when averaging measurements across channel positions. Select the detector band/sub-channel using the official channel map and record that mapping with the campaign.

This utility is a reproducible bandpass-weighted comparison building block, not a completed calibration result. The current 2MASS/AllWISE catalogue points are not high-resolution stellar spectra; they cannot be silently substituted for the required reference SED. Absolute calibration still requires appropriate reference-star spectra, the correct detector/pixel response and calibration model, uncertainty treatment, and independent review.

## Synthetic algorithm controls

The automated suite includes null-difference, injected-source recovery and known linear-tracklet controls, plus rejection tests for incompatible detectors, missing wavelength maps, repeated/single-band spectra and insufficient epochs. These establish deterministic behaviour on synthetic fixtures only.

## Live archive baseline

A live DR1 tutorial product was retrieved and rendered in workflow run [51752102249](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51752102249): detector D2, observation `2025W19_1B_0166_1`, FITS SHA-256 `c67bef722ca4761a3b32467605b564f514d31659c617f5c849420702e7e6c52c`, 4,000,320 bytes, seven HDUs, 59 × 59 image, WCS offset 1.864 arcsec from requested coordinate, and valid PNG preview.


## Live DR1 campaign evidence (2026-12-25)

A reproducible live campaign now retrieves three official DR1 cutouts per detector for 2MASS 21282814-0559310. The [campaign report](SCIENCE_CAMPAIGN_RESULTS_2026-12-25.md) and [raw FITS/report artifact](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51775481340/artifacts/17843379769) record the 18 products, FITS checks, source fits, catalogue comparisons, 72 off-source controls and per-detector fit residual metrics and official ePSF calibration comparisons.

Scoped automated results: six of six detectors passed FITS structural checks; 18 of 18 embedded ePSF tables matched their separately published official DR1 calibration zone exactly; 17 of 18 source fits produced positive flux/uncertainty (one D6 fit was flagged degenerate); 13 catalogue SED consistency comparisons were measured over D2–D5. D1 had no 2MASS/AllWISE wavelength overlap; one D6 point fell within W2 and two longer D6 points were not extrapolated.

This does not complete the full representative science matrix. The catalogue comparison is effective-wavelength log-log interpolation, not bandpass-integrated calibration; the WCS-WAVE path is documented as visualization accuracy; and empirical stellar PSF residual distributions, additional targets/fields, release-specific quality-mask review, variance propagation controls and independent reviewer approval remain outstanding. Overall scientific validation remains `IN_PROGRESS`; independent reviewer approval has NOT been performed.


For each positive or degenerate target fit, the campaign records native-unit residual RMS, robust residual MAD and (when a VARIANCE plane is present) reduced chi-square from the same local ePSF-plus-planar-background fit. It now also preserves radial residual profiles, quadrant residual medians, and a core-to-wing RMS ratio to help triage structured residuals on D1–D4. These are target-fit diagnostics only; they do not identify a unique cause or replace a distribution of residuals from isolated, non-variable standard stars across detector zones and field positions.

The live campaign script also performs four offset ePSF fits per science cutout (12 pixels west/east/north/south when within the safe image region). These are off-source control candidates for local background/false-positive diagnostics. They are not guaranteed blank sky: a high-SNR offset can contain a real neighbouring source, so the reviewer must inspect the FITS preview and cross-match the control positions before treating any as a null measurement. The machine-readable report records each control flux, uncertainty, SNR and local background.

## Scientific acceptance boundary

Structural screening, synthetic tests and one live D2 preview do not validate multi-detector instrument calibration, photometric accuracy, PSF fidelity, flag semantics or scientific discoveries. Those require a representative official product set, instrument documentation/reference products, quantitative acceptance thresholds, and independent review by a qualified scientific reviewer. Record that review separately; do not silently mark scientific validation complete.


## Validation execution plan and evidence controls

The single D2 live sample is a connectivity/structure baseline, not a representative science validation set. Before scientific release, create a versioned validation campaign with a named owner, reviewer, target release(s), detector coverage, and a frozen acceptance specification.

### Coverage matrix

Use one row for each intended release × detector × product class. Do not infer detector coverage from the number of files alone.

| Coverage dimension | Minimum recorded evidence | Acceptance rule |
|---|---|---|
| Release and detector | Official collection, release, detector ID, observation/product ID | Every supported detector and claimed release has at least one suitable real product |
| Product class | Product type, source URL, retrieval UTC, archive response | Product class is supported by the application and official archive documentation |
| Integrity and structure | SHA-256, bytes, HDUs, dimensions, dtype, BUNIT | FITS opens cleanly; required extensions and units are present and interpreted correctly |
| WCS / astrometry | Header, round-trip residuals, independent reference coordinates, residual distribution | Predeclared tolerance is met; report median, scatter and outliers, not only a single centre offset |
| Spectral metadata | Wavelength-map extension, units, coverage, official reference | Units and wavelength interpretation agree with release documentation |
| Quality flags | Official bit definitions, masks, per-bit counts | No bit meaning is guessed from observed values or extension names |
| Noise model | Variance convention, finite/positive-pixel statistics, propagation experiment | Propagation agrees with a documented reference calculation within predeclared tolerance |
| Photometry / PSF | Aperture and/or PSF flux, uncertainty, reference values, residuals | Quantitative comparison and uncertainty budget are recorded; visual similarity is insufficient |
| Image operations | Registration, background, stacking, subtraction and PSF-matching controls | Positive and negative controls pass; incompatible inputs are rejected explicitly |
| Reproducibility | Git SHA, software/dependency versions, parameters, input/output checksums | Another operator can reproduce the same run from recorded inputs and instructions |

### Required controls

- Include positive, blank-sky/negative, masked-edge and deliberately malformed/incompatible controls.
- Keep synthetic injected-source tests separate from measurements on official observations.
- Record failed products and exclusions with reasons; never silently drop inconvenient observations.
- Predeclare numerical tolerances using instrument/archive documentation or a qualified reviewer. Do not invent thresholds after seeing results.
- Preserve original FITS products unchanged; derive cutouts and analysis products as separate, checksummed outputs.
- Record uncertainty, selection effects, background treatment, masks and display stretch separately from quantitative measurements.
- A successful validator exit code is structural evidence only unless the report explicitly includes the independent quantitative comparisons above.

### Sign-off and status vocabulary

Use only these states: `NOT_STARTED`, `IN_PROGRESS`, `PASS`, `FAIL`, `BLOCKED`, and `NOT_APPLICABLE`. A detector/release cell is `PASS` only when its required evidence and reviewer sign-off are attached. Overall scientific validation remains `IN_PROGRESS` until every claimed coverage cell is reviewed. Use `NOT_PERFORMED` for calibration claims that have not been tested; do not convert missing evidence into a pass.

See [Scientific Validation Report Template](SCIENTIFIC_VALIDATION_REPORT_TEMPLATE.md) for a reusable campaign record.
