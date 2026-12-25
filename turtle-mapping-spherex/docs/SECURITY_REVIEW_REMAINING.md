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

## Latest verified automated baseline

The latest branch-head workflow set completed successfully on 25 December 2026:
- CI [#51828293272](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580037): backend **136 passed, 1 warning**; browser **15 passed** including axe WCAG 2.1 A/AA; Compose validation; ClamAV clean/EICAR; isolated backup/restore.
- CodeQL [#51828293304](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580086) passed for Python and JavaScript/TypeScript.
- Secret scan [#51828293278](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580042) passed across full Git history.
- Atheris upload parser fuzzing [#51828293323](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580048) passed **213,347 executions in 91 seconds**, with corpus/crash artifact uploaded.
- OWASP ZAP passive baseline [#51828293275](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580115): **66 PASS, 0 FAIL, 2 WARN**. The warnings are (1) query values reflected into form-control state (numeric/date validation and allow-listed selects are present; browser injection regression passes) and (2) non-storable dynamic content (intentional `no-store` behaviour). They are not confirmed exploitable findings, but require manual reviewer triage.
- Supply-chain inventory [#51828293325](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580027) generated Python/container SBOMs and Trivy reports; review artifacts before release.
- Live SPHEREx/IRSA sample [#51828293294](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580020) passed.
- CALSPEC campaigns [#51828293289](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580021): GD153 17/17, GD71 14/14, G191B2B 16/16 bandpass comparisons; **47 total, zero failed comparisons**. Scientific interpretation and independent sign-off remain open.

Automated scans and fuzzing are supporting evidence only. They do not replace an independent penetration test, human accessibility assessment or qualified scientific review.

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


## Main-branch status refresh — 2026-12-26

Current `main`: `985b892b35e01b67a07567a57f67fb55011e982a` (PR #49 merged). The following eight push-triggered workflows completed successfully on this commit: CI, CodeQL, secret scan, backup/restore, live SPHEREx validation, live upstream smoke checks, supply-chain inventory/container scan, and OWASP ZAP passive baseline.

These are automated repository checks only. The OWASP ZAP run is a passive baseline, not a penetration test; successful CI does not establish production security. The independent penetration test, authenticated deployed IDOR/privilege-escalation assessment, human accessibility review, production identity-provider/proxy verification and production off-site restore drill remain pending. No independent security certification is claimed.
