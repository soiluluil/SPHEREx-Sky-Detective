# Changelog


## [Unreleased]

### Added
- Documented SPHEREx Level-2 FLAGS bit assignments and per-bit/unknown-bit reporting.
- Added response-weighted bandpass photometry diagnostics using official IRSA fiducial response curves and high-resolution reference spectra.
- Added spatial ePSF residual diagnostics for target-fit triage.

### Changed
- Bound FITS upload HDU count, declared image dimensions, pixel counts and estimated expanded data size before image-array decoding; also bound raster image dimensions/pixel counts before verification.
- Publish semantic-version GHCR image tags from validated `vMAJOR.MINOR.PATCH` tags.

### Validation limitations
- The new bandpass utility is diagnostic-only until run with vetted reference-star spectra and verified detector/sub-channel mapping.
- D1–D4 residual root causes, empirical isolated-star PSF validation, independent scientific approval, external penetration testing and production-environment evidence remain outstanding.
- No production deployment, public demo deployment or release tag is created by these changes.

All notable project releases are recorded here. Entries describe published project-level changes; individual fixes and workflow runs remain traceable through Git history and GitHub Actions.

## [1.0.0] — 2026-12-19

Initial public versioned release of SPHEREx Sky Detective (project name: Turtle Mapping).

- Published the browser-based astronomy investigation workbench and its Python API.
- Included SPHEREx archive discovery and FITS inspection workflows.
- Included catalogue context integrations and exploratory image/source-analysis capabilities.
- Published the initial application documentation, Apache-2.0 licence and third-party/data-source notices.

This release is a software milestone, not a claim of complete scientific validation, independent security certification or production deployment. See the [Scientific Validation Protocol](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_PROTOCOL.md), [Campaign Results](turtle-mapping-spherex/docs/SCIENCE_CAMPAIGN_RESULTS_2026-12-25.md) and [Security Architecture](turtle-mapping-spherex/docs/SECURITY_ARCHITECTURE.md) for current evidence and limitations.
