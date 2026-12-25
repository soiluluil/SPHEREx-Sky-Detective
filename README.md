# SPHEREx Sky Detective

<p align="center">
  <img src="docs/assets/nasa-insignia.svg" alt="NASA insignia" width="88">
  <br>
  <strong>NASA SPACE APPS CHALLENGE PROJECT · 2026</strong><br>
  <sub>Project Name: <strong>Turtle Mapping</strong></sub>
</p>

<p align="center"><em>An interactive workbench for exploring the infrared universe through public SPHEREx observations.</em></p>

<p align="center">
  <a href="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/live-spherex-validation.yml"><img alt="Live SPHEREx validation" src="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/live-spherex-validation.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/codeql.yml"><img alt="CodeQL" src="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/codeql.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/secret-scan.yml"><img alt="Secret scan" src="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/secret-scan.yml/badge.svg?branch=main"></a>
  <a href="LICENSE"><img alt="Apache 2.0 License" src="https://img.shields.io/badge/License-Apache%202.0-blue.svg"></a>
</p>

> **Independent project:** This is an independently developed research workbench that uses publicly available astronomy data and services. It is not an official NASA product, is not affiliated with NASA, and is not endorsed by NASA. The insignia is shown only as mission context; it does not indicate sponsorship or partnership. Use of NASA insignia is subject to NASA's [Brand Guidelines](https://www.nasa.gov/nasa-brand-center/brand-guidelines/). Candidate detections and derived measurements are exploratory—not confirmed discoveries.

## Project overview

The NASA SPHEREx mission surveys the sky in near-infrared wavelengths. Working with its observations requires more than viewing an image: researchers need to inspect multi-extension FITS data, interpret metadata and WCS, compare observations, identify candidate sources and bring external catalogue information into context.

**SPHEREx Sky Detective** brings these tasks into one browser-based investigation environment. The project combines public archive access, scientific image visualisation, catalogue lookups and experimental analysis workflows. Its purpose is to make the path from an observation to a traceable research lead easier to inspect and reproduce—while keeping scientific limitations explicit.

<table width="100%">
  <tr><td width="100%" valign="middle">
    <table width="100%"><tr>
      <td width="88" align="center" valign="middle"><img src="docs/assets/sohil-profile.png" width="76" height="76" alt="Sohil"></td>
      <td valign="middle"><strong>Created &amp; Maintained by</strong><br><strong>Sohil</strong><br><sub>Founder &amp; Independent Developer · Turtle Mapping / SPHEREx Sky Detective</sub><br><sub><a href="https://github.com/soiluluil">GitHub</a> · <a href="mailto:33102soil@gmail.com">Email</a> · <a href="https://github.com/soiluluil/SPHEREx-Sky-Detective">Repository</a></sub></td>
    </tr></table>
    <sub>An independent project built to make public SPHEREx observations easier to explore, analyse and investigate through an integrated scientific workbench.</sub>
  </td></tr>
</table>

## From Concept to Open Source Journey

**Turtle Mapping** began as an independent project inspired by the ambition to develop a contribution for the NASA Space Apps Challenge 2026. The idea was larger than the time available: the project could not be brought to a complete, submission-ready state before the challenge deadline, so it was not submitted. The deadline passed, but the work did not stop. Development continued independently, with the original concept gradually taking shape through implementation, testing, refinement and documentation. Over time, that continued effort grew into **SPHEREx Sky Detective**, which is now released as an open-source project.

This repository reflects that journey honestly. It presents the work that has been built and the checks that have been carried out, while also documenting the areas that still need scientific validation and further improvement. The aim is to share the result openly, make the development process transparent, and give other developers and astronomy enthusiasts a foundation they can inspect, learn from and build upon.

## Core capabilities

- **Observation discovery:** Search the NASA/IPAC Infrared Science Archive (IRSA) by coordinates or object name; filter by date, detector, wavelength and field of view.
- **FITS investigation:** Inspect multi-extension FITS products, metadata, image information and display controls for stretch, brightness, contrast, zoom, pan and rotation.
- **Sky context:** Explore celestial coordinates, observation footprints and source positions; compare targets with Gaia DR3, AllWISE and SIMBAD.
- **Image analysis:** Explore image registration, difference imaging and stacking to compare observations and highlight changes.
- **Candidate analysis:** Run source detection and aperture-based band-flux workflows; inspect possible motion tracklets and compare them with published JPL small-body ephemerides. These are investigation leads, not confirmed identifications.
- **Research management:** Review datasets, observation metadata, processing jobs and derived products in the workbench and control centre.

## Application preview

<table>
  <tr>
    <td width="50%" valign="top"><p align="center"><strong>Sky Investigation</strong></p><img src="turtle-mapping-spherex/docs/01-sky-investigation.webp" alt="Sky Investigation workspace" width="100%"><p align="center"><sub>Explore observations and sky targets.</sub></p></td>
    <td width="50%" valign="top"><p align="center"><strong>Investigation Canvas</strong></p><img src="turtle-mapping-spherex/docs/02-investigation-canvas-final.webp" alt="Investigation Canvas" width="100%"><p align="center"><sub>Bring image inspection and analysis together.</sub></p></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><p align="center"><strong>Control Center</strong></p><img src="turtle-mapping-spherex/docs/03-control-center.webp" alt="Control Center" width="100%"><p align="center"><sub>Review application activity and status.</sub></p></td>
    <td width="50%" valign="top"><p align="center"><strong>Dataset Management</strong></p><img src="turtle-mapping-spherex/docs/04-dataset-management.webp" alt="Dataset Management" width="100%"><p align="center"><sub>Organise datasets and research products.</sub></p></td>
  </tr>
</table>

## Investigation workflow

1. Select a target or region by celestial coordinates or object name.
2. Retrieve public archive observations and review their metadata and provenance.
3. Inspect FITS extensions, image properties and display settings.
4. Add catalogue context from public astronomy services.
5. Run exploratory analysis such as image comparison, source detection, aperture measurements or candidate-tracklet generation.
6. Review inputs, parameters, outputs and limitations before drawing conclusions.

The workbench supports investigation; it does not replace expert review or mission-provided calibration and analysis pipelines.

## Technology and architecture

The browser interface is served by a Python **FastAPI** application. Scientific services handle archive retrieval, FITS parsing, image processing, source analysis and derived products. Catalogue adapters connect to Gaia DR3, AllWISE and SIMBAD.

- **Persistence:** PostgreSQL and SQLite for application metadata and local workflows.
- **Background jobs:** Redis and RQ for queued and longer-running tasks.
- **Object storage:** Optional S3-compatible storage for private uploads and generated products.
- **Deployment:** Local development and Docker Compose configurations.

See the [Architecture Overview](turtle-mapping-spherex/docs/ARCHITECTURE.md) and [Architecture Diagram](turtle-mapping-spherex/docs/ARCHITECTURE_DIAGRAM.md).

## Getting started

**Requirements:** Python 3.11+, Git and network access for archive/catalogue queries. Docker Desktop or Docker Engine is required for container deployment.

**Windows local launcher** (from the repository root):

```powershell
cd turtle-mapping-spherex
.\scripts\start-local.cmd
```

Stop local services with `.scripts\stop-local.cmd`.

**Manual API setup:**

```powershell
cd turtle-mapping-spherex/apps/api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

**Docker Compose:**

```powershell
cd turtle-mapping-spherex
Copy-Item .env.example .env
docker compose up --build
```

Configure unique deployment secrets; never use example credentials in a public deployment. Review the [Operations Runbook](turtle-mapping-spherex/docs/OPERATIONS_RUNBOOK.md) before production deployment.

## Testing and engineering quality

Automated repository checks cover:

- **Backend:** pytest suite, Bandit static checks and pip-audit dependency review.
- **Browser:** Playwright end-to-end workflows, including desktop and mobile-sized layouts.
- **Code and secrets:** CodeQL for Python and JavaScript/TypeScript; Gitleaks for repository-history secret detection.
- **Containers:** Docker Compose configuration validation and production-style startup checks.
- **Security integrations:** ClamAV daemon integration using a harmless test signature; passive OWASP ZAP baseline scanning.
- **Recovery:** Backup integrity and isolated restore checks for database, local files and S3-compatible object storage.
- **Upstream data:** Live connectivity checks and retrieval/rendering of selected SPHEREx sample products.

Run backend tests from `turtle-mapping-spherex/apps/api/`:

```bash
python -m pytest tests -q
```

Browser tests are in `turtle-mapping-spherex/apps/api/e2e/`. Workflow badges link to their GitHub Actions definitions. Passing CI proves only the checks and fixtures exercised in that run; it is not a certification of every feature or deployment.

## Security

Implemented safeguards include administrator authentication and permission checks, login throttling, MFA and optional OIDC when configured, input/upload validation, optional ClamAV scanning, private upload storage, Redis-backed rate limiting, protected cookies and security headers. Supported container configurations include non-root execution and read-only root filesystems.

**Deployment boundary:** A passive ZAP baseline and automated CI are not a full penetration test. The project has not been independently penetration-tested or security-certified. Production use still requires a real OIDC provider and MFA claims, TLS, protected secrets, infrastructure hardening, monitoring, backup retention and restore drills. Review the [Security Architecture](turtle-mapping-spherex/docs/SECURITY_ARCHITECTURE.md), [Security Threat Model](turtle-mapping-spherex/docs/SECURITY_THREAT_MODEL.md) and [Operations Runbook](turtle-mapping-spherex/docs/OPERATIONS_RUNBOOK.md). Never commit credentials, tokens, private keys or real `.env` files.

## Scientific validation and limitations

The current live DR1 campaign retrieved **18 official cutouts across all six detectors**. Automated structural checks passed for all six detectors; 18/18 embedded ePSF tables matched the separately published official DR1 calibration-zone files; 17/18 source fits returned positive flux/uncertainty, with one fit flagged degenerate. Thirteen catalogue comparisons were completed over the available wavelength overlap.

The campaign status is **PASS_WITH_REVIEW_FLAGS**, not scientific certification. The catalogue comparison uses effective-wavelength interpolation rather than bandpass-integrated calibration. Empirical isolated-star PSF residual analysis, broader target/field coverage, additional variance/flag interpretation controls and independent reviewer approval remain outstanding. Candidate detections, catalogue associations and tracklets are not confirmed discoveries. A successful archive request proves data retrieval/rendering, not photometric calibration, astrometric accuracy or scientific validity.

Read the [Scientific Method](turtle-mapping-spherex/docs/SCIENTIFIC_METHOD.md), [Scientific Validation Protocol](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_PROTOCOL.md), [Campaign Results](turtle-mapping-spherex/docs/SCIENCE_CAMPAIGN_RESULTS_2026-12-25.md) and [Reproducible Analysis Guide](turtle-mapping-spherex/docs/REPRODUCIBLE_ANALYSIS.md).

## Documentation

- [Architecture Overview](turtle-mapping-spherex/docs/ARCHITECTURE.md) · [Architecture Diagram](turtle-mapping-spherex/docs/ARCHITECTURE_DIAGRAM.md)
- [Scientific Method](turtle-mapping-spherex/docs/SCIENTIFIC_METHOD.md) · [Validation Protocol](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_PROTOCOL.md) · [Campaign Results](turtle-mapping-spherex/docs/SCIENCE_CAMPAIGN_RESULTS_2026-12-25.md)
- [Reproducible Analysis](turtle-mapping-spherex/docs/REPRODUCIBLE_ANALYSIS.md) · [QA and Accessibility Matrix](turtle-mapping-spherex/docs/APPLICATION_QA_MATRIX.md)
- [Security Architecture](turtle-mapping-spherex/docs/SECURITY_ARCHITECTURE.md) · [Security Threat Model](turtle-mapping-spherex/docs/SECURITY_THREAT_MODEL.md)
- [Operations Runbook](turtle-mapping-spherex/docs/OPERATIONS_RUNBOOK.md) · [Public Showcase Guide](turtle-mapping-spherex/docs/PUBLIC_SHOWCASE_GUIDE.md) · [Dependencies and Data Sources](turtle-mapping-spherex/docs/OPEN_SOURCE_DEPENDENCIES.md)
- [Release Guide](RELEASE.md) · [Changelog](CHANGELOG.md)

## Data sources

[IRSA](https://irsa.ipac.caltech.edu/) (SPHEREx archive) · [Gaia DR3](https://www.cosmos.esa.int/web/gaia/dr3) · [AllWISE](https://irsa.ipac.caltech.edu/Missions/wise.html) · [SIMBAD](https://simbad.cds.unistra.fr/) · [JPL Small-Body Database](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html) · [JPL Horizons](https://ssd.jpl.nasa.gov/horizons/).

## Project identity, attribution and licence

**SPHEREx Sky Detective** is the application name; **Turtle Mapping** is the project name. The project independently explores publicly available SPHEREx observations and links to NASA and other astronomy services as data sources. Those references do not imply NASA sponsorship, partnership or endorsement. NASA insignia use is subject to the [NASA Brand Guidelines](https://www.nasa.gov/nasa-brand-center/brand-guidelines/).

Original project code is licensed under the [Apache License 2.0](LICENSE). Third-party software, services and datasets remain subject to their own terms; see [NOTICE](NOTICE) and the [dependency register](turtle-mapping-spherex/docs/OPEN_SOURCE_DEPENDENCIES.md).
