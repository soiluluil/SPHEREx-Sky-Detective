# Security threat model and self-assessment

**Assessment type:** repository-level author-assisted review  
**Scope:** application code, API boundaries, upload pipeline, background jobs, containers, dependencies, and backup workflow  
**Not an independent penetration test:** do not describe this document as an external audit.

## Assets
- Administrator identities, password hashes, TOTP secrets, sessions, and OIDC identity bindings.
- Private FITS uploads, derived science products, and unpublished catalogue records.
- Database contents, object-storage credentials, session signing key, Redis credentials, and OIDC secrets.
- Scientific provenance, generated reports, and audit history.
- Availability of API, worker, queue, and archive/catalogue integrations.

## Trust boundaries
1. Browser to FastAPI: untrusted requests, cookies, uploaded files, and client-supplied identifiers.
2. FastAPI to external archive/catalogue services: outbound requests and untrusted remote responses.
3. API to PostgreSQL/SQLite, Redis/RQ, filesystem, and S3-compatible object storage.
4. API/worker to FITS, image, XML, ZIP, CSV, and PDF parsers.
5. Administrator actions to publication, approval, invitation, and role-management workflows.
6. Backup artifacts to off-host storage and recovery operators.

## Threat register
| Threat | Impact | Existing control/evidence | Required follow-up |
|---|---|---|---|
| Broken admin authorization / privilege escalation | Critical | Per-request permission checks, protected-route matrix and authenticated known-object mutation regression test | Independent authenticated IDOR/privilege-escalation assessment across all object/job/admin routes |
| Session theft / fixation / weak signing secret | High | HTTP-only SameSite cookies, random secret fallback, security headers | Review rotation, logout invalidation, CSRF model, production secret handling |
| Password/TOTP compromise | Critical | Argon2id, TOTP, throttled enrollment/login, hashed single-use recovery codes | Verify real IdP MFA claims and production account recovery procedures |
| Malicious or oversized FITS/image upload | High | Type/size validation, quarantine, private storage, ClamAV fail-closed, scheduled Atheris fuzz target for FITS/raster/ZIP validators | Review fuzz corpus/crash artifacts continuously; independent parser review and deeper coverage-guided fuzzing |
| SSRF via user-controlled archive URL | Critical | Fixed archive/catalogue hosts, strict URL/path allow-lists and redirects disabled | Independent DNS-rebinding, IPv4/IPv6, proxy and redirect assessment |
| Redis outage bypasses throttling | High | Fail-closed option and regression tests | Verify production config always enables fail-closed and monitor 503s |
| Queue abuse / expensive science jobs | High | Bounded job inputs and request limits | Verify per-user quotas, queue concurrency limits, job timeout and cancellation in deployment |
| Object storage exposure | Critical | Private bucket model, non-root services, authenticated storage | Verify bucket policy, credentials, network isolation and backup permissions in deployment |
| Secret leakage in logs/backups | High | Secret scanning and logging guidance | Add deployment log-redaction evidence and retention controls |
| Backup tampering / disclosure / ransomware | Critical | SHA-256 manifest; CI age encryption/decryption round-trip and isolated S3-compatible remote read-back | Configure real off-site immutable retention, separate key custody and production restore rehearsal |
| Audit log alteration | Medium | Audit records persisted in application database | External append-only export or tamper-evident chain |
| Dependency/container compromise | High | Bandit, pip-audit with one scoped Pillow VEX, CodeQL, SBOM and Trivy inventory | Remove the VEX only after a published Pillow release is confirmed patched; review image digests and SBOM |

## Verification commands

Run from `turtle-mapping-spherex/apps/api`:

    python -m pytest tests -q
    bandit -q -r app
    python -m pip_audit --ignore-vuln CVE-2026-137940
    python fuzz/fuzz_upload_validation.py -max_total_time=900 -max_len=1048576 fuzz/corpus

The Atheris workflow runs a short fuzz session on relevant PR changes and a longer weekly session, retaining the evolving corpus and crash artifacts. This is continuous repository-side parser fuzzing, not an external penetration test.

As of 25 December 2026, PyPI's latest Pillow release is 13.0.0. Upstream merged a fix in commit `f1d7ae1`, but the official GitHub advisory still lists no patched release and Pillow 13.1.0 remains unreleased. CI suppresses only CVE-2026-137940 under the scoped VEX in `docs/VULNERABILITY_EXCEPTIONS.md`; all other pip-audit findings remain blocking. A source guard prevents application use of Pillow ImageMath.

## Release gate
- [ ] All automated checks pass on the exact release commit.
- [ ] Continuous fuzzing runs without crashes; new corpus findings are triaged and minimized.
- [ ] Negative authorization tests cover every privileged API family and object reference.
- [ ] Production secrets, TLS, Redis, storage, and scanner configuration are reviewed.
- [ ] Backup encryption, off-host retention, and restore are verified in the operator's environment.
- [ ] A qualified independent reviewer records scope, commit, date, findings, severity, remediation, and retest.

## Current conclusion

The repository has defense-in-depth controls, an automated upload-parser fuzzing harness, and regression tests. This self-assessment does not establish that the system is secure or independently audited. Deployment-specific controls, production OIDC verification, sustained external fuzzing, authenticated business-logic testing, and a qualified external security assessment remain open.


## Main-branch automated status — 2026-12-26

The application baseline commit `985b892b35e01b67a07567a57f67fb55011e982a` (PR #49 merge) had eight successful push-triggered workflow runs: CI, CodeQL, secret scan, backup/restore, live SPHEREx validation, live upstream smoke checks, supply-chain inventory/container scan and OWASP ZAP passive baseline. Subsequent documentation-refresh commits do not change application code. These checks do not close the independent security, production deployment or operational review gates above.
