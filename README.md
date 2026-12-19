# Turtle Mapping · SPHEREx Sky Detective

An independent astronomy workbench for exploring public SPHEREx observations over time. Search the NASA/IPAC Infrared Science Archive (IRSA), inspect FITS image cutouts, and explore astronomical source context using scientific catalogues.

> This is an independent research tool. Its outputs are candidate results, not confirmed discoveries. This project is not endorsed by NASA.

## Quick Start (Windows)

The application files are inside the `turtle-mapping-spherex/` directory.

From the repository root:

```powershell
cd turtle-mapping-spherex
.\scripts\start-local.cmd
```

The launcher starts the API, checks its health endpoint and prints the application URL.

To stop the server:

```powershell
.\scripts\stop-local.cmd
```

To select a starting port:

```powershell
.\scripts\start-local.cmd -Port 8016
```

## Python Setup

Requirements: Python 3.11 or newer.

From `turtle-mapping-spherex/`:

```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 in your browser.

Network access is required for external astronomy services.

## Key Features

- Search astronomical observations using sky coordinates or object names.
- Filter observations by date, detector, wavelength and field size.
- Inspect FITS images with brightness, contrast, zoom, pan and rotation controls.
- Explore Gaia DR3, AllWISE and SIMBAD catalogue context.
- Run image difference and stacking operations.
- Perform aperture spectrum extraction and source detection.
- Generate candidate linear-motion tracklets.
- Compare candidate tracklets with known JPL objects.
- Explore an interactive telescope and starfield visualisation.

## Architecture

The application combines a browser interface, FastAPI backend, scientific processing services and external astronomy data sources.

See [Architecture Documentation](turtle-mapping-spherex/docs/ARCHITECTURE.md).

## Scientific Limitations

This application is designed for research and exploration.

Source detections are candidates, not confirmed astronomical discoveries. Tracklets do not independently determine new orbits. Catalogue associations are not confirmed identifications.

Image processing requires compatible input data, valid WCS information and supported wavelength metadata.

Read the [Scientific Method](turtle-mapping-spherex/docs/SCIENTIFIC_METHOD.md) for technical details and limitations.

## Security and Authentication

The application provides a Control Center at `/superadmin`.

Features include:

- Local administrator authentication.
- MFA enrollment.
- Optional OIDC-based organisation SSO.
- Validated FITS uploads.
- Optional ClamAV scanning.
- Administrator invitation workflows.

Review the [Security Architecture](turtle-mapping-spherex/docs/SECURITY_ARCHITECTURE.md) before public deployment.

Never commit real passwords, API credentials or `.env` files.

## Docker Deployment

From `turtle-mapping-spherex/`:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

For optional object storage:

```powershell
docker compose -f docker-compose.yml -f docker-compose.object-storage.yml --profile object-storage up --build
```

The production configuration requires additional environment-specific setup, including HTTPS, SSO, MFA and storage credentials.

This is a single-host deployment baseline, not an independently security-audited production service.

## Testing

Run backend tests from `turtle-mapping-spherex/`:

```powershell
cd apps/api
python -m pytest tests -q
```

Run browser tests from `turtle-mapping-spherex/` (use a fresh terminal or return to this directory first):

```powershell
cd apps/api/e2e
npm ci
npm test
```

Latest documented local verification (2026-12-01):

- 29 backend tests passed.
- 2 browser tests passed.
- Bandit reported no findings in the API source.

Browser tests use mocked external responses. Live astronomy services and production deployment require separate validation.

## Documentation

- [Architecture](turtle-mapping-spherex/docs/ARCHITECTURE.md)
- [Scientific Method](turtle-mapping-spherex/docs/SCIENTIFIC_METHOD.md)
- [Security Architecture](turtle-mapping-spherex/docs/SECURITY_ARCHITECTURE.md)
- [Implementation Roadmap](turtle-mapping-spherex/docs/IMPLEMENTATION_ROADMAP.md)
- [Open-source Dependencies](turtle-mapping-spherex/docs/OPEN_SOURCE_DEPENDENCIES.md)

## Data Sources

- [NASA/IPAC Infrared Science Archive](https://irsa.ipac.caltech.edu/)
- [Gaia DR3](https://www.cosmos.esa.int/web/gaia/dr3)
- [AllWISE](https://irsa.ipac.caltech.edu/Missions/wise.html)
- [SIMBAD](https://simbad.cds.unistra.fr/)
- [NASA/JPL Small-Body Database](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html)
- [JPL Horizons](https://ssd.jpl.nasa.gov/horizons/)

## License

This project is licensed under the AGPL-3.0 License.
