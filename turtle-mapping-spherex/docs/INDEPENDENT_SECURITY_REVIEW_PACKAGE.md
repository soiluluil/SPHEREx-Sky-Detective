# Independent security review package

> Preparation guide only. This document is not a penetration-test report, certification, or claim that an independent review has occurred.

## 1. Objective and release gate

Obtain an independent, written assessment of the application and its intended staging deployment before public production use. The reviewer must not be the author or deployment operator. Keep the tested Git commit and container image digest fixed for the assessment.

## 2. Scope to agree in writing

- Application web UI and API routes, including the Control Center at `/superadmin`.
- Authentication, MFA enrollment/recovery, session lifecycle, logout and OIDC integration.
- Role/permission boundaries for all admin, job, dataset, upload and object endpoints.
- FITS/image upload parsing, validation, quarantine, scanning and publish lifecycle.
- Outbound archive/catalogue URL handling, redirects, DNS and proxy behaviour.
- Rate limits, Redis failure behaviour, queue controls and resource-exhaustion boundaries.
- Database, object storage, backup encryption, restore permissions and secrets handling.
- Reverse proxy, TLS, container runtime, network exposure, logs and monitoring in staging.

Explicitly list exclusions, including third-party NASA/IRSA/Gaia/AllWISE/SIMBAD infrastructure. Do not scan or stress third-party services without their written authorization.

## 3. Safe test environment

- Use an isolated staging deployment with synthetic or approved public test data.
- Create disposable test accounts for anonymous, regular administrator and superadmin roles.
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

Every finding should include:

- Unique finding ID, title and severity.
- Affected component, endpoint and tested version.
- Preconditions, reproducible steps and sanitized evidence.
- Security impact and realistic threat scenario.
- Recommended remediation and compensating controls.
- Owner, remediation commit and target date.
- Retest status, retest date and evidence link.

The final report must include tested commit SHA, image digest, environment description, scope, exclusions, tools and versions, dates, executive summary, findings, residual risks and reviewer identity/qualification.

## 6. Remediation and closure

Track each finding as OPEN, ACCEPTED_RISK, FIX_IN_PROGRESS, FIXED_PENDING_RETEST, or CLOSED_VERIFIED. A finding is not closed merely because a code change was committed; attach successful retest evidence. Re-run relevant automated tests and security scans after remediation.


## Repository-side controls added after the initial package draft

- Strict IRSA cutout URL authority/path validation (HTTPS, exact hostname, standard port, no URL credentials, no encoded traversal or unsafe path segments).
- FITS upload preflight checks the HDU count, declared image axes/pixel counts and estimated expanded data bytes before loading image arrays; raster uploads are bounded by declared dimensions and pixel count before verification. Regression tests cover oversized FITS/raster headers and ensure large binary-table rows are not mistaken for image axes. This does not replace parser fuzzing.
- MFA enrollment and recovery-code regeneration are throttled after eight failed attempts per identity/client in 15 minutes. Ten random recovery codes are stored only as SHA-256 hashes, each is single-use, and the UI displays plaintext once. Regeneration requires the current TOTP code; no MFA bypass exists.
- ZIP upload inspection rejects symlinks, encrypted entries, unsafe paths, oversized entries and extreme compression ratios; archives are never extracted.
- ClamAV clean/infected/unavailable behavior is covered, including fail-closed scanner outage when antivirus is required.
- Production Compose now places Caddy on an isolated edge network and configures Uvicorn to trust only Caddy's static IP; a negative test proves an untrusted container cannot spoof forwarded HTTPS. The deployed host/network and real TLS path still require staging verification.
- Deep-link values are range/format validated before being copied into form controls; a Playwright injection regression test covers HTML-like query input.
- COEP `credentialless`, COOP/CORP, CSP and no-store headers are set and tested.
- CycloneDX Python and container SBOMs plus Trivy image vulnerability inventory are generated by [supply-chain-evidence.yml](../../.github/workflows/supply-chain-evidence.yml); weekly Dependabot checks cover Python, Docker and GitHub Actions.
- These are repository-controlled safeguards and automated evidence. They do not replace the external review items in the scope above.

## 7. Current evidence status

Verified on PR #49 head `ad955c262155d7a04d371c4296e8451495229c0e` on 25 December 2026:

| Evidence | Status |
|---|---|
| Backend tests/security lint | 111 tests passed; Bandit passed; pip-audit passed with one scoped Pillow VEX exception in CI run [51817782369](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782369) |
| Browser E2E | 14 Playwright tests passed in [CI run 51817782369](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782369) |
| CodeQL / secret scan | Passed: [51817782368](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782368), [51817782160](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782160) |
| OWASP ZAP passive baseline | 66 PASS, 0 FAIL, 2 WARN: [run 51817782245](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782245); warnings require human triage; not a penetration test |
| SBOM / Trivy inventory | Workflow passed: [run 51817782311](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782311); generated artifacts still require reviewer inspection |
| Backup/restore mechanics | Passed in isolated environment: [run 51817782172](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782172); not production disaster-recovery evidence |
| Live SPHEREx sample | Fixed public IRSA sample passed: [run 51817782385](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782385); not broad science validation |
| Live production authentication/authorization review | Pending operator staging deployment |
| Parser fuzzing and authenticated business-logic/IDOR review | Pending authorized independent tester |
| Human accessibility review | Pending screen-reader, contrast, keyboard and device testing |
| Independent penetration test and retest report | NOT PERFORMED |

Do not describe the project as independently audited, penetration-tested, or security-certified until a qualified external reviewer completes the agreed scope and supplies a report.

### Dependency exception to review

The current dependency audit contains one narrowly scoped Pillow exception: CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9. The application does not call Pillow's vulnerable `ImageMath` operations; this does not mean Pillow 13.0.0 is generally fixed. See [Vulnerability Exceptions and VEX Decisions](VULNERABILITY_EXCEPTIONS.md), and re-evaluate after the upstream 13.1.0 release scheduled for 2 January 2027. The reviewer should confirm the code-path assessment and verify that no new ImageMath use has been introduced.
