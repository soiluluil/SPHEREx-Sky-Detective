# Independent security review package

> Preparation guide only. This document is not a penetration-test report, certification, or claim that an independent review has occurred.

## 1. Objective and release gate

Obtain an independent, written assessment of the application and its intended staging deployment before public production use. The reviewer must not be the author or deployment operator. Keep the tested Git commit and container image digest fixed for the assessment.

## 2. Scope to agree in writing

- Application web UI and API routes, including the Control Center at `/superadmin`.
- Authentication, MFA enrollment/recovery, session lifecycle, logout and OIDC integration.
- Role/permission boundaries for all admin, job, dataset, upload and object endpoints; authenticated IDOR and privilege escalation.
- FITS/image upload parsing, validation, quarantine, scanning and publish lifecycle; review Atheris corpus and conduct extended parser fuzzing.
- Outbound archive/catalogue URL handling, redirects, DNS and proxy behaviour.
- Rate limits, Redis failure behaviour, queue controls and resource-exhaustion boundaries.
- Database, object storage, backup encryption, restore permissions and secrets handling.
- Reverse proxy, TLS, container runtime, network exposure, logs and monitoring in staging.

Explicitly list exclusions, including third-party NASA/IRSA/Gaia/AllWISE/SIMBAD infrastructure. Do not scan or stress third-party services without their written authorization.

## 3. Safe test environment

- Use an isolated staging deployment with synthetic or approved public test data.
- Create disposable test accounts for anonymous, read-only administrator, dataset editor, publisher and superadmin roles.
- Use staging-only credentials and a documented reset/restore procedure.
- Never provide production secrets, real user uploads, private signing keys or backup decryption identities to the reviewer.
- Agree test window, source IPs, rate limits, emergency stop contact and data-handling requirements.
- Prohibit destructive testing outside the approved staging scope.

## 4. Review checklist

| Domain | Required review evidence |
|---|---|
| Authentication/session | Password handling, Argon2id configuration, MFA setup/recovery, session rotation/invalidation, cookie flags, CSRF and proxy trust |
| Authorization | Negative tests for every privileged route, object-level access, IDOR, role escalation and cross-tenant boundaries where applicable |
| Input and output | Validation, injection, XSS, unsafe deserialization, path traversal, template/output encoding |
| SSRF/outbound requests | Host/path allow-lists, redirects, DNS rebinding, IPv4/IPv6 literals, encoded URLs, proxy variables and timeouts |
| Uploads | Malformed/polyglot FITS, oversized data, decompression/resource exhaustion, parser crashes, quarantine isolation and publish authorization |
| Malware scanning | Clean/malicious test fixture handling, scanner timeout, unavailable scanner and fail-open/fail-closed behaviour |
| Abuse controls | Rate limits, account lockout, queue abuse, Redis unavailable behaviour, trusted proxy/client IP handling |
| Secrets and privacy | Secret exposure, log redaction, retention, sensitive metadata and error responses |
| Infrastructure | TLS, exposed ports, container privileges, image provenance, dependency/OS package findings, network segmentation |
| Recovery | Backup confidentiality, key custody, restore authorization, integrity verification and incident recovery |

## 5. Required report format

Every finding should include unique ID, title, severity, affected component/endpoint/version, preconditions, reproducible steps, sanitized evidence, impact, recommended remediation, owner, remediation commit and retest status. The final report must include tested commit SHA, image digest, environment description, scope, exclusions, tools and versions, dates, findings, residual risks and reviewer identity/qualification.

## 6. Repository-side evidence and limitations

- A regression test proves a logged-in view-only administrator cannot edit or publish a known dataset ID. This is one permission-boundary control, not proof that every route is free of IDOR.
- Atheris fuzzing now targets FITS, raster and ZIP upload validators. Relevant PRs run a short session; a weekly workflow runs longer and retains corpus/crash artifacts. The first green run and ongoing crash triage are required; this is not a substitute for independent parser review.
- Playwright includes an axe-core WCAG 2.1 A/AA audit. This is automated accessibility testing only; it does not replace screen-reader or physical-device testing.
- The deployment preflight checks public DNS, HTTPS/TLS validation, health/security headers and OIDC discovery. It does not authenticate a user or validate client credentials/MFA claims.
- The backup workflow tests age encryption/decryption and isolated S3-compatible upload/read-back. It does not configure the owner's actual off-site account or prove production disaster recovery.
- The Pillow ImageMath advisory has an upstream merged fix commit but no currently published patched release. The application source is guarded against ImageMath usage; see [VULNERABILITY_EXCEPTIONS.md](VULNERABILITY_EXCEPTIONS.md).

## 7. Current evidence status

| Evidence | Status |
|---|---|
| Repository threat model and self-assessment | Present; author-produced |
| Latest backend/browser/Compose/ClamAV/backup CI | Passed: 136 backend tests, 15 browser tests including axe, Compose, ClamAV clean/EICAR and isolated backup/restore |
| CodeQL and secret scan | Passed on latest branch head |
| Upload parser fuzzing | Passed 213,347 Atheris executions in 91 seconds; corpus/crash artifact retained for reviewer triage |
| OWASP ZAP passive baseline | 66 PASS, 0 FAIL, 2 WARN; manual triage required for query-driven form-control reflection and intentional no-store responses |
| SBOM and container vulnerability inventory | Generated; review artifacts before release |
| Live CALSPEC bandpass campaigns | 47/47 comparisons across GD153, GD71 and G191B2B; zero failed comparisons; diagnostic results only |
| Live production DNS/TLS and OIDC preflight | Workflow available; requires owner-provided staging URL and discovery endpoint |
| Full deployed authentication/authorization review | Pending |
| Independent penetration test and retest report | NOT PERFORMED |
| Independent scientific review | NOT PERFORMED |
| Human accessibility review | NOT PERFORMED |
| Production off-site backup and restore | NOT PERFORMED |

Do not describe the project as independently audited, penetration-tested, scientifically certified or production-ready until the relevant independent and operator-owned evidence exists.

## 8. External review deliverables

Before assessment, provide written authorization, exact commit and image digest, scope, test window, test account roles, emergency contact, and data-handling rules. Never share production secrets.

The report must include authenticated testing, tools/versions, findings, severity, reproduction evidence, exclusions, remediation commits and retest results. Do not run destructive or high-volume tests against NASA/IRSA or other third-party services; use mocks/fixtures unless the service owner explicitly authorizes testing.


## Main-branch automated status — 2026-12-26

The application baseline commit `985b892b35e01b67a07567a57f67fb55011e982a` (PR #49 merge) had eight successful push-triggered workflow runs: CI, CodeQL, secret scan, backup/restore, live SPHEREx validation, live upstream smoke checks, supply-chain inventory/container scan and OWASP ZAP passive baseline. Subsequent documentation-refresh commits do not change application code. This is repository automation evidence only; it is not an independent security assessment or scientific sign-off.
