# Architecture

FastAPI serves the static client and versioned API. `archive.py` isolates SIA2; `catalogs.py` proxies bounded CDS Sesame, ESA Gaia TAP, IRSA AllWISE TAP, SIMBAD TAP, and JPL SBDB/Horizons requests. Archive/catalog services retry transient failures and keep bounded in-memory result caches, including stale fallbacks. `science.py` performs FITS inspection/rendering and upload cutouts. `advanced_science.py` provides guarded WCS registration, difference/stack, calibrated band-flux extraction, source detection, and candidate tracklets. `jobs.py` records task state, manages private inputs/products, and creates review PDFs.

```text
Browser → FastAPI → IRSA / CDS / ESA
              ├→ PostgreSQL (catalog, admin identities, uploads, sessions, audit, and jobs) / SQLite fallback
              ├→ Redis/RQ → science worker → shared private product volume
              ├→ private S3-compatible object storage (MinIO in the production Compose overlay)
              ├→ ClamAV (required by Compose deployment)
              └→ OIDC provider (optional SSO) or local TOTP-enforced admin login
```

Local runs use SQLite for persistence and in-process background work when Redis is not configured. Base Compose uses PostgreSQL, Redis/RQ, ClamAV, and shared persistent volumes. The production overlays add Redis authentication, MinIO, OIDC/MFA requirements, and HTTPS through Caddy. The administration/job adapters use PostgreSQL when `DATABASE_URL` is set. The production Compose profile is still a single-host baseline and needs independent operational/security review before public deployment.

## API contracts

- `GET /api/v1/search` accepts center, field radius, date range, wavelength bounds, detector, and frame cap. It returns archive and eligible published FITS rows plus provenance.
- `POST /api/v1/cutouts` retrieves up to six bounded FITS cutouts and returns metadata plus preview URLs.
- `GET /api/v1/resolve` resolves a catalog name to ICRS coordinates.
- `GET /api/v1/catalog/{gaia|wise|simbad}` returns capped contextual cone-search rows.
- `POST /api/v1/orbits/known-body-check` compares a candidate tracklet with a named published JPL small-body orbit and reports per-epoch residuals. It does not fit a new orbit.
- `POST /api/v1/jobs/{difference|stack|spectrum|detect|tracklets}` accepts selected observation IDs and records a queued job. `GET /api/v1/jobs/{id}` polls status.
- Derived artifacts are returned through random-name FITS, PNG, CSV, and PDF endpoints.
- `/api/v1/admin/*` enforces authentication and permissions per request.

## Storage

Search/admin/job records use PostgreSQL when `DATABASE_URL` is set, with a SQLite local fallback. FITS arrays are kept outside relational rows. Admin uploads use a private filesystem by default or S3-compatible object storage when configured. Science task inputs/products use the shared cache volume; a multi-host deployment needs shared object storage, distributed session handling, and reviewed database migrations/backup policies.
