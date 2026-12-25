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
| Broken admin authorization / privilege escalation | Critical | Per-request admin permission checks; API tests | External role-boundary review and negative tests for every privileged route |
| Session theft / fixation / weak signing secret | High | HTTP-only SameSite cookies; random secret fallback; security headers | Review rotation, logout invalidation, CSRF model, production secret handling |
| Password/TOTP compromise | Critical | Argon2id for invited admins; TOTP enrollment; login throttling; MFA enrollment verification is now throttled per identity and client address (8 failures per 15-minute window), with regression coverage | Hashed, single-use recovery codes are generated at MFA enrollment and can be rotated only with a current TOTP code; login attempts remain rate-limited. |
| Malicious or oversized FITS/image upload | High | Type/size validation, quarantine, private storage, ClamAV fail-closed in Compose | Fuzz parsers, test decompression/resource exhaustion, verify scanner timeout behavior |
| SSRF via user-controlled archive URL | Critical | Fixed archive/catalogue hosts and bounded query templates | Independent outbound-request review; test redirects, DNS rebinding, IPv4/IPv6 edge cases |
| Redis outage bypasses throttling | High | Production fail-closed option; unit test for unavailable Redis | Verify production config always enables fail-closed and monitor 503s |
| Queue abuse / expensive science jobs | High | Bounded job inputs and request limits | Add per-user quotas, queue concurrency limits, job timeout and cancellation tests |
| Object storage exposure | Critical | Private bucket model, non-root services, authenticated storage | Verify bucket policy, credentials, network isolation and backup permissions in deployment |
| Secret leakage in logs/backups | High | Documentation warns against secrets in logs | Automated secret scanning and log redaction tests |
| Backup tampering / disclosure / ransomware | Critical | SHA-256 manifest and isolated restore workflow | Encrypt before off-host transfer; access separation; immutable retention; restore rehearsal |
| Audit log alteration | Medium | Audit records persisted in application database | External append-only export or tamper-evident chain |
| Dependency/container compromise | High | Bandit, pip-audit, container publishing workflow | Pin images by digest, scan published images, review exceptions and SBOM |

## Verification commands
Run from turtle-mapping-spherex/apps/api:

    python -m pytest tests -q
    bandit -q -r app
    python -m pip_audit --ignore-vuln CVE-2026-137940

As of 25 December 2026, Pillow 13.0.0 is the latest published release; 13.1.0 is scheduled for 2 January 2027 and is not yet installable. CI suppresses only CVE-2026-137940 under the scoped VEX in docs/VULNERABILITY_EXCEPTIONS.md; all other pip-audit findings remain blocking. This is a temporary exception, not a claim that the installed Pillow release is generally patched. Recheck after 2 January, upgrade, remove the exception and run the full audit.

## Release gate
- [ ] All automated checks pass on the exact release commit.
- [ ] Negative authorization tests cover each privileged API family.
- [ ] Upload tests cover malformed, oversized, polyglot, and decompression-bomb inputs.
- [ ] Outbound URL and redirect behavior is independently reviewed.
- [ ] Production secrets, TLS, Redis, storage, and scanner configuration are reviewed.
- [ ] Backup encryption, off-host retention, and restore are verified.
- [ ] An independent reviewer records scope, commit, date, findings, severity, remediation, and retest.

## Current conclusion
The repository has meaningful defense-in-depth controls and automated checks, but this self-assessment does not establish that the system is secure or independently audited. Deployment-specific controls, tamper-evident audit export, parser fuzzing, and an external security assessment remain open.