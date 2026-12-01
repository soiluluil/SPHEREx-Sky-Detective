# Turtle Mapping · SPHEREx Sky Detective

Turtle Mapping is an independent web workbench for exploring public SPHEREx observations over time. It searches the NASA/IPAC Infrared Science Archive (IRSA), loads FITS image cutouts, and provides source and catalog context. It is a research tool; its outputs are not confirmed discoveries and this project is not endorsed by NASA.

## Start on Windows

From the project root, use the launcher:

```powershell
.\scripts\start-local.cmd
```

The launcher starts the API in the background, waits for its health endpoint, and prints the URL. It tries ports 8000 through 8019 and remembers the selected port. Open the printed URL in a browser. To stop the server:

```powershell
.\scripts\stop-local.cmd
```

To choose a starting port:

```powershell
.\scripts\start-local.cmd -Port 8016
```

The CMD launcher uses a process-only PowerShell execution-policy bypass; it does not change the machine policy. If the launcher reports a missing Python dependency, install the project dependencies as shown below.

## Start with Python

Python 3.11 or newer is required. From the project root:

```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>. Network access is required for the public archive and external astronomy catalogs. Local Python startup uses SQLite and in-process background work when Redis is not configured. Install dependencies again with `python -m pip install -e .` after dependency changes.

## What the workbench does

- Search by sky coordinates or object name. Filter observations by date, detector, wavelength, and field size.
- Load and inspect FITS cutouts with stretch, brightness, contrast, zoom, pan, rotation, metadata, and archive provenance controls. Shareable URLs preserve supported search and frame selections.
- View Gaia DR3, AllWISE, and SIMBAD catalog context projected through the selected FITS WCS. Gaia proper motions are propagated to the observation epoch when available; associations remain candidate matches.
- Run asynchronous difference, same-detector stack, aperture spectrum, source detection, and linear-motion tracklet jobs. Download derived products and review reports when available.
- Compare a candidate tracklet with a named object's published JPL orbit and Horizons ephemeris.
- View an interactive telescope and starfield scene. The app attempts to load Three.js r180 from a pinned CDN module and falls back to its built-in WebGL scene if the module cannot load.

## Scientific behavior and limits

Difference and stack reject incompatible frames. They require celestial WCS, matching detector arrays, sufficiently overlapping wavelength coverage, compatible image units, and usable per-pixel wavelength/quality information. Images are registered to a reference grid; invalid pixels are masked and variance is propagated when supported by the input files. PSF matching uses available ePSF or pixel FWHM information; otherwise the result is marked exploratory.

Spectrum extraction requires at least two distinct wavelength bands and an in-file wavelength map (`CWAVE`/`CBAND`, or supported WCS-WAVE information). Supported surface-brightness units are converted to MJy/sr before aperture/ePSF photometry. The result is measured band flux density with uncertainty where available; it is not an interpolated continuous spectrum.

Source detection reports candidates. Tracklets link detections across at least three distinct epochs using nearest-neighbor motion candidates; they do not classify objects or determine new orbits. The JPL feature compares detections only to a known, named orbit. Its Horizons comparison uses Earth's geocenter because SPHEREx spacecraft-state ephemerides are not supplied. Residuals are screening results, not orbit confirmation.

Gaia, WISE, and SIMBAD positions are catalog context, not confirmed identifications. Catalog epochs, passbands, parallax, radial motion, and instrument astrometry are not fully reconciled. FITS flags are used for masking when supported, but their bit meanings are not all decoded into instrument-specific conditions.

Read [the scientific method](docs/SCIENTIFIC_METHOD.md) for processing details and remaining validation needs.

## Control Center and authentication

The admin interface is at `/superadmin`. For local password login, set `SUPERADMIN_USERNAME` and a unique `SUPERADMIN_PASSWORD` of at least 16 characters in the root `.env` file. MFA enrollment is required by default: after sign-in, an enrollment-only session is allowed until an authenticator is configured and verified.

Organization SSO is available through OIDC. Configure `ADMIN_AUTH_MODE=sso`, the `OIDC_*` settings, `OIDC_MFA_AMR`, and a random `SESSION_SIGNING_KEY` of at least 32 characters. The identity provider must return a verified email and an accepted MFA claim. Only the configured Super Admin address and active invited administrator accounts can sign in. Invitations can be delivered by SMTP when `SMTP_*` is configured; otherwise the activation link is shown in the Control Center.

FITS uploads are validated, checksummed, and held for review. ClamAV can be required with `UPLOAD_REQUIRE_AV=true`; when required but unavailable, uploads are rejected. Approved FITS products appear in public search only when they have usable sky-coordinate metadata. Community uploads remain identified as user-supplied data and are not represented as NASA products.

See [the security architecture](docs/SECURITY_ARCHITECTURE.md) before deploying this application publicly.

## Docker Compose

For the local Compose stack, create `.env` and replace all placeholder credentials:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

The base stack includes the API, PostgreSQL, Redis/RQ, and ClamAV. Compose stores application data and previews in persistent volumes. MinIO-compatible private object storage is an optional profile:

```powershell
docker compose -f docker-compose.yml -f docker-compose.object-storage.yml --profile object-storage up --build
```

For the HTTPS production baseline, use Docker Compose v2.24 or newer. Configure a public DNS name, unique URL-safe database and Redis passwords, MinIO credentials, OIDC provider credentials and callback URL, Super Admin email, and random session signing key in `.env`, then run:

```powershell
docker compose -f docker-compose.yml -f docker-compose.object-storage.yml -f docker-compose.production.yml --profile object-storage up --build
```

The production overlay requires SSO with MFA, ClamAV, and MinIO; authenticates Redis; fails closed on rate-limited requests when Redis is unavailable; removes direct public access to the API port; and terminates HTTPS through Caddy. The OIDC provider, DNS, SMTP, and credentials must be supplied by the operator. This is a single-host deployment baseline, not a managed or independently security-audited production service.

Back up files and the PostgreSQL catalog with `python scripts/backup.py --output <private-backup-directory>` in an environment with `pg_dump`. Arrange encrypted off-host retention and test restoration separately.

## Tests and verification

Run backend tests from `apps/api`:

```powershell
python -m pytest tests -q
```

Run the browser tests from `apps/api/e2e` after installing the test dependencies with `npm ci`:

```powershell
npm test
```

If Playwright's bundled Chromium is unavailable but Chrome is installed, the runner accepts a browser executable path:

```powershell
$env:TURTLE_BROWSER_EXECUTABLE = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
$env:TURTLE_TEST_PORT = '8012'
npm test
```

Latest local check on 2026-12-01: **29 backend tests and 2 browser tests passed**; Bandit reported no findings in the API source. Browser tests use mocked archive/jobs/catalog responses and a fixture image; they verify the main search-to-viewer and detection-to-Gaia flows, not live NASA services or scientific validation on official SPHEREx data. `pip-audit` could not reach its public advisory service because DNS/network access was unavailable, so dependency CVE status is unknown. OIDC/SSO, real provider MFA claims, production deployment, email delivery, storage credentials, and live upstream availability need separate environment-specific checks.

## Service configuration

Public service endpoints can be overridden in `.env` using `IRSA_SIA_ENDPOINT`, `GAIA_TAP_URL`, `IRSA_TAP_URL`, `SIMBAD_TAP_URL`, `CDS_SESAME_URL`, `JPL_SBDB_URL`, and `JPL_HORIZONS_URL`. Requests to these public services require outbound network access. Transient failures are retried and successful archive/catalog results can be cached; external availability is not guaranteed.

See [the architecture](docs/ARCHITECTURE.md), [requirements](docs/REQUIREMENTS.md), [open-source dependencies and services](docs/OPEN_SOURCE_DEPENDENCIES.md), and [implementation roadmap](docs/IMPLEMENTATION_ROADMAP.md) for more detail.

## Data sources and attribution

SPHEREx archive products are queried from [NASA/IPAC IRSA](https://irsa.ipac.caltech.edu/). Context data are provided by [Gaia DR3](https://www.cosmos.esa.int/web/gaia/dr3), [AllWISE](https://irsa.ipac.caltech.edu/Missions/wise.html), [SIMBAD](https://simbad.cds.unistra.fr/), and [CDS Sesame](https://cds.unistra.fr/cgi-bin/Sesame). Known-object orbit checks use [NASA/JPL Small-Body Database](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html) and [JPL Horizons](https://ssd.jpl.nasa.gov/horizons/).
