# Validation, showcase, and public-release plan

This plan tracks the work needed to present SPHEREx Sky Detective as (1) a professional portfolio project, (2) a reproducible research workbench, and (3) a dependable public-facing application.

The current application is an independent research and exploration tool. Candidate detections, catalogue associations, tracklets, and known-body comparisons are not confirmed discoveries. The project is not endorsed by NASA or its data providers.

## 1. Portfolio and project showcase

### Required evidence
- [ ] Capture current application screenshots at desktop and mobile widths.
- [ ] Add a short screen-recorded walkthrough showing a real search, an observation cutout, and one analysis workflow.
- [x] Link the existing architecture diagram; refresh its accuracy when application architecture changes.
- [ ] Capture a current data-flow visual from the running application and verify it against code.
- [ ] Add a demo URL only after a public deployment has been tested.
- [ ] Keep screenshots and demo data free of credentials, private uploads, and personal information.

### README acceptance criteria
- [x] Explain the project purpose, quick start, main features, architecture, scientific limits, data sources, tests, and license.
- [ ] Add a visual overview using genuine screenshots from the running application.
- [x] Link to the scientific validation protocol and report template.
- [ ] Link a public demo only after deployment gates pass.
- [ ] State which external services require network access.

See [Scientific Validation Report Template](SCIENTIFIC_VALIDATION_REPORT_TEMPLATE.md) for the product-by-product evidence record and sign-off fields.

## 2. Scientific validation

### Representative data matrix
- [ ] Select representative official SPHEREx FITS products across the supported releases and detectors.
- [ ] Record archive collection, observation/product ID, retrieval timestamp, source URL, checksum, and FITS metadata.
- [ ] Confirm extension names, WCS validity, wavelength-map names/units, variance conventions, PSF metadata, and flag semantics.
- [ ] Preserve small, redistributable test fixtures only where upstream terms permit; otherwise document reproducible retrieval instructions.

### Analysis checks
- [ ] Compare cutout coordinates and WCS transformations against independently computed reference coordinates.
- [ ] Check image registration using stable sources and record residual distributions.
- [ ] Test difference/stack behavior on compatible and deliberately incompatible inputs.
- [ ] Compare measured fluxes with suitable reference products or independently computed aperture measurements; record units and uncertainty assumptions.
- [ ] Test source detection on positive controls, blank/negative controls, and edge/masked regions.
- [ ] Test tracklet generation with synthetic injected moving sources and known-body controls.
- [ ] Record false positives, missed detections, parameter settings, and known limitations.

### Research reporting
- [ ] Publish a reproducible validation report with methods, datasets, versions, parameters, results, and limitations.
- [ ] Keep candidate language throughout; do not call a candidate a discovery or claim orbit determination.
- [ ] Link the report and any permitted fixtures from the README.

See [Independent Security Review Package](INDEPENDENT_SECURITY_REVIEW_PACKAGE.md) for the third-party assessment scope, staging safeguards, report requirements and finding lifecycle.

## 3. Public product readiness

### Deployment and operations
- [ ] Deploy to a test environment before public exposure.
- [ ] Configure HTTPS, DNS, secrets, OIDC provider, SMTP (if used), and least-privilege service credentials.
- [ ] Verify PostgreSQL migrations, persistent storage, Redis/RQ behavior, and worker recovery.
- [ ] Test encrypted off-host backups and a documented restore drill.
- [ ] Add uptime/error monitoring, log retention, alerting, and an incident contact/process.
- [ ] Verify upload limits, malware scanning, quarantine/review flow, rate limits, and admin permissions in the deployed environment.
- [ ] Run an independent security review/penetration test before describing the service as production-ready.

### Public beta acceptance criteria
- [ ] Public demo uses only approved public datasets and clearly explains external-service dependencies.
- [ ] No secrets, private FITS uploads, admin details, or internal endpoints are exposed.
- [ ] Tested restore procedure and operator runbook exist.
- [ ] Accessibility, responsive layout, and major user journeys are checked on desktop and mobile.
- [ ] A feedback/issue reporting path is visible.

See [Public Showcase Guide](PUBLIC_SHOWCASE_GUIDE.md) for the recording outline, screenshot checklist and publication requirements.

## 4. Release and maintenance

- [ ] Keep CI green for backend tests, Bandit, and browser end-to-end tests.
- [ ] Review dependency updates and transitive licenses; pin a reproducible environment/lockfile.
- [ ] Verify container tags and image provenance for each release.
- [ ] Maintain release notes with changes, known issues, data/API compatibility, and migration notes.
- [ ] Re-check IRSA collection names and data-product conventions against the current official archive guide before each scientific release.

## Current verified baseline (2026-12-25)

- Latest reviewed main commit: `7ad326a86c1a524a674279ce5c44beed87d430ae`.
- Main-branch CI [51769193039](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193039), live SPHEREx retrieval/preview [51769193021](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193021), backup/restore [51769193009](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193009), CodeQL [51769193020](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193020), secret scan [51769193088](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193088), upstream smoke [51769193041](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193041), and container publishing [51769193026](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193026) completed successfully.
- Live SPHEREx evidence is one official DR1 D2 tutorial product retrieved through the AWS mirror and rendered as a 59 × 59 preview. It does not constitute calibration validation or six-detector coverage.
- Independent penetration testing, full staging integration tests, current desktop/mobile capture, walkthrough recording, and public deployment remain pending.

## Official SPHEREx data references

- [IRSA SPHEREx Archive User Guide — Data Access](https://irsa.ipac.caltech.edu/spherex-archive-documentation/spherex-data-access/)
- [IRSA SPHEREx Archive User Guide](https://irsa.ipac.caltech.edu/spherex-archive-documentation/)
- [IRSA SPHEREx Data Explorer](https://irsa.ipac.caltech.edu/onlinehelp/spherex/spherex/overview.html)

Consult the current archive guide for supported SIA2 collections, data products, access URLs, and release-specific conventions. Do not assume that every release or product is searchable through the same collection.


## Main-branch status refresh — 2026-12-26

The current `main` head is `985b892b35e01b67a07567a57f67fb55011e982a` after PR #49 merged. Eight push-triggered workflows on this commit completed successfully: CI, CodeQL, secret scan, backup/restore, live SPHEREx validation, live upstream smoke checks, supply-chain inventory/container scan, and OWASP ZAP passive baseline.

This updates the older 2026-12-25 commit and workflow baseline above. The current automated status does not close the independent scientific review, external penetration test, human accessibility assessment, production deployment, public demo or operator-owned backup/restore gates. The v1.1.0 release must be recorded here only after its tag and GitHub Release are published and verified.
