# SPHEREx Sky Detective

<p align="center">
  <img src="docs/assets/nasa-insignia.svg" alt="NASA insignia" width="76">
  <br><strong>NASA SPACE APPS CHALLENGE · 2026</strong><br>
  <sub>Project: <strong>Turtle Mapping</strong></sub>
</p>

<p align="center"><em>An independent browser-based workbench for exploring public SPHEREx infrared observations.</em></p>

<p align="center">
  <a href="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/live-spherex-validation.yml"><img alt="Live SPHEREx validation" src="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/live-spherex-validation.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/codeql.yml"><img alt="CodeQL" src="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/codeql.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/secret-scan.yml"><img alt="Secret scan" src="https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/secret-scan.yml/badge.svg?branch=main"></a>
  <a href="LICENSE"><img alt="Apache 2.0 License" src="https://img.shields.io/badge/License-Apache%202.0-blue.svg"></a>
</p>

> **Independent project:** This is not an official NASA product, is not affiliated with or endorsed by NASA, and is not a NASA Space Apps submission. NASA insignia is shown only as mission context and does not imply sponsorship. See [NASA Brand Guidelines](https://www.nasa.gov/nasa-brand-center/brand-guidelines/). All detections, associations and tracklets are exploratory candidates—not confirmed discoveries.

## Project overview

The universe emits light across many wavelengths, and infrared observations reveal objects and structures that may be difficult to study in visible light. The NASA SPHEREx mission is designed to survey the sky in near-infrared wavelengths. Working with these observations involves more than opening an image: researchers need to inspect FITS data, understand its metadata, compare observations, locate sources and bring external catalogue information into context.

**SPHEREx Sky Detective** brings these activities together in one browser-based investigation environment. The project combines public archive access, scientific image visualisation, catalogue lookups and experimental analysis tools in a single workflow. Its goal is to make public SPHEREx observations easier to explore, inspect and analyse while supporting transparent, reproducible investigation and clearly distinguishing an interesting candidate from a scientifically validated result.

<table width="100%">
  <tr><td width="100%" valign="middle">
    <table width="100%"><tr>
      <td width="76" align="left" valign="middle"><img src="docs/assets/sohil-profile-circle.png" width="64" height="64" alt="Sohil — project creator"></td>
      <td valign="middle"><strong>Created &amp; Maintained by</strong><br><strong>Sohil</strong><br><sub>Founder &amp; Independent Developer · Turtle Mapping / SPHEREx Sky Detective</sub><br><sub><a href="https://github.com/soiluluil">GitHub</a> · <a href="mailto:33102soil@gmail.com">Email</a> · <a href="https://github.com/soiluluil/SPHEREx-Sky-Detective">Repository</a></sub></td>
    </tr></table>
    <sub>An independent project built to make public SPHEREx observations easier to explore, analyse and investigate through an integrated scientific workbench.</sub>
  </td></tr>
</table>

## From Concept to Open Source Journey

**Turtle Mapping** began as an independent project inspired by the ambition to develop a contribution for the NASA Space Apps Challenge 2026. The idea was larger than the time available: the project could not be brought to a complete, submission-ready state before the challenge deadline, so it was not submitted. The deadline passed, but the work did not stop. Development continued independently, with the original concept gradually taking shape through implementation, testing, refinement and documentation. Over time, that continued effort grew into **SPHEREx Sky Detective**, which is now an open-source project.

This repository reflects that journey honestly. It presents the work that has been built and the checks that have been carried out, while also documenting the areas that still need scientific validation and further improvement. The aim is to share the result openly, make the development process transparent, and give other developers and astronomy enthusiasts a foundation they can inspect, learn from and build upon.

## Capabilities

- **Archive discovery:** Search NASA/IPAC IRSA SPHEREx collections by coordinates or object name; filter by date, detector, wavelength and field of view.
- **FITS workbench:** Inspect multi-extension FITS data, metadata, WCS, image dimensions and display stretch, brightness, contrast, zoom, pan and rotation.
- **Sky and catalogue context:** Explore coordinates, footprints and source positions with Gaia DR3, AllWISE and SIMBAD; compare candidate tracklets with published JPL small-body ephemerides.
- **Image analysis:** Explore image registration, difference imaging, detector-aware stacking, source detection, aperture/ePSF flux measurements and candidate tracklets.
- **Research operations:** Manage datasets, observation metadata, background jobs, derived products, review reports and administrator workflows.
- **Reproducibility:** Preserve job provenance, input/output checksums, parameters and software revision in analysis manifests.

These are investigation tools. Catalogue matches and tracklets are not confirmed identifications, and the JPL comparison checks a named known object rather than solving a new orbit.

## Application preview

<table>
  <tr>
    <td width="50%" valign="top"><strong>Sky Investigation</strong><br><img src="turtle-mapping-spherex/docs/01-sky-investigation.webp" alt="Sky Investigation workspace" width="100%"></td>
    <td width="50%" valign="top"><strong>Investigation Canvas</strong><br><img src="turtle-mapping-spherex/docs/02-investigation-canvas-final.webp" alt="Investigation Canvas" width="100%"></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><strong>Control Center</strong><br><img src="turtle-mapping-spherex/docs/03-control-center.webp" alt="Control Center" width="100%"></td>
    <td width="50%" valign="top"><strong>Dataset Management</strong><br><img src="turtle-mapping-spherex/docs/04-dataset-management.webp" alt="Dataset Management" width="100%"></td>
  </tr>
</table>

Screenshots illustrate the interface; displayed metadata should not be treated as live scientific evidence unless verified against the corresponding archive response and FITS headers.

## Investigation workflow

1. Select a target or sky region by coordinates or object name.
2. Retrieve public archive observations and inspect provenance and metadata.
3. Examine FITS extensions, WCS, quality flags, variance and display settings.
4. Add catalogue context from public astronomy services.
5. Run exploratory image or source-analysis workflows.
6. Review parameters, manifests, outputs and limitations before interpreting results.

## Architecture

The Python **FastAPI** application serves the browser workbench and API. Scientific modules handle archive access, FITS parsing/rendering, image processing, source analysis and derived products.

- **Persistence:** PostgreSQL, with SQLite for local fallback.
- **Background processing:** Redis and RQ; local in-process execution when Redis is not configured.
- **Object storage:** Optional private S3-compatible storage (RustFS in the Compose overlay).
- **Security:** Admin authentication/permissions, TOTP, optional OIDC, upload validation/quarantine and ClamAV scanning.
- **Deployment:** Local development and Docker Compose configurations; production overlay is a single-host baseline, not a deployed public service.

See [Architecture](turtle-mapping-spherex/docs/ARCHITECTURE.md), [Architecture Diagram](turtle-mapping-spherex/docs/ARCHITECTURE_DIAGRAM.md) and [Security Architecture](turtle-mapping-spherex/docs/SECURITY_ARCHITECTURE.md).

## Quick start

**Requirements:** Python 3.11+, Git and outbound network access for archive/catalogue queries. Docker Desktop or Docker Engine is required for Compose.

**Windows local launcher** (from repository root):

```powershell
cd turtle-mapping-spherex
.\scripts\start-local.cmd
```

Stop local services with `.\scripts\stop-local.cmd`.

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

Use unique secrets and never deploy with example credentials. Review the [Operations Runbook](turtle-mapping-spherex/docs/OPERATIONS_RUNBOOK.md) before exposing any deployment.

## Testing and security

Automated workflows cover backend pytest, Bandit and pip-audit; Playwright browser tests; CodeQL; secret scanning; Compose validation; ClamAV clean/infected test uploads; backup/restore checks; live archive/upstream smoke checks; upload-parser fuzzing; SBOM/Trivy inventory; and passive OWASP ZAP baseline scanning.

Run backend tests from `turtle-mapping-spherex/apps/api/`:

```bash
python -m pytest tests -q
```

A passing workflow proves only the checks exercised in that run. Passive ZAP is not a penetration test. The repository has not had an independent penetration test or security certification. Production use still requires real OIDC/MFA configuration, TLS, protected secrets, infrastructure hardening, monitoring, off-site backup retention and restore drills. See the [Threat Model](turtle-mapping-spherex/docs/SECURITY_THREAT_MODEL.md), [Security Review Status](turtle-mapping-spherex/docs/SECURITY_REVIEW_REMAINING.md) and [Operations Runbook](turtle-mapping-spherex/docs/OPERATIONS_RUNBOOK.md).

## Scientific validation and limitations

Live SPHEREx DR1 campaigns have checked FITS structure across all six detectors and compared embedded ePSF tables with official detector calibration files. Separate CALSPEC primary-standard campaigns completed 47 bandpass comparisons across GD153, GD71 and G191B2B. These are valuable automated diagnostics, not scientific certification.

The live DR1 campaign remains **PASS_WITH_REVIEW_FLAGS**. D1–D4 residual/variance flags and detector-dependent flux offsets need qualified review; larger samples, empirical isolated-star PSF residual analysis, full uncertainty/systematic treatment and independent scientific sign-off remain outstanding. The response-weighted bandpass utility is diagnostic-only until the reference-star, response-curve and detector/sub-channel mapping are independently vetted. Candidate detections, catalogue associations and tracklets remain exploratory.

See [Scientific Method](turtle-mapping-spherex/docs/SCIENTIFIC_METHOD.md), [Validation Protocol](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_PROTOCOL.md), [DR1 Campaign Results](turtle-mapping-spherex/docs/SCIENCE_CAMPAIGN_RESULTS_2026-12-25.md), [CALSPEC Results](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_RESULTS_2026-12-25.md) and [Data Quality](turtle-mapping-spherex/docs/SPHEREX_DATA_QUALITY.md).

## Documentation

- **Engineering:** [Architecture](turtle-mapping-spherex/docs/ARCHITECTURE.md) · [QA Matrix](turtle-mapping-spherex/docs/APPLICATION_QA_MATRIX.md) · [Reproducible Analysis](turtle-mapping-spherex/docs/REPRODUCIBLE_ANALYSIS.md)
- **Science:** [Scientific Method](turtle-mapping-spherex/docs/SCIENTIFIC_METHOD.md) · [Validation Protocol](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_PROTOCOL.md) · [Report Template](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_REPORT_TEMPLATE.md) · [Campaign Results](turtle-mapping-spherex/docs/SCIENCE_CAMPAIGN_RESULTS_2026-12-25.md)
- **Security and operations:** [Threat Model](turtle-mapping-spherex/docs/SECURITY_THREAT_MODEL.md) · [Security Review](turtle-mapping-spherex/docs/SECURITY_REVIEW_REMAINING.md) · [Vulnerability Exceptions](turtle-mapping-spherex/docs/VULNERABILITY_EXCEPTIONS.md) · [Operations Runbook](turtle-mapping-spherex/docs/OPERATIONS_RUNBOOK.md) · [Off-site Backup](turtle-mapping-spherex/docs/PRODUCTION_OFFSITE_BACKUP.md)
- **Release:** [Release Guide](RELEASE.md) · [Changelog](CHANGELOG.md)

## Data sources

- [NASA/IPAC Infrared Science Archive (IRSA)](https://irsa.ipac.caltech.edu/) — SPHEREx observation archive access.
- [Gaia Data Release 3](https://www.cosmos.esa.int/web/gaia/dr3) — astrometric and catalogue context.
- [AllWISE](https://irsa.ipac.caltech.edu/Missions/wise.html) — infrared catalogue context.
- [SIMBAD](https://simbad.cds.unistra.fr/) — astronomical object references.
- [NASA/JPL Small-Body Database](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html) — published small-body orbital information.
- [JPL Horizons](https://ssd.jpl.nasa.gov/horizons/) — ephemerides and solar-system object positions.

## Licence and attribution

Original project code is licensed under [Apache License 2.0](LICENSE). Third-party software, services and datasets remain subject to their own terms; see [NOTICE](NOTICE) and the [dependency register](turtle-mapping-spherex/docs/OPEN_SOURCE_DEPENDENCIES.md). SPHEREx Sky Detective and Turtle Mapping are independent project names; links to NASA and other services identify data sources, not sponsorship or endorsement.
