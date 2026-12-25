# Implementation roadmap

## Implemented code paths

- Live IRSA SIA2 search, bounded FITS cutouts, date/wavelength/detector filters, object-name resolution, provenance metadata, and shareable investigation URLs.
- Asinh/linear/ZScale display, brightness, contrast, zoom/pan, rotation, blink and side-by-side inspection.
- Interactive Three.js r180/WebGL telescope scene loaded from a pinned CDN module with a bundled WebGL fallback.
- Gaia DR3, AllWISE, and SIMBAD cone searches with retry, bounded cache, stale fallback, proper-motion propagation where available, FITS-WCS projection, and candidate cross-match.
- WCS registered difference images and detector-aware stacks with compatible-unit conversion, spectral overlap, masks, background handling, variance propagation, and explicitly reported PSF limits.
- Spectrum extraction normalizes convertible surface-brightness units to MJy/sr, then reports observed aperture/ePSF band-flux-density samples and available uncertainties.
- Variance/MAD source detection, linear-motion tracklet candidates, and a JPL SBDB/Horizons check for a user-named known small body.
- Asynchronous science jobs, FITS/CSV products, and PDF review reports.
- Control Center with required TOTP enrollment, optional OIDC SSO, invitation/account permissions, dataset quarantine and review, ClamAV gating, audit viewer, and public indexing of approved FITS products with sky coordinates.
- Docker Compose services for PostgreSQL, Redis/RQ, ClamAV, and optional RustFS S3-compatible storage. The production overlay adds authenticated Redis, required SSO/MFA, Caddy HTTPS, and RustFS-backed private storage.

## External configuration required

The app cannot supply network access, organization identity credentials, DNS, or email credentials. IRSA/CDS/Gaia/WISE/SIMBAD/JPL calls need outbound access; cached responses help during outages after a successful query. SSO requires an OIDC provider and accepted MFA claims. SMTP requires a mail provider. Production HTTPS requires a public DNS name and reachable ports 80/443.

## Scientific limits

- Difference and stack still need compatible detector, WCS, units, wavelength maps, valid overlap, and calibration metadata. Missing PSF evidence yields an exploratory product warning.
- Spectra remain sampled observations; no interpolation is presented as measured data. Official FITS release conventions still need validation across representative files.
- Tracklets remain linear-motion candidates. The JPL tool compares against a known orbit; it does not solve an orbit for an unknown object. The current ephemeris observer is Earth's geocenter, not SPHEREx's spacecraft state.
- Catalog overlays and positional matches are contextual candidates because catalog passbands, epochs, and astrometric models differ.
- Three.js scene is a telescope/starfield visualization, not a spacecraft or mission simulation.

## Operational hardening still needed

External immutable audit retention, formal MFA recovery codes, deployment monitoring and alerting, off-host encrypted backups and restore drills, independent penetration/security review, and multi-host deployment validation remain operator/release work. Do not describe the application as a confirmed discovery or independently security-certified service.
