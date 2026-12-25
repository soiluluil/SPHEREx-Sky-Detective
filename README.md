# SPHEREx Sky Detective

<p align="center">
  <strong>NASA SPACE APPS CHALLENGE PROJECT · 2026</strong><br>
  <sub>Project Name: <strong>Turtle Mapping</strong></sub>
</p>

<p align="center">
  <em>An interactive workbench for exploring the infrared universe through public SPHEREx observations.</em>
</p>

<p align="center">
  <a href="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/live-spherex-validation.yml"><img alt="Live SPHEREx validation" src="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/live-spherex-validation.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/codeql.yml"><img alt="CodeQL" src="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/codeql.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/secret-scan.yml"><img alt="Secret scan" src="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/secret-scan.yml/badge.svg?branch=main"></a>
  <a href="LICENSE"><img alt="Apache 2.0 License" src="https://img.shields.io/badge/License-Apache%202.0-blue.svg"></a>
</p>

> **Independent project notice:** SPHEREx Sky Detective is an independently developed research and exploration workbench. It uses publicly available astronomy data and services. It is not an official NASA product, is not affiliated with NASA, and is not endorsed by NASA. Candidate detections and derived measurements are exploratory results—not confirmed discoveries.

## About the project

The universe emits light across many wavelengths, and infrared observations reveal objects and structures that may be difficult to study in visible light. The NASA SPHEREx mission is designed to survey the sky in near-infrared wavelengths. Working with these observations involves more than opening an image: researchers need to inspect FITS data, understand its metadata, compare observations, locate sources and bring external catalogue information into context.

**SPHEREx Sky Detective** brings these activities together in one browser-based investigation environment. The project—submitted under the name **Turtle Mapping**—is designed to make public SPHEREx observations easier to explore, inspect and analyse. It combines archive access, scientific image visualisation, catalogue lookups and experimental analysis tools in a single workflow.

The goal is to support transparent, reproducible investigation while clearly distinguishing an interesting candidate from a scientifically validated result.

## What you can do

- **Find observations:** Search the NASA/IPAC Infrared Science Archive (IRSA) using sky coordinates or an object name. Narrow results with observation date, detector, wavelength and field-of-view filters.
- **Inspect FITS data:** Open multi-extension FITS products, review image information and explore the data using image stretch, brightness and contrast controls, zoom, pan and rotation.
- **Investigate the sky:** Work with celestial coordinates and inspect observation footprints and source positions in the investigation workspace.
- **Add catalogue context:** Compare targets with public catalogue information from Gaia DR3, AllWISE and SIMBAD.
- **Process image sets:** Explore image registration, difference imaging and stacking workflows to compare observations and highlight changes.
- **Examine candidate sources:** Run source-detection and aperture-based band-flux workflows, then inspect possible motion tracklets across observations.
- **Compare small-body candidates:** Compare candidate tracklets with published JPL small-body ephemerides. A match is a lead for further investigation, not proof of identity.
- **Manage research work:** Review observation metadata, processing jobs, datasets and derived products through the workbench and its control centre.

## Application preview

<table>
  <tr>
    <td width="50%" valign="top">
      <p align="center"><strong>Sky Investigation</strong></p>
      <img src="turtle-mapping-spherex/docs/01-sky-investigation.webp" alt="Sky Investigation workspace" width="100%">
      <p align="center"><sub>Explore observations and targets in the sky workspace.</sub></p>
    </td>
    <td width="50%" valign="top">
      <p align="center"><strong>Investigation Canvas</strong></p>
      <img src="turtle-mapping-spherex/docs/02-investigation-canvas-final.webp" alt="Investigation Canvas" width="100%">
      <p align="center"><sub>Bring image inspection and investigation tools together.</sub></p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <p align="center"><strong>Control Center</strong></p>
      <img src="turtle-mapping-spherex/docs/03-control-center.webp" alt="Control Center" width="100%">
      <p align="center"><sub>Monitor application activity and operational status.</sub></p>
    </td>
    <td width="50%" valign="top">
      <p align="center"><strong>Dataset Management</strong></p>
      <img src="turtle-mapping-spherex/docs/04-dataset-management.webp" alt="Dataset Management" width="100%">
      <p align="center"><sub>Organise datasets and review research products.</sub></p>
    </td>
  </tr>
</table>

## How an investigation works

1. **Select a target or region** using celestial coordinates or an object name.
2. **Retrieve available observations** from the public archive and review their observation metadata.
3. **Inspect the FITS products** and select the relevant image extensions and display settings.
4. **Add external context** by checking catalogue sources and related object information.
5. **Run exploratory analysis** such as image comparison, source detection, aperture measurements or candidate tracklet generation.
6. **Review and document the result** with its inputs, processing context and known limitations before drawing scientific conclusions.

This workflow is intended to make the path from archive data to an inspectable research lead easier to follow. It does not replace expert review or mission-provided calibration and analysis pipelines.

## Technology and architecture

The application is organised around a browser client and a Python **FastAPI** service. The API coordinates archive access, FITS inspection, scientific processing and catalogue adapters.

- **Application layer:** Browser-based investigation interface served by FastAPI.
- **Scientific services:** Archive retrieval, FITS parsing and visualisation, image processing, source analysis and derived-product workflows.
- **Catalogue integrations:** Adapters for public astronomy services, including Gaia DR3, AllWISE and SIMBAD.
- **Persistence:** PostgreSQL and SQLite support application metadata and local workflows.
- **Background processing:** Redis and RQ support queued jobs and longer-running tasks.
- **Object storage:** Optional S3-compatible storage is available for private uploads and generated products.
- **Deployment:** Local development and Docker Compose configurations support different operating environments.

For component relationships and implementation details, see the [Architecture Overview](turtle-mapping-spherex/docs/ARCHITECTURE.md) and [Architecture Diagram](turtle-mapping-spherex/docs/ARCHITECTURE_DIAGRAM.md).

## Getting started

### Requirements

- Python 3.11 or newer
- Git
- Network access for archive and external catalogue queries
- Docker Desktop / Docker Engine for the container-based setup

### Windows quick start

The local launcher is provided in the application directory:

```powershell
cd turtle-mapping-spherex
.\\scripts\\start-local.cmd
```

The launcher starts the API and reports the local application URL. To stop the local services:

```powershell
.\\scripts\\stop-local.cmd
```

### Manual Python setup

From the repository root:

```powershell
cd turtle-mapping-spherex/apps/api
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -e ".[dev]"
python -m uvicorn app.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). External archive and catalogue features require network connectivity.

### Docker Compose

From the application directory:

```powershell
cd turtle-mapping-spherex
Copy-Item .env.example .env
docker compose up --build
```

Review the [Operations Runbook](turtle-mapping-spherex/docs/OPERATIONS_RUNBOOK.md) before using production Compose overlays. Configure real secrets and deployment-specific settings; never use example credentials in a public deployment.

## Testing and quality checks

The repository uses automated checks to exercise application behaviour and reduce avoidable regressions. The main checks include:

- **Backend tests:** Python test suite executed with pytest.
- **Browser end-to-end tests:** Playwright-based tests exercise key user flows in a real browser, including desktop and mobile-sized layouts.
- **Code analysis:** CodeQL analyses the Python and JavaScript/TypeScript code.
- **Python security checks:** Bandit performs static security checks and pip-audit checks installed Python dependencies for known advisories.
- **Secret detection:** Gitleaks scans repository history for accidentally committed secrets.
- **Container configuration:** Compose configurations are validated across supported deployment overlays.
- **Malware-scanning integration:** The ClamAV integration workflow checks the scanning path using a test fixture.
- **Backup and restore:** Automated checks exercise backup creation and restoration for supported database and object-storage components.
- **Live upstream checks:** Dedicated workflows test connectivity to selected external astronomy services and retrieve SPHEREx sample data.

Run the backend tests locally from `turtle-mapping-spherex/apps/api/`:

```bash
python -m pytest tests -q
```

Browser end-to-end tests are located in `turtle-mapping-spherex/apps/api/e2e/`. Their workflow installs the browser test dependencies and runs the Playwright suite.

The badges above link to the corresponding GitHub Actions workflows. A passing automated check is evidence for the scope of that check at the time it ran; it does not mean every feature, dataset or deployment configuration has been independently certified.

## Security

Security is treated as an ongoing engineering responsibility rather than a one-time checklist. The application and repository include controls such as:

- Local administrator authentication, permission checks and login throttling.
- Multi-factor authentication (MFA) and optional OIDC single sign-on, where configured.
- Input and upload validation, with optional malware scanning through ClamAV.
- Security-focused HTTP settings, including cookie protections and response security headers.
- Private storage paths for uploads and generated products, with optional S3-compatible storage.
- Redis-backed rate limiting for supported request paths.
- Container hardening measures such as non-root execution and read-only filesystem configurations where supported.
- Automated code analysis, dependency auditing and secret scanning in CI.

**Security limitations:** CI checks and a passive OWASP ZAP baseline are useful safeguards, but they are not a full penetration test. The project has not been independently penetration-tested or security-certified. Production security also depends on correct identity-provider configuration, TLS, secret management, infrastructure hardening, monitoring, backup retention and regular restore drills. Review the [Security Architecture](turtle-mapping-spherex/docs/SECURITY_ARCHITECTURE.md), [Security Threat Model](turtle-mapping-spherex/docs/SECURITY_THREAT_MODEL.md) and [Operations Runbook](turtle-mapping-spherex/docs/OPERATIONS_RUNBOOK.md) before deployment.

Never commit passwords, API tokens, private keys, production credentials or real `.env` files.

## Scientific scope, validation and limitations

This project is an exploratory research tool. Its outputs must be interpreted with care:

- Source detections and generated motion tracklets are **candidates**, not confirmed astronomical objects.
- Catalogue proximity or a possible ephemeris match is not, by itself, a confirmed source identification.
- Difference imaging, PSF handling and aperture-based flux extraction have limitations and require further validation against representative official products and appropriate calibration procedures.
- A successful archive request confirms that data could be retrieved and displayed; it does not establish photometric calibration, astrometric accuracy or scientific validity.
- Automated validation results may contain review flags. They should be read alongside the relevant protocol and evidence rather than treated as a blanket science approval.

For the methodology, validation criteria and reproducible workflows, consult the [Scientific Method](turtle-mapping-spherex/docs/SCIENTIFIC_METHOD.md), [Scientific Validation Protocol](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_PROTOCOL.md) and [Reproducible Analysis Guide](turtle-mapping-spherex/docs/REPRODUCIBLE_ANALYSIS.md).

## Documentation

- [Architecture Overview](turtle-mapping-spherex/docs/ARCHITECTURE.md)
- [Architecture Diagram](turtle-mapping-spherex/docs/ARCHITECTURE_DIAGRAM.md)
- [Scientific Method](turtle-mapping-spherex/docs/SCIENTIFIC_METHOD.md)
- [Scientific Validation Protocol](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_PROTOCOL.md)
- [Reproducible Analysis Guide](turtle-mapping-spherex/docs/REPRODUCIBLE_ANALYSIS.md)
- [Operations Runbook](turtle-mapping-spherex/docs/OPERATIONS_RUNBOOK.md)
- [Security Architecture](turtle-mapping-spherex/docs/SECURITY_ARCHITECTURE.md)
- [Security Threat Model](turtle-mapping-spherex/docs/SECURITY_THREAT_MODEL.md)
- [QA and Accessibility Matrix](turtle-mapping-spherex/docs/APPLICATION_QA_MATRIX.md)
- [Public Showcase Guide](turtle-mapping-spherex/docs/PUBLIC_SHOWCASE_GUIDE.md)
- [Open-source Dependencies and Data Sources](turtle-mapping-spherex/docs/OPEN_SOURCE_DEPENDENCIES.md)

## Data sources

- [NASA/IPAC Infrared Science Archive (IRSA)](https://irsa.ipac.caltech.edu/) — SPHEREx observation archive access.
- [Gaia Data Release 3](https://www.cosmos.esa.int/web/gaia/dr3) — astrometric and catalogue context.
- [AllWISE](https://irsa.ipac.caltech.edu/Missions/wise.html) — infrared catalogue context.
- [SIMBAD](https://simbad.cds.unistra.fr/) — astronomical object references.
- [NASA/JPL Small-Body Database](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html) — small-body orbital information.
- [JPL Horizons](https://ssd.jpl.nasa.gov/horizons/) — ephemerides and solar-system object positions.

## Project identity and attribution

**SPHEREx Sky Detective** is the application name. **Turtle Mapping** is the project name used for this work. The project explores publicly available SPHEREx observations and links to NASA and other public astronomy services as data sources; those references do not imply NASA sponsorship, partnership or endorsement.

The NASA Insignia is intentionally not reproduced as a project logo here. NASA's current brand guidance restricts third-party use of its insignia and warns against uses that imply endorsement. See the [NASA Brand Guidelines](https://www.nasa.gov/nasa-brand-center/brand-guidelines/) for the official policy.

## License

The original project code is licensed under the [Apache License, Version 2.0](LICENSE). Third-party software, catalogue services and external datasets remain subject to their own licences and terms. See [NOTICE](NOTICE) and the [dependency and data-source register](turtle-mapping-spherex/docs/OPEN_SOURCE_DEPENDENCIES.md).
