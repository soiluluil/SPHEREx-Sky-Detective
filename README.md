# Turtle Mapping · SPHEREx Sky Detective

[![CI](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/ci.yml)
[![Live SPHEREx validation](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/live-spherex-validation.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/live-spherex-validation.yml)
[![Backup restore verification](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/backup-restore.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/backup-restore.yml)
[![CodeQL](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/codeql.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/codeql.yml)
[![Live scientific campaign](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/live-science-validation.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/live-science-validation.yml)
[![OWASP ZAP baseline](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/security-dast.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/security-dast.yml)
[![Secret scan](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/secret-scan.yml/badge.svg?branch=main)](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/workflows/secret-scan.yml)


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

> These are interface showcase screenshots. Displayed observation metadata and archive status are illustrative and should not be interpreted as verified live FITS results unless independently confirmed against the archive response and FITS headers.

## Latest Scientific Evidence

The [2026-12-25 live DR1 campaign report](turtle-mapping-spherex/docs/SCIENCE_CAMPAIGN_RESULTS_2026-12-25.md) records 18 official IRSA DR1 cutouts (three each for D1–D6), six-detector FITS structural checks, 18 exact embedded-ePSF versus official calibration comparisons, 17 positive ePSF source fits, and 13 2MASS/AllWISE catalogue SED consistency diagnostics.

- [Live campaign workflow #51781074524](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781074524)
- [Raw FITS and machine-readable report artifact](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51775481340/artifacts/17847006359)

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

PR #18 was merged into `main` as merge commit `f9d046ac90cf2ac4d6aa9e4265af57db024ab1e3` (108 commits, 25 changed files).

Post-merge checks on the merge commit:
- [CI #51782153403](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153403): passed, including backend tests/security scan, Compose validation, real ClamAV clean/EICAR, browser E2E and backup/restore jobs.
- [Backup/restore #51782153313](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153313), [live SPHEREx sample validation #51782153406](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153406), [secret scan #51782153451](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153451), and [upstream smoke checks #51782153290](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153290): passed.
- [CodeQL #51782153373](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153373), [SBOM/Trivy #51782153310](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153310), and [container publishing #51782153328](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153328): running at the time this snapshot was written; verify their final conclusions before release.

The pre-merge PR-head security run [ZAP #51781788867](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781788867) completed successfully. It is a passive baseline scan, not an authenticated penetration test. The six-detector science campaign remains **PASS_WITH_REVIEW_FLAGS**; D1–D4 residual diagnostics require independent scientific review. No external penetration test, independent scientific sign-off, or public production deployment is claimed.

These results are automated evidence, not independent science approval or an external penetration test. Public demo deployment remains intentionally deferred.

## Security verification and reviewer evidence

Repository-side safeguards now include strict IRSA cutout URL validation, ZIP traversal/symlink and compression-ratio checks, ClamAV fail-closed tests, OIDC/MFA and trusted-proxy regression coverage, validated deep-link parameters, security response headers, and an app-level S3-compatible upload lifecycle test.

- [Security remediation status](turtle-mapping-spherex/docs/SECURITY_REVIEW_REMAINING.md)
- [Independent security review package](turtle-mapping-spherex/docs/INDEPENDENT_SECURITY_REVIEW_PACKAGE.md)
- [QA and accessibility matrix](turtle-mapping-spherex/docs/APPLICATION_QA_MATRIX.md)
- [CycloneDX SBOM and Trivy image inventory workflow](.github/workflows/supply-chain-evidence.yml)
- [Weekly dependency update policy](.github/dependabot.yml)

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

Run browser tests from `turtle-mapping-spherex/` (use a fresh terminal or return to this directory first):

```powershell
cd apps/api/e2e
npm ci
npm test
```

Automated verification evidence (2026-12-25; the links below distinguish earlier passing evidence from the newest live-run result):

- [CI run 51761384507](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51761384507): backend tests, browser end-to-end tests, Bandit, dependency audit, Compose configuration checks, and backup integrity/isolated restore jobs all passed.
- [Container publish run 51761384483](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51761384483): API image built and published to GHCR.
- [Backup and restore run 51761384435](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51761384435): isolated PostgreSQL, SQLite, uploads, RustFS objects, and age-encryption round-trip checks passed.
- [CodeQL run 51761384420](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51761384420): Python and JavaScript/TypeScript analyses passed.
- [Secret scan run 51761384504](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51761384504): Gitleaks history/change scan passed.
- [Live IRSA sample run 51752102249](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51752102249): official SPHEREx DR1 D2 FITS retrieval and 59 × 59 PNG preview passed; WCS center offset from requested sky position was 1.864 arcsec (≤30 arcsec threshold).
- [Failed main-branch live attempt 51765895772](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51765895772): sample search succeeded, but the IRSA IBE FITS connection timed out (502); FITS inspection and preview were not completed.
- [Main-branch live attempt 51768009007](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51768009007): sample search passed, but the on-prem IRSA IBE endpoint returned `ConnectTimeout` after four bounded attempts.
- [Main-branch live SPHEREx validation 51769193021](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193021): passed after merge on commit `7ad326a86c1a524a674279ce5c44beed87d430ae`. The workflow forced the official anonymous AWS S3 mirror; `retrieval_source=aws_s3_mirror`; SHA-256 `5b5a57341ad7260fd0d16ea081ff541e8e2d816d21c01df553993ac9cbcccfe0`; 3,991,680 bytes; seven HDUs; 59 × 59 image; WCS offset 1.864 arcsec; PNG preview passed. This verifies one cloud archive retrieval and preview only, not multi-detector calibration or scientific validity.

Browser tests use mocked external responses. The single live sample is retrieval/preview evidence, not calibration or scientific validation. Production deployment and independent security review require separate evidence.

## Project Status and Next Milestones

The repository includes automated backend/browser checks, dependency auditing, isolated PostgreSQL/SQLite/upload/RustFS backup-and-restore verification, live SPHEREx sample retrieval and preview, upstream smoke checks, Compose configuration checks, CodeQL, secret scanning, and GHCR container publishing. The latest merged main commit is `7ad326a86c1a524a674279ce5c44beed87d430ae`. Its main-branch runs passed: [CI 51769193039](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193039), [Live SPHEREx 51769193021](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193021), [Backup and restore 51769193009](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193009), [CodeQL 51769193020](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193020), [Secret scan 51769193088](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193088), [upstream smoke checks 51769193041](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193041), and [container publishing 51769193026](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193026). These are repository/CI results, not proof of calibrated science, a production deployment, or an independent security audit.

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
