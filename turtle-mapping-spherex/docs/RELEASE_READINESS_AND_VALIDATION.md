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

**Latest status update (2026-12-25):** the official AWS S3 mirror fallback is now merged into `main`. The authoritative post-merge [main-branch run #51769193021](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193021) passed on commit `7ad326a86c1a524a674279ce5c44beed87d430ae`, with `retrieval_source=aws_s3_mirror`; FITS size 3,991,680 bytes; SHA-256 `5b5a57341ad7260fd0d16ea081ff541e8e2d816d21c01df553993ac9cbcccfe0`; seven HDUs; 59 × 59 image; WCS offset 1.864 arcsec; PNG preview PASS. The earlier on-prem IBE `ConnectTimeout` in [#51768009007](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51768009007) remains useful incident history; the fallback is the verified path for this run. This is one-product live retrieval/preview evidence only; scientific calibration remains `NOT_PERFORMED`.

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


## Live six-detector DR1 science campaign

A scoped real-data campaign has now been run against official IRSA SPHEREx DR1 products:

- [Workflow run #51781074524](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781074524)
- [Raw FITS cutouts and JSON report artifact](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781074524/artifacts/17847006359)
- [Campaign results and limitations](SCIENCE_CAMPAIGN_RESULTS_2026-12-25.md)

Eighteen products (three per detector) passed the structural checks across D1–D6. The embedded ePSF tables matched the separately published official DR1 detector calibration files in 18/18 comparisons (maximum absolute difference 0.0). Seventeen source fits produced positive flux and uncertainty; one D6 fit was flagged degenerate. 13 2MASS/AllWISE SED consistency comparisons were recorded over the overlapping reference wavelength range.

This is a reproducible one-target DR1 validation baseline, not complete instrument calibration. The catalogue interpolation is not bandpass-integrated, D1 has no reference overlap; one D6 point falls within W2 and two longer points are not extrapolated, empirical stellar PSF residual analysis remains open, and independent scientific reviewer approval has not been performed. Overall scientific validation remains `NOT_PERFORMED`.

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

As of 2026-12-25, PR #18 has been merged into `main` as `f9d046ac90cf2ac4d6aa9e4265af57db024ab1e3`. Post-merge evidence:
- CI [#51782153403](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153403): passed.
- Backup/restore [#51782153313](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153313), live SPHEREx sample validation [#51782153406](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153406), secret scan [#51782153451](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153451), and upstream smoke checks [#51782153290](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153290): passed.
- CodeQL [#51782153373](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153373), SBOM/Trivy [#51782153310](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153310), and container publishing [#51782153328](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153328): running when this record was refreshed; confirm final results before release.
- Pre-merge passive ZAP [#51781788867](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781788867): completed successfully; this is not a penetration test.

The live six-detector science campaign is a scoped evidence baseline with status **PASS_WITH_REVIEW_FLAGS**, not independent scientific approval. External penetration testing, production identity-provider/proxy verification, local Windows deployment checks and public production deployment are not claimed. Keep those gates pending until the corresponding real-world evidence is attached.

Use the [Scientific Validation Report Template](SCIENTIFIC_VALIDATION_REPORT_TEMPLATE.md) for detector/release evidence, the [Independent Security Review Package](INDEPENDENT_SECURITY_REVIEW_PACKAGE.md) for third-party assessment, and the [Public Showcase Guide](PUBLIC_SHOWCASE_GUIDE.md) for portfolio assets. Keep each status marked pending until its evidence is attached.


## Main-branch status refresh — 2026-12-26

The current `main` head is `985b892b35e01b67a07567a57f67fb55011e982a`, following the merge of PR #49. Eight push-triggered workflows on this commit completed successfully: CI, CodeQL, secret scan, backup/restore, live SPHEREx validation, live upstream smoke checks, supply-chain inventory/container scan and OWASP ZAP passive baseline.

The older PR #18 and commit-specific workflow references above are historical evidence, not the current branch baseline. The live science status remains **PASS_WITH_REVIEW_FLAGS** for the scoped automated campaign, with independent scientific approval still outstanding. No public demo or production deployment is claimed. Independent penetration testing, human accessibility review and operator-owned production checks remain pending.

The proposed `v1.1.0` release is not published merely because its release notes have been drafted. Update the release baseline after the Git tag and GitHub Release are actually created and verified.
