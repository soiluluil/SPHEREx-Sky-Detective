# Turtle Mapping · SPHEREx Sky Detective

[![CI](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/ci.yml)
[![Live SPHEREx validation](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/live-spherex-validation.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/live-spherex-validation.yml)
[![CodeQL](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/codeql.yml)
[![Secret scan](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/secret-scan.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/secret-scan.yml)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)

An independent astronomy research workbench for exploring public **NASA SPHEREx** observations. Search the NASA/IPAC Infrared Science Archive (IRSA), inspect infrared FITS cutouts, map celestial coordinates, and investigate sources with public astronomical catalogues.

> This is an independent research and exploration project. Candidate detections and derived products require further scientific review; they are not confirmed discoveries. The project is not affiliated with or endorsed by NASA.

## Key capabilities

- Search observations by sky coordinates or object name, with date, detector, wavelength and field-of-view filters.
- Inspect multi-extension FITS data with image stretch, brightness, contrast, zoom, pan and rotation.
- Explore Gaia DR3, AllWISE and SIMBAD catalogue context.
- Run image registration, difference imaging and stacking.
- Extract aperture-based band fluxes, detect sources and generate candidate motion tracklets.
- Compare candidate tracklets with published JPL small-body ephemerides.
- Review observation metadata, processing jobs and derived research products in an interactive workbench.

## Application preview

<table>
  <tr>
    <td width="50%" valign="top">
      <p align="center"><strong>Sky Investigation</strong></p>
      <img src="turtle-mapping-spherex/docs/01-sky-investigation.webp" alt="Sky Investigation workspace" width="100%">
    </td>
    <td width="50%" valign="top">
      <p align="center"><strong>Investigation Canvas</strong></p>
      <img src="turtle-mapping-spherex/docs/02-investigation-canvas-final.webp" alt="Investigation Canvas" width="100%">
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <p align="center"><strong>Control Center</strong></p>
      <img src="turtle-mapping-spherex/docs/03-control-center.webp" alt="Control Center" width="100%">
    </td>
    <td width="50%" valign="top">
      <p align="center"><strong>Dataset Management</strong></p>
      <img src="turtle-mapping-spherex/docs/04-dataset-management.webp" alt="Dataset Management" width="100%">
    </td>
  </tr>
</table>

## Quick start

The application is in `turtle-mapping-spherex/`. Python 3.11 or newer is required.

**Windows (local launcher):**

```powershell
cd turtle-mapping-spherex
.\scripts\start-local.cmd
```

The launcher starts the API and reports the local application URL. Stop it with:

```powershell
.\scripts\stop-local.cmd
```

**Manual Python setup** (from `turtle-mapping-spherex/`):

```powershell
cd apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000. Network access is needed for external astronomy services.

**Docker:**

```powershell
cd turtle-mapping-spherex
Copy-Item .env.example .env
docker compose up --build
```

Production Compose overlays and required secrets are documented in the [Operations Runbook](turtle-mapping-spherex/docs/OPERATIONS_RUNBOOK.md). Do not use example credentials in a public deployment.

## Architecture

The browser client is served by a FastAPI application. Scientific services handle archive retrieval, FITS inspection and processing; catalogue adapters query public astronomy services. PostgreSQL/SQLite provide metadata persistence, Redis/RQ supports background jobs, and optional S3-compatible storage holds private uploads and products.

- [Architecture overview](turtle-mapping-spherex/docs/ARCHITECTURE.md)
- [Architecture diagram](turtle-mapping-spherex/docs/ARCHITECTURE_DIAGRAM.md)
- [Security architecture](turtle-mapping-spherex/docs/SECURITY_ARCHITECTURE.md)

## Scientific scope and limitations

The application is intended for exploration and reproducible analysis, not automated discovery claims. Source detections and tracklets are unverified candidates; catalogue associations are not confirmed identifications. Difference imaging, PSF handling and flux extraction have known limitations and require validation against representative official products. A successful live archive retrieval verifies data access and preview generation only—it does not establish calibration accuracy or scientific validity.

Read the [Scientific Method](turtle-mapping-spherex/docs/SCIENTIFIC_METHOD.md), [Scientific Validation Protocol](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_PROTOCOL.md) and [Reproducible Analysis Guide](turtle-mapping-spherex/docs/REPRODUCIBLE_ANALYSIS.md) before interpreting results.

## Security

The application includes local administrator authentication, MFA, optional OIDC single sign-on, upload validation and optional malware scanning. Review the [Security Architecture](turtle-mapping-spherex/docs/SECURITY_ARCHITECTURE.md) and [Security Threat Model](turtle-mapping-spherex/docs/SECURITY_THREAT_MODEL.md) before deployment.

CI, CodeQL, secret scanning and live-service checks provide automated repository-level evidence; they are not an independent penetration test or production security certification. Never commit credentials, private keys, tokens or `.env` files.

## Tests

From `turtle-mapping-spherex/apps/api/`:

```bash
python -m pytest tests -q
```

Browser end-to-end tests are in `turtle-mapping-spherex/apps/api/e2e/`:

```bash
npm ci
npm test
```

## Documentation

- [Scientific Method](turtle-mapping-spherex/docs/SCIENTIFIC_METHOD.md)
- [Scientific Validation Protocol](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_PROTOCOL.md)
- [Operations Runbook](turtle-mapping-spherex/docs/OPERATIONS_RUNBOOK.md)
- [QA and Accessibility Matrix](turtle-mapping-spherex/docs/APPLICATION_QA_MATRIX.md)
- [Public Showcase Guide](turtle-mapping-spherex/docs/PUBLIC_SHOWCASE_GUIDE.md)
- [Open-source Dependencies and Data Sources](turtle-mapping-spherex/docs/OPEN_SOURCE_DEPENDENCIES.md)

## Data sources

- [NASA/IPAC Infrared Science Archive (IRSA)](https://irsa.ipac.caltech.edu/)
- [Gaia DR3](https://www.cosmos.esa.int/web/gaia/dr3)
- [AllWISE](https://irsa.ipac.caltech.edu/Missions/wise.html)
- [SIMBAD](https://simbad.cds.unistra.fr/)
- [NASA/JPL Small-Body Database](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html)
- [JPL Horizons](https://ssd.jpl.nasa.gov/horizons/)

## License

The original project code is licensed under the [Apache License, Version 2.0](LICENSE). Third-party software and external datasets remain subject to their own licences and terms; see [NOTICE](NOTICE) and the [dependency and data-source register](turtle-mapping-spherex/docs/OPEN_SOURCE_DEPENDENCIES.md).
