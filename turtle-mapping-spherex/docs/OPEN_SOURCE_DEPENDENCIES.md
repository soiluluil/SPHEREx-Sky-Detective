# Open-source and data-source register

## Application dependencies

| Package | Purpose | License / version policy |
|---|---|---|
| FastAPI | JSON API and static asset serving | MIT; version-constrained in `pyproject.toml` |
| Uvicorn | ASGI server | BSD-3-Clause; version-constrained |
| HTTPX | Bounded asynchronous IRSA requests | BSD-3-Clause; version-constrained |
| Astropy | FITS and WCS inspection | BSD-3-Clause; version-constrained |
| Pillow | Browser preview encoding | HPND; version-constrained |
| NumPy | Image array operations | BSD-3-Clause; version-constrained |
| SciPy | WCS reprojection interpolation, Gaussian PSF matching, and local-maximum detection | BSD-3-Clause; version-constrained |
| ReportLab | Scientific review PDF generation | BSD-3-Clause; version-constrained |
| psycopg | PostgreSQL search-manifest persistence | LGPL-3.0-or-later with exceptions; version-constrained |
| Redis / RQ | Persistent processing queue and request counters | MIT; version-constrained |
| argon2-cffi | Argon2id hashes for new administrator passwords | MIT; version-constrained |
| PyOTP | TOTP enrollment and verification | MIT; version-constrained |
| Authlib | OpenID Connect authorization-code login, state/nonce handling, and token validation | BSD; version-constrained |
| boto3 | Optional S3-compatible private object storage | Apache-2.0; version-constrained |

This is a package inventory, not a completed security or compatibility audit. No lockfile is included yet. CI runs pip-audit; resolve and pin the exact production environment and review transitive dependency notices before release.

## Data/service provenance

- NASA/IPAC Infrared Science Archive (IRSA), SPHEREx SIA2 collections `spherex_dr1` and `spherex_qr3`; query each collection separately and preserve release and product URLs.
- CDS Sesame name resolver; Gaia DR3 ESA TAP; AllWISE NASA/IPAC IRSA TAP; SIMBAD CDS TAP. Gaia proper motions are applied to the selected exposure epoch when available. Results are capped contextual catalogs and cross-matches remain candidates.
- NASA/JPL SBDB and Horizons APIs supply published small-body elements and geocentric ephemeris comparisons for a user-named object; they are not an orbit determination service for this application's unknown tracklets.
- Cutout retrieval uses IRSA's documented coordinate-centered FITS cutout URLs built only from SIA2-returned access URLs.
- The user supplied screenshot lists Gaia DR3, WiseView/WISE, SPHEREx tutorials, and IRSA resources. They are potential contextual integrations and are not silently substituted for SPHEREx observations.

## Evaluated but not integrated

The homepage loads pinned Three.js r180 as an ES module from jsDelivr for its interactive WebGL telescope scene, with the bundled native WebGL scene as an offline fallback. Aladin Lite, React Three Fiber, Astroquery, Photutils, WeasyPrint, PDF.js, and external visual templates remain unintegrated. Review current license, maintenance, compatibility, attribution, and security posture before adding further packages.
