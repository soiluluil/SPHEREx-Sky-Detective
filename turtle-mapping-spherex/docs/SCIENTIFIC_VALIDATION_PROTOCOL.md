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

## Synthetic algorithm controls

The automated suite includes null-difference, injected-source recovery and known linear-tracklet controls, plus rejection tests for incompatible detectors, missing wavelength maps, repeated/single-band spectra and insufficient epochs. These establish deterministic behaviour on synthetic fixtures only.

## Live archive baseline

A live DR1 tutorial product was retrieved and rendered in workflow run [51752102249](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51752102249): detector D2, observation `2025W19_1B_0166_1`, FITS SHA-256 `c67bef722ca4761a3b32467605b564f514d31659c617f5c849420702e7e6c52c`, 4,000,320 bytes, seven HDUs, 59 × 59 image, WCS offset 1.864 arcsec from requested coordinate, and valid PNG preview.

## Scientific acceptance boundary

Structural screening, synthetic tests and one live D2 preview do not validate multi-detector instrument calibration, photometric accuracy, PSF fidelity, flag semantics or scientific discoveries. Those require a representative official product set, instrument documentation/reference products, quantitative acceptance thresholds, and independent review by a qualified scientific reviewer. Record that review separately; do not silently mark scientific validation complete.
