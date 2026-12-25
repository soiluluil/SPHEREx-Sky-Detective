# Security review: remediation status and external-review gates

**Assessment type:** code-assisted repository review, not an independent penetration test.

## Controls already present in the repository

- Random per-process fallback for session signing when no configured secret is supplied; production must still provide a stable secret.
- HTTP-only/SameSite session cookies and security response headers.
- Argon2id password hashing and TOTP support for administrator accounts; MFA enrollment-code verification is throttled at eight failed attempts per identity/client in a 15-minute window and covered by a regression test. Ten hashed, single-use TOTP recovery codes are generated at enrollment; users can rotate them only with a current authenticator code.
- Rate limiting on selected public preview endpoints, with Redis fail-closed support when explicitly enabled.
- Fixed IRSA host/path validation for archive cutout URLs and redirects disabled in the archive client.
- Upload type/size validation, private storage/quarantine controls, and malware scanning in the production Compose path.
- FITS upload preflight now checks HDU count, declared image dimensions/pixel counts and estimated expanded data size before accessing image arrays; raster uploads are also bounded by declared dimensions and pixel count before verification. Regression tests cover oversized FITS and raster headers. These are defensive limits, not parser fuzzing or an independent security assessment.
- Bandit, pip-audit (without advisory suppressions; Pillow is pinned to the patched >=13.1.0 release), and CodeQL Python/JavaScript workflows.
- Security threat model and regression tests for Redis rate-limit outage behavior.


## New automated evidence and remediation (2026-12-25)

- Fixed a container-startup defect in local .env discovery: the loader no longer indexes a fixed number of parent directories and now safely searches existing ancestors. Regression tests cover the shallow container path, project .env discovery and deployment-environment precedence.
- Hardened OIDC MFA claim handling: configured AMR values must match exactly; ACR matching uses exact URI components rather than unsafe substring matching (so `notmfa` cannot satisfy `mfa`). The callback now requires verified email, subject and issuer claims, and existing superadmin issuer/subject binding is regression-tested.
- Added proxy-path regression coverage using Uvicorn's ProxyHeadersMiddleware: an HTTPS `X-Forwarded-Proto` from the trusted proxy results in a Secure, HttpOnly, SameSite=Strict session cookie.
- Expanded negative authorization tests across protected admin, dataset, invitation, user-management and audit routes.
- Added an OWASP ZAP baseline passive DAST workflow against an ephemeral local API container. This is a non-destructive passive scan, not a penetration test. Baseline run [#51775585212](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51775585212) completed with 63 PASS, five warning categories and zero FAIL; [JSON/HTML report artifact](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51775585212/artifacts/17844841553). The report identified missing form-action fallback and inline-style CSP, missing COEP/COOP/CORP, cacheable dynamic responses, a query-driven input-attribute reflection (informational) and a harmless source comment. Subsequent commits add explicit form-action, move inline style allowance to style-src-attr, add no-store on HTML/JSON/SSO responses, add COOP/CORP and add a Playwright input-injection regression test. A fresh ZAP run is required to verify those remediations.
- The production Docker image now starts in the ephemeral scan environment after the .env path fix; this exposed and corrected a real container-path bug.


- Hardened IRSA cutout URL handling: only HTTPS on the exact IRSA hostname and default/443 port is accepted; URL credentials, encoded traversal, dot segments, empty path segments and backslashes are rejected. The cloud-mirror mapper remains separately allow-listed.
- Production proxy trust was narrowed from Uvicorn's wildcard `--forwarded-allow-ips '*'` to an isolated Compose edge network: Caddy has the fixed address `172.30.255.3`, the API trusts only that address, and Caddy is not attached to the database/worker network. A regression test proves a different container IP cannot spoof `X-Forwarded-Proto: https` to obtain a Secure session cookie. Compose validation is required on the final PR head.
- Hardened uploaded ZIP inspection: symlinks, encrypted entries, unsafe paths, oversized entries and extreme compression ratios are rejected. ZIP contents are still never extracted.
- Added regression coverage for ZIP traversal/symlink rejection, ClamAV clean/infected responses, scanner-unavailable fail-closed behavior, and the IRSA cutout URL authority/path boundary.
- Added deep-link input validation before URL query values are copied into numeric/date/select controls, with a browser regression test for HTML-like query payloads.
- Added `Cross-Origin-Embedder-Policy: credentialless` and a corresponding response-header test.
- Added CycloneDX Python/container SBOM generation, Trivy HIGH/CRITICAL image inventory, and weekly Dependabot checks for Python, Docker and GitHub Actions. These produce reviewer evidence; scan findings still need human triage.
- Added concurrency cancellation to branch CI/security workflows so superseded runs do not keep occupying the queue.


### Latest automated evidence on PR head `bed7992`

- [CI #51781080831](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781080831): Compose validation, backend tests/security scan, real ClamAV clean/EICAR integration, browser E2E and backup/restore all passed.
- [CodeQL #51781080953](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781080953) and [secret scan #51781080856](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781080856): passed.
- [OWASP ZAP passive DAST #51781080814](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781080814): 66 PASS, two WARN categories, zero FAIL. The remaining warnings are user-controllable HTML element attribute (potential XSS) on three observations and non-storable content on ten observations. The deep-link Playwright regression passed, but the attribute warning still needs manual context review; non-storable responses are expected for sensitive dynamic endpoints and should be confirmed against the policy. [Report artifact](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781080814/artifacts/17846813351).
- [Supply-chain inventory #51781080834](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781080834): CycloneDX Python/container SBOMs and Trivy HIGH/CRITICAL image report were generated successfully. The workflow is inventory/report generation (exit-code 0), not a zero-vulnerability certification; reviewers must inspect the report artifact. [SBOM and scan artifact](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781080834/artifacts/17847420235).


- Latest [OWASP ZAP passive baseline #51781080814](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781080814) completed successfully: **66 PASS, zero FAIL, two informational warning categories**. [JSON/HTML evidence artifact](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781080814/artifacts/17846813351). The remaining hot spots are (1) query values reflected into form-control state (RA/Dec/radius are range-validated, dates are format-validated, selects are allow-listed and a Playwright HTML-like payload test passes) and (2) cache behavior: dynamic HTML/SSO is intentionally `no-store`, while static assets remain cacheable. These require reviewer triage but are not reported as confirmed exploitable findings by this passive scan.
- Latest backend suite on PR head `bed7992`: **96 passed**, Bandit completed, and pip-audit reported no known vulnerabilities (one documented/ignored advisory). Latest browser E2E, real ClamAV clean/EICAR, production Compose validation, backup/restore, CodeQL and secret scan all passed.
- Latest supply-chain run [#51781080834](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781080834) generated Python/container CycloneDX SBOMs and a Trivy HIGH/CRITICAL report. No HIGH/CRITICAL image vulnerabilities were present in the earlier inspected report; the latest artifact is available for independent triage.

## Still not independently verified

- A live identity-provider tenant, actual OIDC discovery metadata/client credentials, production DNS/TLS, Caddy proxy headers and the deployed cookie/session configuration are not available in this repository-only environment. The tests exercise the code path with a controlled fake provider and the actual Uvicorn proxy-header middleware, not the owner's live IdP.
- OWASP ZAP baseline is passive DAST only. It does not exercise authenticated business-logic attacks, IDOR, SSRF/DNS rebinding, upload parser fuzzing, privilege escalation or destructive workflows.
- A qualified external tester must still perform the authorized penetration test and issue a signed report/retest. No independent security audit or penetration-test approval is claimed.

## Remaining work before calling this a complete security review

| Area | Remaining evidence |
|---|---|
| Authentication/session | Verify production secret provisioning/rotation, logout invalidation, CSRF posture, cookie flags behind the actual proxy, TOTP recovery and abuse paths. |
| Authorization | Negative tests for every admin route and role boundary; prove no IDOR or privilege escalation across all object/job/admin endpoints. |
| Uploads | Malformed/polyglot FITS and image fuzzing, decompression/resource-exhaustion testing beyond the new declared-size guard, scanner timeout behaviour, and independent parser review. Automated ZIP traversal checks and ClamAV clean/infected/unavailable fail-closed tests already exist. |
| SSRF | Test redirects, DNS rebinding, IPv4/IPv6 literals, alternate encodings, proxy environment variables and all outbound URL-taking code paths. |
| Rate limiting | Verify production Redis configuration sets fail-closed, trusted proxy/client IP handling, per-account quotas, and multi-worker consistency. |
| Dependencies/containers | Pillow 13.0.x is the latest published release as of 25 December 2026. The app does not call ImageMath; CI suppresses only CVE-2026-137940 under the scoped VEX in VULNERABILITY_EXCEPTIONS.md. Recheck after 2 January 2027 and remove the exception once 13.1.0 is published. Continue scanning built images by digest, pin base images, produce SBOM and review OS packages. |
| Operations | Verify secrets/log redaction, bucket policies, network isolation, alerting and incident response against the deployed environment. |
| Independent review | External tester must record exact commit, scope, tools, findings, severity, reproduction evidence, remediation and retest. |

## Release gate

Do not state that the application passed a penetration test or independent security audit until a qualified third party has tested the deployed environment and supplied a report. Automated scanners and this self-assessment are supporting evidence only.


## External review execution package

The controls listed above are implementation claims and repository evidence, not a third-party verdict. Before requesting an assessment, prepare an isolated staging deployment and a reviewer-safe evidence bundle using [Independent Security Review Package](INDEPENDENT_SECURITY_REVIEW_PACKAGE.md).

Minimum review deliverables:

- Written authorization, scope, test window, staging URLs and emergency contact.
- Exact Git commit, container image digest, deployment configuration class and test account roles (never share production secrets).
- Test plan and tool/version inventory, including manual authorization and business-logic testing.
- Findings with severity, affected component, reproducible steps, impact, evidence and recommended remediation.
- Retest results tied to remediation commits and a final signed report.
- Explicit exclusions and residual risks.

Do not run destructive, high-volume or intrusive tests against public NASA/IRSA services or any third-party endpoint. Test application-controlled staging surfaces and use mocks/fixtures for upstream services unless the service owner has explicitly authorized testing.

### Evidence register

| Review item | Status | Evidence / owner |
|---|---|---|
| Repository self-assessment and threat model | Available; not independent | This document and SECURITY_THREAT_MODEL.md |
| Automated CodeQL / secret scan / dependency audit | Main-branch CI runs passed; not a penetration test | Link exact run IDs from README |
| Production authentication and session configuration | Pending deployment evidence | Operator to attach sanitized configuration evidence |
| Admin role/IDOR negative test matrix | Pending full test evidence | Independent reviewer |
| FITS parser/upload fuzzing and scanner fail-closed behavior | Pending staging evidence | Independent reviewer |
| SSRF, proxy and DNS-rebinding assessment | Pending staging evidence | Independent reviewer |
| Container/SBOM/image-digest review | Pending | Reviewer and release engineer |
| Independent penetration test and retest | Not performed | Qualified third party |

The release gate remains closed until a qualified independent reviewer has tested the agreed deployed scope and issued a report. Do not describe the product as independently audited or penetration-tested before then.


## Post-merge verification update — 2026-12-25

PR #18 was merged into `main` at `f9d046ac90cf2ac4d6aa9e4265af57db024ab1e3`. The previous PR-head references above (including `bed7992`) are historical evidence and must not be read as the current main commit.

Current post-merge runs:
- CI [#51782153403](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153403): passed, including backend tests, Bandit, dependency audit, Compose validation, real ClamAV clean/EICAR, browser E2E and backup/restore.
- Backup/restore [#51782153313](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153313), live SPHEREx sample validation [#51782153406](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153406), secret scan [#51782153451](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153451), and upstream smoke checks [#51782153290](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153290): passed.
- CodeQL [#51782153373](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153373), SBOM/Trivy [#51782153310](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153310), and container publishing [#51782153328](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153328): still running when this update was written.
- Passive ZAP on the final PR head [#51781788867](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781788867): completed successfully. It remains passive DAST only and does not replace authenticated penetration testing.

External penetration testing, live production IdP/proxy verification, and human review of scientific residual flags remain external gates; no independent audit or scientific certification is claimed.
