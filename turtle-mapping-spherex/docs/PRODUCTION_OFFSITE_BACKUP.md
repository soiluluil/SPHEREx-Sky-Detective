# Production off-site backup

## Status

The repository contains encrypted archive generation, SHA-256 integrity manifests, and isolated restore tests. This runbook adds an off-site uploader for an application host that can reach the production database, data volume, primary object store, and a separate S3-compatible backup bucket.

A successful CI restore drill is not a production backup. Off-site protection is active only after the host environment is configured, a real encrypted archive is uploaded, and a restore from that remote object has been rehearsed.

## Required destination

Use a dedicated private S3-compatible bucket from an operator-approved storage provider, separate from the primary application bucket. Do not connect this public repository to a provider account. Create a narrowly scoped object read/write credential for that bucket; never reuse application storage credentials.

Set these environment variables on the application host using its secret manager (never commit values):

- `BACKUP_S3_ENDPOINT_URL`: the provider's S3-compatible endpoint URL.
- `BACKUP_S3_BUCKET`: dedicated backup bucket.
- `BACKUP_S3_REGION`: provider-required region (for example, `us-east-1`; use the provider's documented value).
- `BACKUP_S3_ACCESS_KEY` and `BACKUP_S3_SECRET_KEY`: destination-only credentials.
- `BACKUP_AGE_RECIPIENT`: age public recipient. Keep the matching private identity offline and separately protected.
- `DATABASE_URL`, `TURTLE_DATA_DIR`, and primary `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` when those resources are used by the application.

The uploader uses S3-compatible path-style addressing. Confirm endpoint, region, TLS, object-size limits, lifecycle/retention, and versioning behaviour with the selected provider before production use. No provider account or credentials are configured by this repository.

## Run

From `turtle-mapping-spherex`:

```bash
python -m pip install "boto3>=1.35,<2" "psycopg[binary]>=3.2,<4"
python scripts/offsite_backup.py --output /var/backups/turtle
```

The uploader refuses plaintext uploads. It invokes the existing backup tool with age encryption, uploads the resulting `.age` archive, and checks the remote object size and SHA-256 metadata, then downloads the uploaded object and compares the actual remote bytes against the local encrypted archive SHA-256. Configure the matching age private identity in a separate recovery location; losing it makes encrypted backups unrecoverable.

## Scheduling and network placement

Run this command from a protected application host or self-hosted runner that has network access to the production PostgreSQL database, local data directory, and primary object store. A generic GitHub-hosted runner usually cannot see private host volumes or private databases.

Schedule daily backups with the host's scheduler or orchestration platform. Keep at least one independent copy and use a bucket lifecycle/retention policy appropriate to the recovery objective. Consider bucket lock/immutability only after selecting a retention period and confirming the operational/legal requirements; immutable retention cannot be casually undone.

## Restore drill

1. Download one encrypted archive from the off-site bucket.
2. Verify the remote object's SHA-256 metadata against a locally calculated digest.
3. Decrypt with the separately held age identity.
4. Verify the archive sidecar checksum and every payload entry in `manifest.json`.
5. Restore PostgreSQL into an isolated database, restore SQLite and uploads into a temporary data directory, and restore objects into a separate bucket.
6. Verify application-level records and sample objects, record elapsed recovery time, and retain the drill report.

## Operational checklist

- [ ] Destination bucket is private and separate from primary storage.
- [ ] Destination credentials are least-privilege and stored outside Git.
- [ ] Encryption recipient is configured; private identity is stored offline.
- [ ] Daily job is scheduled on a host with access to production data.
- [ ] Upload size and SHA-256 metadata verification passes.
- [ ] Alerting exists for missed/failed backups.
- [ ] Retention/lifecycle policy is configured and documented.
- [ ] A remote-object restore drill has passed.
- [ ] Recovery point objective (RPO) and recovery time objective (RTO) are recorded.

Do not mark production off-site backup as operational until the checklist above is evidenced by a real production-host run and remote restore.
