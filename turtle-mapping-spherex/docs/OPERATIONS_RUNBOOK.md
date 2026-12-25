# Operations and deployment runbook

This runbook defines operator actions required before the workbench is exposed to public users. Repository CI and a successful container build are not substitutes for a deployed-environment check.

## 1. Pre-deployment gates

- [ ] Choose an operator-owned host and DNS name; confirm the host is supported and patched.
- [ ] Configure unique secrets in a secret manager or protected deployment environment. Never commit the private `.env`.
- [ ] Configure the OIDC provider, verified administrator identity, MFA claims, and HTTPS callback.
- [ ] Configure PostgreSQL, authenticated Redis, private object storage, ClamAV, and persistent volumes.
- [ ] Confirm only Caddy exposes public HTTP/HTTPS ports. Do not publish the API, PostgreSQL, Redis, S3-compatible object storage, or ClamAV ports.
- [ ] Confirm the session signing key is generated randomly and remains stable across restarts.
- [ ] Review allowed outbound destinations and firewall rules for IRSA, Gaia, AllWISE, SIMBAD, and JPL services.
- [ ] Review the deployment configuration and security architecture with an independent reviewer.

## 2. Production configuration

Use the three Compose files as documented in the root README. Before starting, verify that every required variable is set and unique:

- `PUBLIC_DOMAIN`
- `POSTGRES_PASSWORD`
- `REDIS_PASSWORD`
- `RUSTFS_ACCESS_KEY` (or legacy `MINIO_ROOT_USER`)
- `RUSTFS_SECRET_KEY` (or legacy `MINIO_ROOT_PASSWORD`)
- `SESSION_SIGNING_KEY`
- `OIDC_DISCOVERY_URL`
- `OIDC_CLIENT_ID`
- `OIDC_CLIENT_SECRET`
- `OIDC_REDIRECT_URI`
- `OIDC_SUPERADMIN_EMAIL`

Generate a session key with a cryptographically secure generator, for example:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Do not reuse example values or passwords between services.

## 3. Automated live archive verification

The repository now includes [Live SPHEREx sample validation](../../.github/workflows/live-spherex-validation.yml). It runs after relevant changes reach `main`, on a monthly schedule, or when manually dispatched. The workflow starts the API on an isolated runner, retrieves the fixed public IRSA tutorial FITS product, validates the returned FITS metadata and PNG preview, and uploads a timestamped JSON report plus API log as a 90-day Actions artifact.

This proves only that the fixed public sample could be retrieved and rendered from the GitHub-hosted runner at that run time. It does not prove the user's deployed host, full product matrix, scientific calibration, or public uptime.

## 4. Post-deployment smoke checks

After deployment:

1. Open the HTTPS site and confirm the certificate is valid.
2. Check the health endpoint and confirm database, Redis, storage, and scanner checks are healthy.
3. Sign in through the configured OIDC provider and verify MFA enforcement.
4. Verify a non-admin cannot access administrative APIs.
5. Run the documented SPHEREx sample workflow and save its JSON report:
   ```bash
   cd turtle-mapping-spherex
   python scripts/validate_live_sample.py --base-url https://YOUR_DOMAIN
   ```
6. Confirm the preview is generated from the retrieved FITS response, not a placeholder.
7. Verify upload quarantine, malware scanning, approval, and private-file access boundaries using a non-sensitive test fixture.
8. Verify logs do not contain credentials, session cookies, or private FITS contents.

Keep the report with the deployment commit, UTC test time, environment name, and operator. A PASS means archive retrieval and preview rendering succeeded; it does not mean the science is calibrated or independently validated.

## 5. Monitoring and alerting

Configure an external uptime monitor for the HTTPS health endpoint and synthetic checks for search and cutout workflows. Alert on:

- API or worker unavailability.
- Database, Redis, object-storage, or ClamAV health failures.
- Repeated IRSA/catalogue upstream failures.
- Queue backlog and long-running jobs.
- Disk/object-storage capacity and database capacity.
- TLS certificate expiry.
- Repeated authentication failures and unexpected administrator changes.

Retain structured logs with a documented retention period. Avoid logging secrets, cookies, access tokens, private uploads, or sensitive user data.

## 6. Backup and restore drill

The repository includes `scripts/backup.py`, which backs up PostgreSQL, local SQLite stores, local uploads, and every object in a configured S3-compatible bucket. It writes a SHA-256 manifest for each payload file and a separate SHA-256 checksum for the archive. The [Backup and restore verification workflow](../../.github/workflows/backup-restore.yml) creates temporary PostgreSQL and RustFS S3-compatible services plus SQLite/upload fixtures, runs the backup, verifies archive and payload hashes, restores PostgreSQL into an isolated database, restores local files, and writes the object-store fixture back to RustFS for verification. This is an automated recovery-mechanics test, not a production backup, off-host retention, encryption, or disaster-recovery drill. The first successful CI restore drill completed on 2026-12-25 in [workflow run 51750301029](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51750301029): archive checksum passed, six payload files matched the manifest, PostgreSQL data restored, SQLite/upload fixtures restored, and an S3-compatible object was restored to RustFS and read back. The operator must still configure encrypted off-host retention and complete a production-environment restore drill.

### Optional client-side encryption with age

Install the age CLI on the trusted backup operator host and use a recipient public key. Keep the matching identity/private key in a separate secret manager or offline recovery location; never store it beside the backup or in the repository.

```bash
cd turtle-mapping-spherex
python scripts/backup.py --output /secure/staging/backups --age-recipient age1YOUR_PUBLIC_RECIPIENT
```

When encryption succeeds, the script writes a .tar.gz.age archive and checksum, then deletes the plaintext archive. If age is unavailable or encryption fails, the script exits with an error and preserves the plaintext archive for controlled recovery; protect and remove that plaintext file manually after resolving the failure.

Verify the encrypted archive checksum before decryption. Restore only into an isolated directory:

```bash
sha256sum --check turtle-backup-YYYYMMDDTHHMMSSZ.tar.gz.age.sha256
age --decrypt --identity /secure/recovery/age-identity.txt --output /secure/staging/restore.tar.gz turtle-backup-YYYYMMDDTHHMMSSZ.tar.gz.age
mkdir -p /secure/staging/restore
tar -xzf /secure/staging/restore.tar.gz -C /secure/staging/restore
```

The recipient key is not a password: loss of the corresponding private identity makes the archive unrecoverable. Test key recovery before relying on encrypted backups. This option encrypts the archive at rest; it does not configure off-host storage, immutable retention, key escrow, or production disaster recovery.

For each release:
- Record backup timestamp, application commit, database version, and storage snapshot identifiers.
- Encrypt backups before transfer and restrict access to the recovery role.
- Restore into an isolated environment using the documented recovery procedure.
- Verify database integrity, object availability, administrator access, and a representative FITS preview.
- Record restore duration, errors, and the recovery point achieved.

Do not test restore by overwriting the live production database.

## 7. Incident and rollback readiness

Before public launch, document an incident contact, escalation path, service status page, secret-rotation procedure, and rollback owner. Preserve the previous known-good container digest and database migration compatibility notes. Test rollback in staging before relying on it in production.

## 8. Evidence register

Keep these artifacts for each public release:

| Evidence | Minimum record |
|---|---|
| Deployment | Host/environment, UTC timestamp, commit SHA, image digest |
| Smoke tests | Health, authentication, authorization, sample workflow |
| Scientific sample | JSON report, FITS checksum, preview checksum |
| Monitoring | Uptime check URL and alert test result |
| Backup | Encrypted backup identifier and off-host location |
| Restore | CI restore-drill run plus production restore UTC, restored commit/schema, measured duration |
| Security | Independent reviewer, scope, findings, remediation status |

## Dependency advisory exception

The CI dependency audit currently ignores only `CVE-2026-137940` for Pillow. At the time of this change, the available PyPI release is Pillow 13.0.0 and the advisory affects releases before 13.1.0; no fixed PyPI release is available to install in this environment. The reported crash requires calling Pillow's `ImageMath` integer division/modulo operators on a crafted mode-I image. The repository does not call `PIL.ImageMath`; keep that API out of the application and re-enable the full audit as soon as a fixed Pillow release is published. This is a documented, temporary risk acceptance—not a claim that the advisory is fixed.

## Current limitation

No public deployment, operator-owned infrastructure, monitoring account, off-host backup target, or independent security assessor is provisioned by this repository. These are environment- and owner-dependent tasks; do not mark them complete based only on CI.


## MFA recovery-code handling

- MFA enrollment returns ten random recovery codes once. The application stores only SHA-256 hashes; each code is single-use and is deleted atomically when accepted at sign-in.
- The Control Center displays the codes once after enrollment and offers a copy action. Save them in a trusted password manager or other encrypted secret store; do not commit, email, screenshot, or place them in ordinary notes.
- A signed-in user can replace the set only by supplying a current six-digit TOTP code. Replacing codes invalidates every code from the previous set.
- If all recovery codes are lost and the authenticator is unavailable, use the organisation's verified administrator recovery procedure. Do not bypass MFA or manually insert a session.
- Recovery-code regeneration and MFA enrollment verification are throttled to eight failed attempts per identity/client in 15 minutes. Investigate repeated lockouts before resetting credentials.


## Pillow advisory exception review

The current published Pillow release on 25 December 2026 is 13.0.0. CVE-2026-137940 affects a specific ImageMath integer division/modulo operation; the API currently has no ImageMath source usage. CI ignores only this advisory under the scoped VEX. Recheck after 2 January 2027, upgrade to the patched 13.1.0 release when published, remove the ignore flag, and confirm the dependency audit and container SBOM are clean. Full rationale: [Vulnerability Exceptions and VEX Decisions](VULNERABILITY_EXCEPTIONS.md).
