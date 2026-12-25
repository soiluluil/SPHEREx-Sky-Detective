# Turtle Mapping · SPHEREx Sky Detective

[![CI](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/ci.yml)
[![Live SPHEREx validation](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/live-spherex-validation.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/live-spherex-validation.yml)
[![Backup restore verification](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/backup-restore.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/backup-restore.yml)
[![CodeQL](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/codeql.yml)
[![OWASP ZAP baseline](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/security-dast.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/security-dast.yml)\n[![Secret scan](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/secret-scan.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/secret-scan.yml)


An independent astronomy workbench for exploring public SPHEREx observations over time. Search the NASA/IPAC Infrared Science Archive (IRSA), inspect FITS image cutouts, and explore astronomical source context using scientific catalogues.

> I built this as an independent project to explore publicly available SPHEREx data. The results are research candidates for further checking, not confirmed discoveries. The project is not affiliated with or endorsed by NASA.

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
- Explore an interactive telescope and starfield visualisation.\n- Validate FITS product structure in batches and record reproducible input/output manifests with checksums and processing parameters.\n- Run encrypted backup and restore verification, including SHA-256 checks and decrypt/read-back validation.

## Application Preview

The four screenshots below provide a compact overview of the main SPHEREx Sky Detective workflows.

<table>
  <tr>
    <td width="50%" valign="top">
      <p align="center"><strong>1. Sky Investigation</strong></p>
      <img src="turtle-mapping-spherex/docs/01-sky-investigation.webp" alt="Sky Investigation" width="100%">
    </td>
    <td width="50%" valign="top">
      <p align="center"><strong>2. Investigation Canvas</strong></p>
      <img src="turtle-mapping-spherex/docs/02-investigation-canvas-final.webp" alt="Investigation Canvas" width="100%">
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <p align="center"><strong>3. Control Center</strong></p>
      <img src="turtle-mapping-spherex/docs/03-control-center.webp" alt="Control Center" width="100%">
    </td>
    <td width="50%" valign="top">
      <p align="center"><strong>4. Dataset Management</strong></p>
      <img src="turtle-mapping-spherex/docs/04-dataset-management.webp" alt="Dataset Management" width="100%">
    </td>
  </tr>
</table>

> These screenshots show the application as it looks today. Any sample labels or observation details shown in the interface are for demonstration; check the live archive response and FITS headers before treating them as real measurements.

## Latest Scientific Evidence

The [2026-12-25 live DR1 campaign report](turtle-mapping-spherex/docs/SCIENCE_CAMPAIGN_RESULTS_2026-12-25.md) records 18 official IRSA DR1 cutouts (three each for D1–D6), six-detector FITS structural checks, 18 exact embedded-ePSF versus official calibration comparisons, 17 positive ePSF source fits, and 13 2MASS/AllWISE catalogue SED consistency diagnostics.

- [Live campaign workflow #51781781119](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781781119)
- [Raw FITS and machine-readable report artifact](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781781119/artifacts/17847407152)

These results are scoped to one target and DR1. Catalogue interpolation is not bandpass-integrated calibration; one D6 fit was degenerate; D1 had no reference wavelength overlap; one D6 point overlapped W2. Independent scientific review and empirical stellar PSF residual analysis remain pending. Do not interpret the campaign as scientific certification.

## Architecture

The application combines a browser interface, FastAPI backend, scientific processing services and external astronomy data sources.

- [Architecture documentation](turtle-mapping-spherex/docs/ARCHITECTURE.md)
- [System architecture diagram](turtle-mapping-spherex/docs/ARCHITECTURE_DIAGRAM.md)

See the diagram for the major components, data-service boundaries, processing queue, storage and authentication flow.

## Scientific Limitations

This application is designed for research and exploration.

Source detections are candidates, not confirmed astronomical discoveries. Tracklets do not independently determine new orbits. Catalogue associations are not confirmed identifications.

Image processing requires compatible input data, valid WCS information and supported wavelength metadata.

Read the [Scientific Method](turtle-mapping-spherex/docs/SCIENTIFIC_METHOD.md) for technical details and limitations.

### Latest verification snapshot — 25 Dec 2026

The latest main-branch security housekeeping merge is PR [#30](https://github.com/soiluluil/SPHEREx-Sky-Detective/pull/30), merge commit `81516c889a85ec752bb533ba4f652957dccd91a4`.

Post-merge checks for that exact commit completed successfully:

- [CI #51787032996](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51787032996) — passed.
- [Backup and restore #51787033009](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51787033009) — passed.
- [Live upstream smoke checks #51787033013](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51787033013) — passed.
- [OWASP ZAP passive baseline #51787033019](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51787033019) — passed.
- [CodeQL #51787033036](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51787033036) — passed.
- [Supply-chain inventory / container scan #51787033041](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51787033041) — passed.
- [Full-history Gitleaks secret scan #51787033084](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51787033084) — passed.
- [Container publish #51787033030](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51787033030) — passed under the previous publish-on-main workflow. The workflow is being changed to publish only on version tags, so this historical run does not validate the new trigger policy.

PR #30 added the root `.gitignore`, disabled Dependabot update automation without upgrading dependencies, corrected the full-history Gitleaks container permissions, and enabled passive ZAP scans on main pushes. These checks are repository automation, not an independent penetration test or production identity-provider assessment.

Earlier today, PR #9 added an encrypted off-site backup uploader end-to-end CI test, SHA-256 verification and decrypt/read-back checks, provider-neutral backup documentation, and corrected automatic provenance documentation. PR #10 added browser regression coverage for empty results, IRSA/API failure recovery and invalid wavelength ranges, plus the QA acceptance matrix. PR #15 improved bounded IRSA FITS retrieval resilience with a longer timeout and exponential-backoff retry. PR #18 expanded scientific validation, OIDC/proxy and upload security tests, DAST/SBOM evidence, and reviewer documentation. See the linked PRs for their exact diffs.

The live DR1 science campaign remains `PASS_WITH_REVIEW_FLAGS`, not independent scientific sign-off. The campaign covers one target and DR1; D1–D4 target-fit residual diagnostics need review. Independent scientific review, empirical isolated-star PSF residual analysis, and external penetration testing remain outstanding. Public production deployment is not claimed.

## Security verification and reviewer evidence

Repository-side safeguards now include strict IRSA cutout URL validation, ZIP traversal/symlink and compression-ratio checks, ClamAV fail-closed tests, OIDC/MFA and trusted-proxy regression coverage, validated deep-link parameters, security response headers, and an app-level S3-compatible upload lifecycle test.

- [Security remediation status](turtle-mapping-spherex/docs/SECURITY_REVIEW_REMAINING.md)
- [Independent security review package](turtle-mapping-spherex/docs/INDEPENDENT_SECURITY_REVIEW_PACKAGE.md)
- [QA and accessibility matrix](turtle-mapping-spherex/docs/APPLICATION_QA_MATRIX.md)
- [CycloneDX SBOM and Trivy image inventory workflow](.github/workflows/supply-chain-evidence.yml)
- [Dependency automation configuration](.github/dependabot.yml) — automated Dependabot updates are currently disabled by project decision; dependency versions have not been upgraded as part of this cleanup.

Automated scans and self-authored tests are not an independent penetration test. Production OIDC/proxy verification still requires the operator's real identity provider and deployed staging environment. Public demo deployment remains deferred.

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

Never commit real passwords, API credentials, private keys, tokens or `.env` files. This public repository deliberately does not connect to a Cloudflare account or contain Cloudflare credentials. Secret scanning runs on pushes and pull requests; if a credential is ever exposed, revoke/rotate it immediately rather than merely deleting it from the latest commit.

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

For a production deployment with the bundled RustFS S3-compatible object storage, configure the production-only variables in your private `.env` file first: `PUBLIC_DOMAIN`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `RUSTFS_ACCESS_KEY`, `RUSTFS_SECRET_KEY`, `SESSION_SIGNING_KEY`, and the five `OIDC_*` settings required by `docker-compose.production.yml`. The old `MINIO_ROOT_USER` and `MINIO_ROOT_PASSWORD` names remain supported as migration aliases. Use unique real values; do not use the example placeholders.

Then run all three Compose files together so the RustFS bucket initialisation service is included:

```powershell
docker compose -f docker-compose.yml -f docker-compose.object-storage.yml -f docker-compose.production.yml --profile object-storage up -d --build
```

The production stack expects DNS for `PUBLIC_DOMAIN` to point to this host and inbound ports 80 and 443 to be reachable for Caddy HTTPS. Keep `.env` private and never commit it.

This is a single-host deployment baseline, not an independently security-audited production service.

## Testing

Run backend tests from `turtle-mapping-spherex/`:

```powershell
cd apps/api
python -m pytest tests -q
```

Run browser tests from `turtle-mapping-spherex/`:

```powershell
cd apps/api/e2e
npm ci
npm test
```

The latest main-branch CI, security, backup/restore, supply-chain and upstream-smoke results are listed in the [latest verification snapshot](#latest-verification-snapshot--25-dec-2026). Browser tests use mocked external services; live archive checks are separately identified and do not constitute calibration or scientific validation.

## Project Status and Next Milestones

The latest completed main-branch verification is recorded against merge commit `f9d046ac90cf2ac4d6aa9e4265af57db024ab1e3`. The [CI run](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153403), [backup and restore](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153313), [live SPHEREx sample check](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153406), [secret scan](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153451), [upstream smoke checks](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153290), [CodeQL](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153373), [SBOM/Trivy inventory](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153310), and [container publishing](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153328) all completed successfully. These checks cover the repository and CI environment; they do not certify scientific calibration, a live production deployment, or an independent security audit.

The next milestones are reproducible scientific validation across representative SPHEREx releases/detectors, a monitored public beta, and independent operational/security review. These are evidence-gated milestones, not claims of completed validation.

For a live retrieval-and-preview check, start the API and run `python scripts/validate_live_sample.py --base-url http://127.0.0.1:8000` from `turtle-mapping-spherex/`. The command writes a timestamped JSON evidence report under `artifacts/`. A passing report verifies archive retrieval and preview rendering only; it does not certify calibration or scientific discoveries.

See the [Scientific Validation Protocol](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_PROTOCOL.md), [Scientific Validation Report Template](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_REPORT_TEMPLATE.md), [Independent Security Review Package](turtle-mapping-spherex/docs/INDEPENDENT_SECURITY_REVIEW_PACKAGE.md), [Public Showcase Guide](turtle-mapping-spherex/docs/PUBLIC_SHOWCASE_GUIDE.md), [Operations Runbook](turtle-mapping-spherex/docs/OPERATIONS_RUNBOOK.md), [Validation, Showcase and Public-Release Plan](turtle-mapping-spherex/docs/VALIDATION_AND_RELEASE_PLAN.md), and [Release Readiness and Validation Record](turtle-mapping-spherex/docs/RELEASE_READINESS_AND_VALIDATION.md). The documented [NASA SPHEREx DR1 sample](turtle-mapping-spherex/docs/NASA_SPHEREX_SAMPLE.md) remains an official tutorial product; live execution is required to create deployment-specific evidence.

## Documentation

- [Architecture](turtle-mapping-spherex/docs/ARCHITECTURE.md)
- [Scientific Method](turtle-mapping-spherex/docs/SCIENTIFIC_METHOD.md)
- [Scientific Validation Protocol](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_PROTOCOL.md)
- [Operations Runbook](turtle-mapping-spherex/docs/OPERATIONS_RUNBOOK.md)
- [Live SPHEREx Validation Workflow](.github/workflows/live-spherex-validation.yml)
- [Backup and Restore Verification Workflow](.github/workflows/backup-restore.yml)
- [Security Architecture](turtle-mapping-spherex/docs/SECURITY_ARCHITECTURE.md)
- [Implementation Roadmap](turtle-mapping-spherex/docs/IMPLEMENTATION_ROADMAP.md)
- [Open-source Dependencies](turtle-mapping-spherex/docs/OPEN_SOURCE_DEPENDENCIES.md)
- [Scientific Validation Report Template](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_REPORT_TEMPLATE.md)
- [Independent Security Review Package](turtle-mapping-spherex/docs/INDEPENDENT_SECURITY_REVIEW_PACKAGE.md)
- [Public Showcase Guide](turtle-mapping-spherex/docs/PUBLIC_SHOWCASE_GUIDE.md)

## Data Sources

- [NASA/IPAC Infrared Science Archive](https://irsa.ipac.caltech.edu/)
- [Gaia DR3](https://www.cosmos.esa.int/web/gaia/dr3)
- [AllWISE](https://irsa.ipac.caltech.edu/Missions/wise.html)
- [SIMBAD](https://simbad.cds.unistra.fr/)
- [NASA/JPL Small-Body Database](https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html)
- [JPL Horizons](https://ssd.jpl.nasa.gov/horizons/)

## License

This project is licensed under the Apache License, Version 2.0. See the [LICENSE](LICENSE) file. Third-party dependencies and data services remain subject to their respective terms; see the [open-source and data-source register](turtle-mapping-spherex/docs/OPEN_SOURCE_DEPENDENCIES.md) and [NOTICE](NOTICE).


## Scientific validation and reproducibility

- [Scientific validation protocol](turtle-mapping-spherex/docs/SCIENTIFIC_VALIDATION_PROTOCOL.md) — separates live archive retrieval from scientific calibration evidence.
- [Batch FITS structural validator](turtle-mapping-spherex/scripts/validate_science_products.py) — screens local products for integrity, image planes, units, celestial WCS, flags, variance, and wavelength-extension metadata. It does not certify scientific calibration.
- [Reproducible analysis manifest](turtle-mapping-spherex/docs/REPRODUCIBLE_ANALYSIS.md) — records exact input/output checksums, parameters, observation IDs, software versions, and Git commit.

## Security and recovery evidence

- [Security threat model and self-assessment](turtle-mapping-spherex/docs/SECURITY_THREAT_MODEL.md) — repository-level threat register and release gates; not an independent penetration test.
- [Operations runbook](turtle-mapping-spherex/docs/OPERATIONS_RUNBOOK.md) — includes optional age-encrypted backup archives and isolated restore guidance.
- Backup encryption is opt-in with an operator-controlled age recipient. Keep the private identity separate from backup storage and test recovery before relying on it.
