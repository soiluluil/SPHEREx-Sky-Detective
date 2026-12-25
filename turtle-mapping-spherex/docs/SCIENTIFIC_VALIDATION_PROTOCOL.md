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

## CALSPEC reference-star SED preparation

The SPHEREx Explanatory Supplement states that primary spectral calibrators are standards drawn from the HST/CALSPEC database. STScI publishes the CALSPEC observational spectra as FITS binary tables. Use the actual standard star and spectrum version identified for the SPHEREx observation/campaign; do not substitute an arbitrary CALSPEC star merely because it is available.

References:
- [STScI CALSPEC database and spectrum pedigree guidance](https://www.stsci.edu/hst/instrumentation/reference-data-for-calibration-and-tools/astronomical-catalogs/calspec)
- [SPHEREx Explanatory Supplement, SSDC-DP-017 v2.1](https://irsa.ipac.caltech.edu/data/SPHEREx/docs/SPHEREx_Expsupp.pdf)
- [IRSA spectral calibration delivery](https://irsa.ipac.caltech.edu/data/SPHEREx/docs/spherex_spectral_calibrations.html)

Convert the selected CALSPEC FITS table into the required F_nu CSV without changing the source FITS:

```bash
python scripts/convert_calspec_to_fnu.py \
  --input-fits /path/to/selected_calspec_standard.fits \
  --output-csv artifacts/reference-star-fnu.csv \
  --min-um 0.75 --max-um 5.0
```

The converter reads the FITS table's declared units, converts F_lambda to Jy with Astropy's spectral-density equivalency, records source/output SHA-256 and header provenance, and refuses to extrapolate when the spectrum does not cover the requested interval. A successful conversion only prepares an SED; it does not prove the chosen standard matches the SPHEREx observation, is non-variable for the epoch, or has adequate quality across every channel. Inspect the CALSPEC FITS header/pedigree and the official SPHEREx calibrator mapping first. Do not splice observed and model segments without documenting their boundary and provenance.

## Primary reference-star campaign: GD153

The current SPHEREx Explanatory Supplement (SSDC-DP-017 v2.1, Table 26) identifies GD153 as one of the three primary HST calibrators. STScI lists the current CALSPEC model file as `gd153_mod_012.fits`; its model SED is distinct from the observed `gd153_stiswfcnic_004.fits` spectrum. The model is the starting point for the SPHEREx 0.75–5.0 μm comparison, subject to checking the FITS header pedigree and coverage.

- STScI gives the GD153 reference position at epoch J2000 as RA 194.259675°, Dec +22.031286°. Its listed proper motion is approximately μᵅcosδ = −38.410 mas/yr and μδ = −202.953 mas/yr. The live campaign propagates this position to epoch 2026.0 (RA 194.2593757424°, Dec +22.0298202283°) before querying the archive and fitting the source; do not use the unpropagated J2000 coordinates for a current-epoch fit.
- CALSPEC file: [gd153_mod_012.fits in the current STScI CALSPEC directory](https://archive.stsci.edu/hlsps/reference-atlases/cdbs/current_calspec/gd153_mod_012.fits).
- The live campaign workflow [GD153 CALSPEC reference-star validation](../../.github/workflows/science-reference-star-validation.yml) downloads the official model and IRSA spectral-response tar, queries real DR1 observations at the GD153 coordinates, and records per-detector fit residuals and bandpass-integrated comparisons.
- The workflow verifies the campaign target name and coordinates before accepting the reference SED. A failed/no-data campaign remains failed/incomplete; it must not silently fall back to the earlier 2MASS target.

Run the conversion locally after downloading the official model:

```bash
curl -fL https://archive.stsci.edu/hlsps/reference-atlases/cdbs/current_calspec/gd153_mod_012.fits \
  -o artifacts/gd153_mod_012.fits
python scripts/convert_calspec_to_fnu.py \
  --input-fits artifacts/gd153_mod_012.fits \
  --output-csv artifacts/gd153-reference-fnu.csv \
  --min-um 0.75 --max-um 5.0
```

This selects a real SPHEREx primary calibrator and prepares the reference SED; it does not itself prove that DR1 observations are available in all detectors or that the measured fluxes pass calibration acceptance. The model's pedigree, spectral coverage and applicable channel mapping must be retained with the campaign artifact.

## Bandpass-integrated photometry diagnostic

The repository includes `scripts/validate_bandpass_photometry.py`, which integrates a supplied high-resolution reference F_nu spectrum through an official IRSA SPHEREx fiducial transmission curve:

```bash
python scripts/validate_bandpass_photometry.py \
  --response-tar /path/to/SPHERExSpectralFiles_202607.tar \
  --spectrum-csv artifacts/reference-star-fnu.csv \
  --band <detector-band> --subchannel <channel-index> --resolution 68 --response-kind Cent \
  --target-center-um <local-CWAVE-center>
```

The reference spectrum CSV must contain `wavelength_um,fnu_jy` samples and cover the entire non-zero response support. The tool refuses extrapolation and records checksums for both inputs. IRSA provides normalized response curves at 17, 34, 51 and 68 sub-channels per detector. For an individual measurement, use the middle-pixel (`Cent`) curve and shift it to the local measured CWAVE center; use `Allpix` only when averaging measurements across channel positions. Select the detector band/sub-channel using the official channel map and record that mapping with the campaign.

This is a reproducible bandpass-weighted comparison building block, not a completed calibration result. Absolute calibration still requires the official pipeline calibration reference, vetted standard-star identity and epoch, detector/pixel response mapping, uncertainty/covariance treatment, comparison across the representative channel set, and independent review.

## Synthetic algorithm controls

The automated suite includes null-difference, injected-source recovery and known linear-tracklet controls, plus rejection tests for incompatible detectors, missing wavelength maps, repeated/single-band spectra and insufficient epochs. These establish deterministic behaviour on synthetic fixtures only.

## Live archive baseline

A live DR1 tutorial product was retrieved and rendered in workflow run [51752102249](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51752102249): detector D2, observation `2025W19_1B_0166_1`, FITS SHA-256 `c67bef722ca4761a3b32467605b564f514d31659c617f5c849420702e7e6c52c`, 4,000,320 bytes, seven HDUs, 59 × 59 image, WCS offset 1.864 arcsec from requested coordinate, and valid PNG preview.

## Live DR1 campaign evidence (2026-12-25)

A reproducible live campaign retrieves three official DR1 cutouts per detector for 2MASS 21282814-0559310. The [campaign report](SCIENCE_CAMPAIGN_RESULTS_2026-12-25.md) and [raw FITS/report artifact](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51775481340/artifacts/17843379769) record the 18 products, FITS checks, source fits, catalogue comparisons, 72 off-source controls and per-detector fit residual metrics and official ePSF calibration comparisons.

Scoped automated results: six of six detectors passed FITS structural checks; 18 of 18 embedded ePSF tables matched their separately published official DR1 calibration zone exactly; 17 of 18 source fits produced positive flux/uncertainty (one D6 fit was flagged degenerate); 13 catalogue SED consistency comparisons were measured over D2–D5. D1 had no 2MASS/AllWISE wavelength overlap; one D6 point fell within W2 and two longer D6 points were not extrapolated.

This does not complete the full representative science matrix. The catalogue comparison is effective-wavelength log-log interpolation, not bandpass-integrated calibration; the WCS-WAVE path is documented as visualization accuracy; and empirical stellar PSF residual distributions, additional targets/fields, release-specific quality-mask review, variance propagation controls and independent reviewer approval remain outstanding. Overall scientific validation remains `IN_PROGRESS`; independent reviewer approval has NOT been performed.

For each positive or degenerate target fit, the campaign records native-unit residual RMS, robust residual MAD and (when a VARIANCE plane is present) reduced chi-square from the same local ePSF-plus-planar-background fit. It also preserves radial residual profiles, quadrant residual medians, and a core-to-wing RMS ratio to triage structured residuals on D1–D4. These metrics do not identify a unique cause or replace a distribution of residuals from isolated, non-variable standard stars across detector zones and field positions.

The live campaign script performs four offset ePSF fits per science cutout (12 pixels west/east/north/south when within the safe image region). These are off-source control candidates, not guaranteed blank sky; inspect FITS previews and cross-match control positions before treating them as null measurements.

## Scientific acceptance boundary

Structural screening, synthetic tests and a live D2 preview do not validate multi-detector instrument calibration, photometric accuracy, PSF fidelity, flag semantics or scientific discoveries. Those require a representative official product set, instrument documentation/reference products, predeclared quantitative acceptance thresholds, and independent review by a qualified scientific reviewer. Record that review separately; do not silently mark scientific validation complete.

## Sign-off and status vocabulary

Use only these states: `NOT_STARTED`, `IN_PROGRESS`, `PASS`, `FAIL`, `BLOCKED`, and `NOT_APPLICABLE`. A detector/release cell is `PASS` only when its required evidence and reviewer sign-off are attached. Overall scientific validation remains `IN_PROGRESS` until every claimed coverage cell is reviewed. Use `NOT_PERFORMED` for calibration claims that have not been tested; do not convert missing evidence into a pass.

See [Scientific Validation Report Template](SCIENTIFIC_VALIDATION_REPORT_TEMPLATE.md) for a reusable campaign record.
