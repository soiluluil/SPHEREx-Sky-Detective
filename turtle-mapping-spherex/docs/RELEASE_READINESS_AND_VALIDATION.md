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

**Not yet verified against the live IRSA service in this repository's release evidence.** The following evidence is still required before describing the sample as successfully rendered:

1. Run `/?sample=spherex-dr1-d2` against a deployed or locally running API with outbound HTTPS access to IRSA.
2. Record the UTC test time, HTTP response status, content type, downloaded byte count, and SHA-256 checksum of the FITS response. Do not publish credentials or private request headers.
3. Confirm the response is a valid FITS file and record HDU names, image dimensions, WCS availability, BUNIT, wavelength-map/extension availability, FLAGS and VARIANCE availability.
4. Confirm the generated PNG preview is produced from those downloaded FITS bytes and can be opened in the browser.
5. Save a genuine screenshot of the rendered frame and retain the observation ID and archive attribution alongside it.

A successful search response alone does not satisfy this validation. A mocked Playwright response does not satisfy it either.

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
