# Scientific validation protocol

This protocol is the acceptance framework for validating the workbench against official SPHEREx products. A passing software test does not establish scientific correctness.

## 1. Live retrieval and rendering

Start the API with outbound HTTPS access to IRSA, then run:

```bash
cd turtle-mapping-spherex
python scripts/validate_live_sample.py --base-url http://127.0.0.1:8000
```

For a deployed environment, use its HTTPS base URL. The script saves a timestamped JSON report under `artifacts/`. Retain the report with the application commit and UTC execution time.

The automated live check records:
- The fixed tutorial observation and detector returned by the API.
- HTTP status and request identifier.
- FITS SHA-256, byte count, HDU names, image dimensions, BUNIT, WCS availability, and recognized FLAGS/VARIANCE extensions.
- Whether recognized wavelength-map extension names are present.
- PNG response status, content type, dimensions, and byte count.

A successful run verifies retrieval and preview generation only. It is not a calibration or scientific validation result.

## 2A. Local FITS structural batch screening

For a set of locally downloaded official FITS products, run:

```bash
cd turtle-mapping-spherex
python scripts/validate_science_products.py path/to/product-1.fits path/to/product-2.fits --output artifacts/science-product-validation.json
```

The batch report records each input SHA-256 and byte count, HDU names, image shape/dtype, finite-pixel fraction, BUNIT convertibility to MJy/sr, celestial WCS center and pixel round-trip error, FLAGS value frequencies (without guessing bit meanings), variance positivity statistics, and wavelength-extension presence. It is a structural screening tool only. A PASS does not certify absolute astrometry, instrument calibration, flag semantics, PSF fidelity, photometry, or scientific conclusions. Keep source URLs, archive release, detector, observation IDs, and retrieval time with each input.

## 2. Representative product matrix

Validate multiple official products across each supported detector and intended archive release. For each product record:

| Area | Required evidence |
|---|---|
| Provenance | Archive collection/release, observation/product ID, detector, source URL, retrieval UTC |
| Integrity | FITS byte count and SHA-256 |
| FITS structure | HDU names, dimensions, data types, units |
| WCS | Header summary, celestial transform success, reference-star residuals |
| Spectral metadata | CWAVE/CBAND or WCS-WAVE units and wavelength coverage |
| Quality | FLAGS/DQ bit interpretation checked against official instrument documentation |
| Noise | VARIANCE convention and propagation check |
| Photometry | Aperture/PSF flux comparison against suitable reference products |
| Image operations | Registration residuals, background behaviour, PSF matching, stack/difference controls |
| Reproducibility | App commit, parameters, environment, input/output checksums |

Do not infer calibration, flag meanings, or variance semantics from extension names alone. Use the official instrument and archive documentation for acceptance tolerances.

## 3. Analysis validation

- Compare cutout sky coordinates and WCS transforms with independently computed reference coordinates.
- Test registration using stable sources and report residual distributions.
- Test difference/stack operations with compatible inputs and deliberately incompatible controls.
- Compare measured fluxes with suitable reference products or independently computed measurements; state units and uncertainty assumptions.
- Test detection with injected positive sources, blank/negative controls, and masked/edge regions.
- Test tracklet generation with synthetic moving-source injections and known-body controls.
- Record false positives, missed detections, parameters, and limitations.

## 3A. Automated synthetic ground-truth controls

The backend suite now includes deterministic synthetic controls in test_advanced_science.py:

- Null difference: identical synthetic inputs must produce a residual image whose maximum absolute finite value is below 1e-5.
- Injected point source: source detection must recover the known WCS sky position within 1 arcsec and meet the configured SNR threshold.
- Linear tracklet: a three-epoch injected source must recover the expected tangent-plane motion rate to 0.001 arcsec/day precision and have a negligible linear-fit residual.
- Existing controls also reject incompatible detectors, missing wavelength maps, repeated/single-band spectra, and insufficient tracklet epochs.

These tests verify algorithm behaviour against controlled synthetic fixtures. They do not replace tests against official SPHEREx products, calibration standards, real PSF/flag conventions, or independent scientific review.

## 4. Release evidence

Publish a validation report with datasets, provenance, checksums, methods, parameters, environment, results, acceptance thresholds, and limitations. Keep candidate language: detections, associations, and tracklets remain candidates unless independently confirmed.

## Current status

The automated live-validation workflow successfully retrieved and rendered one official DR1 tutorial product on 2026-12-25 (workflow run [51752102249](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51752102249)). The evidence records the FITS checksum, 4,000,320-byte payload, seven HDUs, 59 × 59 IMAGE plane, celestial WCS, FLAGS, VARIANCE, WCS-WAVE, and a valid PNG preview. The WCS center was 1.864 arcsec from the requested sky position, passing the 30-arcsec threshold. This is one live retrieval/preview baseline only. No calibrated scientific validation claim is made until the representative product matrix and analysis checks above are completed by a qualified reviewer.
