# Release readiness and validation record

## Scope

This document separates automated checks from scientific and operational evidence. A green CI run is not proof that an external NASA/IRSA product was retrieved successfully, that a scientific result is calibrated, or that a public deployment is secure.

## NASA SPHEREx DR1 tutorial sample

The workbench includes a fixed, allow-listed tutorial observation shortcut:

- Shortcut: `/?sample=spherex-dr1-d2`
- Observation ID: `2025W19_1B_0166_1`
- Detector: `D2`
- Release: `DR1`
- Archive source: IRSA SPHEREx DR1 IBE (see [NASA_SPHEREX_SAMPLE.md](NASA_SPHEREX_SAMPLE.md))

### Automated coverage

- The sample search path is covered by the browser workbench flow.
- The sample loader now reports a success notice only when the cutout request returns a usable frame without retrieval failures.
- Empty and partial FITS retrievals retain explicit error notices.
- The IRSA cutout URL unit test asserts the plain-response `gzip=false` parameter.

### Live validation status

**Latest status update (2026-12-25):** main-branch run [#51765895772](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51765895772) failed because the IRSA IBE FITS connection timed out (502). The first retry adjustment still allowed an individual upstream request to wait longer than the validator's total request budget. The follow-up fix bounds each upstream attempt to 90 seconds (20-second connect timeout), with four attempts and exponential backoff. Pull-request run [#51767492541](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51767492541) then passed end-to-end: the official DR1 D2 sample was retrieved, inspected and rendered. Earlier detailed FITS evidence is recorded in passing run [#51766549804](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51766549804): 4,000,320 bytes, SHA-256 `c67bef722ca4761a3b32467605b564f514d31659c617f5c849420702e7e6c52c`, seven HDUs, 59 × 59 image, WCS offset 1.864 arcsec and PNG preview PASS. These are PR-branch results; the default-branch badge will reflect the new state only after merge and a successful main-branch run.

**Live retrieval, FITS inspection, WCS center alignment, and preview verified for one official DR1 tutorial product.**

- Workflow run: [#51752102249 — Live SPHEREx sample and WCS validation](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51752102249)
- Evidence artifact: [JSON report and API log](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51752102249/artifacts/17834099827)
- WCS center: RA 304.6933401°, Dec +42.4441898°; separation from requested sky position: 1.864 arcsec (PASS; maximum 30 arcsec).
- Tested commit: `d787b42d6e8227361c87b84608c67d15bec6912b`
- Retrieval UTC: `2026-12-25T07:50:03Z`
- Observation: `2025W19_1B_0166_1`, detector `D2`, collection `spherex_dr1`
- Search and FITS retrieval: HTTP 200; FITS SHA-256: `c67bef722ca4761a3b32467605b564f514d31659c617f5c849420702e7e6c52c`; bytes: `4,000,320`
- HDUs: PRIMARY, IMAGE, FLAGS, VARIANCE, ZODI, EPSF, WCS-WAVE
- Science image: `59 × 59`, BUNIT `MJy / sr`, celestial WCS present; FLAGS, VARIANCE, and WCS-WAVE present
- Preview: HTTP 200, PNG, `59 × 59`, 6,783 bytes
- Overall live retrieval/preview result: **PASS**

This evidence is from a GitHub-hosted runner, not the user's public deployment. It validates only this one retrieval and preview path; `scientific_validation` remains `NOT_PERFORMED`. The representative product matrix, calibration/photometry/PSF checks, and independent scientific review remain required.

## Scientific validation report

No calibrated scientific validation claim is made by this repository document. Before publishing scientific results, complete a report for representative official SPHEREx FITS products covering each detector and intended release.

For each test product, record:

| Field | Required evidence |
|---|---|
| Provenance | Archive collection/release, observation ID, detector, source URL, retrieval UTC |
| Integrity | FITS byte count and SHA-256 |
| FITS structure | HDU names, dimensions, data types, units |
| WCS | Header summary, celestial transform success, reference-star residuals |
| Spectral metadata | CWAVE/CBAND or WCS-WAVE units and coverage |
| Quality | FLAGS/DQ bit interpretation verified against official documentation |
| Noise | VARIANCE convention and propagation check |
| Photometry | Aperture/PSF flux comparison against a suitable reference |
| Image operations | Registration residuals, background behaviour, PSF matching and stack/difference controls |
| Reproducibility | App version/commit, parameters, environment and output checksums |

Use official calibration and instrument documentation to define acceptance tolerances. Do not infer flag meanings or calibration correctness from extension names alone. Keep display-stretch checks separate from quantitative photometric validation.

## Public demo and monitoring

The repository can be prepared for deployment, but this document does not claim that a public demo has been provisioned. A public release requires an operator-controlled host, DNS, TLS, secrets, database/storage, and an explicit deployment approval.

Minimum operational gates:

- Deploy the production Compose overlay behind TLS; do not expose the development API port.
- Configure a strong session signing key, admin MFA/SSO, Redis authentication, storage credentials, SMTP (if invitations are enabled), and backup encryption keys using the host's secret manager.
- Enable external uptime checks for the public health endpoint and synthetic search/cutout checks.
- Collect structured application, worker, reverse-proxy and database logs without secrets or sensitive user uploads.
- Alert on API/worker unavailability, repeated archive failures, queue backlog, storage capacity, database capacity and certificate expiry.
- Configure encrypted off-host backups and perform a documented restore drill.
- Publish an incident contact and maintenance/status page before inviting public users.

## Independent security review

The repository's CI security scans are useful automated checks, not an independent security assessment. Before public launch, commission a reviewer who is not the author or deployment operator to assess:

- Authentication, MFA enrolment/recovery and session lifecycle.
- Authorization boundaries and admin role escalation.
- CSRF, XSS, injection, SSRF and outbound archive URL validation.
- FITS and archive upload parsing, resource exhaustion and decompression limits.
- Rate limiting, queue abuse, Redis and storage exposure.
- Secrets, TLS, container hardening, backup confidentiality and restore integrity.
- Audit-log integrity, privacy and data-retention behaviour.

Record the reviewer, scope, tested commit/deployment, dates, findings, severity, remediation commit and retest evidence. Do not label the project independently audited until this work has actually been completed.

## Current release statement

Automated repository checks can establish that code and mocked workflows pass. They do not establish live IRSA availability, scientific calibration, public-service uptime or independent security assurance. Keep these statuses separate in the README, portfolio and demonstrations.
