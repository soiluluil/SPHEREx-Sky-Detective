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

The repository includes [Live SPHEREx sample validation](../../.github/workflows/live-spherex-validation.yml). It runs after relevant changes reach `main`, on a monthly schedule, or when manually dispatched. The workflow starts the API on an isolated runner, retrieves the fixed public IRSA tutorial FITS product, validates the returned FITS metadata and PNG preview, and uploads a timestamped JSON report plus API log as a 90-day Actions artifact.

This proves only that the fixed public sample could be retrieved and rendered from the GitHub-hosted runner at that run time. It does not prove the user's deployed host, full product matrix, scientific calibration, or public uptime.

## 4. Live deployment preflight

The operator-triggered [Live deployment preflight workflow](../../.github/workflows/deployment-preflight.yml) accepts the actual public HTTPS origin, OIDC discovery URL and (optionally) the exact issuer. The [Live uptime and OIDC monitor](../../.github/workflows/live-uptime-monitor.yml) repeats the same DNS/TLS/health/header/discovery checks every 15 minutes once the repository variables below are configured. It checks:

- DNS resolution for the deployment hostname.
- HTTPS certificate/hostname validation by the standard TLS client.
- `/api/v1/health` returns HTTP 200 JSON.
- HSTS, CSP, nosniff, COOP, COEP, CORP and no-store response headers are present.
- OIDC discovery returns issuer, authorization, token and JWKS endpoints over HTTPS; an operator-supplied expected issuer must match exactly.

Set repository variables `PUBLIC_BASE_URL` and `OIDC_DISCOVERY_URL`; set `OIDC_EXPECTED_ISSUER` where the provider exposes a stable issuer. The scheduled workflow is skipped until the first two variables are present. Run it only after the owner has deployed a staging environment and configured its real IdP. The workflow does **not** authenticate a user, test the client secret, validate MFA AMR/ACR claims, verify post-login cookie flags, or prove authorization. Those require a staging account and a human-operated login/role test. No production URL or credential is assumed by this repository.

## 5. Post-deployment smoke checks

After deployment:

1. Open the HTTPS site and confirm the certificate is valid.
2. Run the Live deployment preflight workflow and retain its JSON log.
3. Sign in through the configured OIDC provider with a disposable staging administrator and verify MFA enforcement.
4. Verify a non-admin cannot access administrative APIs and a view-only admin cannot edit/publish a known dataset ID.
5. Run the documented SPHEREx sample workflow and save its JSON report:
   ```bash
   cd turtle-mapping-spherex
   python scripts/validate_live_sample.py --base-url https://YOUR_DOMAIN
   ```
6. Confirm the preview is generated from the retrieved FITS response, not a placeholder.
7. Verify upload quarantine, malware scanning, approval, and private-file access boundaries using a non-sensitive test fixture.
8. Verify logs do not contain credentials, session cookies, or private FITS contents.

Keep the report with the deployment commit, UTC test time, environment name, and operator. A PASS means the tested checks succeeded; it does not mean the science is calibrated or independently validated.

## 6. Monitoring and alerting

Configure an external uptime monitor for the HTTPS health endpoint and synthetic checks for search and cutout workflows. Alert on:

- API or worker unavailability.
- Database, Redis, object-storage, or ClamAV health failures.
- Repeated IRSA/catalogue upstream failures.
- Queue backlog and long-running jobs.
- Disk/object-storage capacity and database capacity.
- TLS certificate expiry.
- Repeated authentication failures and unexpected administrator changes.

Retain structured logs with a documented retention period. Avoid logging secrets, cookies, access tokens, private uploads, or sensitive user data. The repository cannot create an account with a third-party monitoring provider or configure DNS for an owner-controlled domain.

## 7. Backup and restore drill

The repository includes `scripts/backup.py`, which backs up PostgreSQL, local SQLite stores, local uploads, and every object in a configured S3-compatible bucket. It writes a SHA-256 manifest for each payload file and a separate SHA-256 checksum for the archive.

The [Backup and restore verification workflow](../../.github/workflows/backup-restore.yml) exercises:
- Plain archive checksum and payload manifest verification.
- PostgreSQL restore into an isolated database, plus SQLite/upload and S3-compatible object restore.
- `age` encryption/decryption round-trip using an ephemeral test identity, confirming the plaintext archive is removed after successful encryption.
- The off-site uploader against a separate isolated RustFS bucket, followed by remote object read-back and decryption.

This proves encryption and upload mechanics against disposable CI infrastructure. It does **not** configure your actual off-site bucket, immutable retention, separate key custody, monitoring, or a production disaster-recovery target. The operator must store the age identity outside the backup system, configure a real off-site destination, and complete a production restore drill before launch.

For a real encrypted backup:

```bash
cd turtle-mapping-spherex
python scripts/backup.py --output /secure/staging/backups --age-recipient age1YOUR_PUBLIC_RECIPIENT
```

Keep the matching identity/private key in a separate secret manager or offline recovery location; never store it beside the backup or in the repository. Verify the checksum before decryption and restore only into an isolated directory. Loss of the private identity makes the archive unrecoverable.

## 8. Incident and rollback readiness

Before public launch, document an incident contact, escalation path, service status page, secret-rotation procedure, and rollback owner. Preserve the previous known-good container digest and database migration compatibility notes. Test rollback in staging before relying on it in production.

## 9. Evidence register

Keep these artifacts for each public release:

| Evidence | Minimum record |
|---|---|
| Deployment | Host/environment, UTC timestamp, commit SHA, image digest |
| Smoke tests | Health, authentication, authorization, sample workflow |
| Scientific sample | JSON report, FITS checksum, preview checksum |
| Monitoring | Uptime check URL and alert test result |
| Backup | Encrypted backup identifier, remote object key, retention policy and key custodian |
| Restore | CI restore-drill run plus production restore UTC, restored commit/schema, measured duration |
| Security | Independent reviewer, scope, findings, remediation status |

## Dependency advisory exception

The dependency audit currently ignores only `CVE-2026-137940` for Pillow. The upstream fix is merged in commit `f1d7ae1`, but the official GitHub advisory still lists no patched release and Pillow 13.1.0 remains unreleased. The application does not call `PIL.ImageMath`; a source regression guard enforces that boundary. This is a temporary code-path risk acceptance, not a claim that the dependency is fixed. Re-evaluate only when a published release is confirmed patched by the advisory, then upgrade, remove the suppression and rerun the full audit. See [Vulnerability Exceptions and VEX Decisions](VULNERABILITY_EXCEPTIONS.md).

## Current limitation

No public deployment, operator-owned infrastructure, monitoring account, real off-site backup target, or independent security assessor is provisioned by this repository. These remain owner- and environment-dependent tasks; do not mark them complete based only on CI.
