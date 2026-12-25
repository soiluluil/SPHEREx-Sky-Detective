# Security review: remediation status and external-review gates

**Assessment type:** repository-level self-assessment with automated evidence. This is not an independent penetration test or production security certification.

## Implemented repository controls

- Argon2id password hashing, TOTP MFA, throttled verification and ten random hashed single-use recovery codes.
- HTTP-only/SameSite session cookies, security response headers, OIDC issuer/subject/verified-email validation, AMR/ACR matching and trusted-proxy regression tests.
- Per-request permission checks and negative protected-route tests; a new authenticated regression proves a view-only administrator cannot edit or publish a known dataset ID.
- Strict IRSA URL authority/path validation, redirects disabled, and bounded catalogue/archive request inputs.
- FITS HDU/axis/pixel/expanded-size preflight, raster dimension limits, ZIP traversal/symlink/encryption/size/ratio rejection and private quarantine.
- ClamAV clean/infected/unavailable fail-closed coverage.
- New Atheris upload-parser fuzz target for FITS, raster and ZIP validators: short PR fuzz run plus a longer weekly run, with corpus and crash artifacts.
- New source guard prevents use of Pillow's vulnerable ImageMath evaluator in application code; a daily advisory watcher waits for both an official patched-version declaration and a non-yanked PyPI release before opening an upgrade issue.
- Bandit, pip-audit with one scoped VEX, CodeQL, secret scanning, CycloneDX SBOM, Trivy inventory and OWASP ZAP passive baseline.
- New operator-triggered deployment preflight checks DNS, HTTPS/TLS validation, health/security headers and OIDC discovery metadata.
- Backup workflow includes age encryption/decryption and isolated S3-compatible off-site upload/read-back mechanics.

## Last verified automated baseline

The prior complete workflow set on code head `ad955c262155d7a04d371c4296e8451495229c0e` passed on 25 December 2026:
- Backend: 111 tests passed; Bandit and pip-audit passed with the one scoped Pillow VEX.
- Browser E2E: 14 passed.
- CodeQL and secret scan passed.
- Live fixed SPHEREx/IRSA sample passed.
- ClamAV clean/EICAR, isolated backup/restore, Compose validation, SBOM/Trivy and passive ZAP (66 PASS, 0 FAIL, 2 WARN) passed.

New CALSPEC conversion tests, Pillow source guard, authenticated known-object permission test, axe WCAG test and the Atheris fuzz workflow were added after that head. **They are not marked passed until fresh Actions runs on the latest commit finish successfully.**

## Pillow advisory — merged upstream fix, no published patched release

The GitHub-reviewed advisory for CVE-2026-137940 currently lists affected Pillow versions through 13.0.0 and **no patched release**. Pillow 13.1.0 remains marked unreleased. Upstream merged a source fix in PR #10641 / commit `f1d7ae1`, but that does not make an unreleased build a supported package. The application has no ImageMath use and now has a source regression guard. CI suppresses only this advisory under [VULNERABILITY_EXCEPTIONS.md](VULNERABILITY_EXCEPTIONS.md). Re-evaluate against the official advisory when a release is published; upgrade only when the published version is confirmed patched, remove the suppression and run the full audit.

## Still requires independent or operator-owned verification

| Area | Required evidence | Owner |
|---|---|---|
| Auth/session | Live OIDC tenant and claims mapping; production secret provisioning/rotation; secure cookies and proxy config; CSRF posture | Repository owner / operator |
| Authorization | Authenticated IDOR and privilege-escalation assessment across object, job and admin routes | Qualified external tester |
| Upload/parser | Review continuous fuzz corpus; extended malformed/polyglot FITS and image fuzzing; parser crash triage and resource-exhaustion assessment | Security tester |
| SSRF/network | DNS rebinding, IPv4/IPv6 literals, alternate encodings, redirects, proxy behaviour and outbound allow-list review | Security tester |
| Accessibility | Human screen-reader, keyboard, contrast and physical-device assessment | Human reviewer |
| Container/storage | Review image digest, SBOM/Trivy artifacts, base images, bucket policies, ACLs and network isolation | Operator / reviewer |
| Operations | Live DNS/TLS, monitoring, alert tests, log redaction, incident response and encrypted off-site restore drill | Repository owner / operator |
| Science | Independent review of CALSPEC selection, reference-star campaign, D1–D4 residuals and calibration methodology | Qualified astronomy reviewer |

## External review execution requirements

Use [INDEPENDENT_SECURITY_REVIEW_PACKAGE.md](INDEPENDENT_SECURITY_REVIEW_PACKAGE.md) to provision an isolated staging deployment and agree written authorization, exact commit/image digest, scope, test window, reviewer-safe accounts and emergency contact. Never share production secrets.

The final report must include tool/version inventory, authenticated test coverage, findings with severity and reproducible evidence, exclusions, remediation commits and retest results. Do not run destructive or high-volume tests against NASA/IRSA or other third-party services; use mocks/fixtures unless the service owner explicitly authorizes testing.

## Release gate

Do not claim an independent security audit or penetration-test approval until a qualified third party has tested the agreed deployed scope and supplied a report. Automated scanners, Atheris CI fuzzing and repository self-assessment are supporting evidence only. The release gate remains open for the independent review and operator-owned checks above.
