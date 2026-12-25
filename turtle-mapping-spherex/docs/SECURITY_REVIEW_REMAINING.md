# Security review: remediation status and external-review gates

**Assessment type:** repository-level self-assessment with automated evidence. This is not an independent penetration test or production security certification.

## Implemented controls

- Argon2id password hashing, TOTP MFA, throttled MFA verification and ten random hashed single-use recovery codes. Recovery codes are shown once, can be consumed once, and can be rotated only with a current TOTP.
- HTTP-only/SameSite session cookies, security response headers and regression coverage for the trusted reverse-proxy cookie path and forwarded-header spoof rejection.
- OIDC validation for verified email, issuer, subject and configured AMR/ACR MFA claims; superadmin issuer/subject binding is regression-tested.
- Role-boundary negative tests across protected admin, dataset, invitation, user-management and audit routes.
- Redis fail-closed rate-limit behaviour when explicitly enabled; production Redis and multi-worker configuration still require operator verification.
- Exact HTTPS IRSA host/path validation, rejection of credentials and encoded traversal, and redirects disabled in the archive client.
- Upload type/size checks, FITS HDU/axis/pixel/expanded-size preflight, raster dimension limits, ZIP traversal/symlink/encryption/size/ratio rejection, and quarantine/private-storage controls.
- Malware scanning in production Compose; clean/EICAR integration and scanner-unavailable fail-closed tests.
- Bandit, CodeQL, secret scanning, pip-audit, CycloneDX SBOM generation, Trivy container inventory and passive OWASP ZAP workflow.

These controls reduce known risks but do not replace fuzzing, deployment review or independent testing.

## Latest automated evidence

Verified against PR #49 head `ad955c262155d7a04d371c4296e8451495229c0e` on 25 December 2026:

- CI [#51817782369](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782369): backend 111 passed; Bandit passed; dependency audit passed with the single scoped Pillow VEX; browser E2E 14 passed; Compose validation and ClamAV clean/EICAR integration passed.
- CodeQL [#51817782368](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782368): passed.
- Secret scan [#51817782160](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782160): passed.
- Backup/restore [#51817782172](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782172): passed for isolated PostgreSQL, local-file and S3-compatible object restore mechanics.
- Supply-chain inventory [#51817782311](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782311): SBOM generation and Trivy HIGH/CRITICAL scan workflow passed; this is inventory/report evidence, not a universal zero-vulnerability claim.
- OWASP ZAP passive baseline [#51817782245](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782245): 66 PASS, 0 FAIL, 2 WARN. The warnings concern user-controllable HTML form attributes and non-storable content. They require human context/policy triage; they are not reported here as confirmed exploitable vulnerabilities.
- Live SPHEREx/IRSA sample [#51817782385](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782385): passed for the fixed public sample only.

## Pillow advisory — temporary VEX, not a fixed dependency

The current published Pillow release as of 25 December 2026 is 13.0.0. Advisory CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9 affects a specific `PIL.ImageMath` integer division/modulo operation. Pillow 13.1.0 is the upstream patched release but is not yet published on PyPI; upstream has scheduled it for 2 January 2027. The application source currently has no `PIL.ImageMath` usage.

CI suppresses only this advisory under [VULNERABILITY_EXCEPTIONS.md](VULNERABILITY_EXCEPTIONS.md). This is a temporary code-path-specific risk acceptance, not a claim that Pillow 13.0.0 is generally patched. Recheck after 2 January 2027, upgrade to 13.1.0 when published, remove the suppression and rerun dependency audit, tests and container scan.

## Remaining independent security work

| Area | Evidence still required | Owner |
|---|---|---|
| Auth/session | Live OIDC tenant and claims mapping; production secret provisioning/rotation; cookie and proxy configuration; CSRF posture | Repository owner / operator |
| Authorization | Authenticated IDOR and privilege-escalation assessment across object, job and admin routes | Qualified external tester |
| Upload/parser | Sustained malformed/polyglot FITS and image fuzzing, resource-exhaustion tests and parser review | Security tester |
| SSRF/network | DNS rebinding, IPv4/IPv6 literals, alternate encodings, redirect/proxy behaviour and outbound allow-list review | Security tester |
| Rate limiting | Production Redis fail-closed mode, trusted client IP and multi-worker consistency | Repository owner / operator |
| Container/storage | Review image digest, SBOM/Trivy artifacts, base-image pinning, bucket policies, ACLs and network isolation | Operator / reviewer |
| Operations | Monitoring, alerting, log redaction, incident response and encrypted off-site restore drill | Repository owner / operator |
| Accessibility | Human screen-reader, keyboard, contrast and physical-device assessment | Human reviewer |

## External review execution requirements

Before an external assessment, provision an isolated staging deployment and use [INDEPENDENT_SECURITY_REVIEW_PACKAGE.md](INDEPENDENT_SECURITY_REVIEW_PACKAGE.md). Provide written authorization, exact commit and image digest, scope, test window, reviewer-safe accounts and emergency contact. Never share production secrets.

The final report must include tool/version inventory, authenticated test coverage, findings with severity and reproducible evidence, exclusions, remediation commits and retest results. Do not run destructive or high-volume tests against NASA/IRSA or other third-party services; use mocks/fixtures unless the service owner explicitly authorizes testing.

## Release gate

Do not claim an independent security audit or penetration-test approval until a qualified third party has tested the agreed deployed scope and supplied a report. Automated scanners and repository self-assessment are supporting evidence only. The release gate remains open for the independent review and operator-owned checks above.
