# Requirements and scope

## Source hierarchy

The user's direct request is the master engineering prompt in `Pasted text.txt`; the supplied PDFs, execution plans, and challenge screenshots are requirements references. The screenshot's official task describes a public tool for exploring SPHEREx observations over time. Its listed capabilities (102-channel exploration, detector-aware combination, spectra, moving-source exploration, adjustable field of view, overlays, URL coordinates, and quality metadata) are optional considerations. The team research brief and independent roadmap recommend validating one real-data investigation before building automated discoveries or claiming advanced analyses.

## Identity

The user specified **Turtle Mapping** as the brand and requested a turtle/celestial-map logo whose shell suggests 102 infrared bands and constellation patterns. Original dark/light SVG and PNG assets and a favicon are included. The identity is independent and does not use NASA marks.

## Required core workflow

1. Search a sky position and angular radius against current public SPHEREx image collections.
2. Return archive observation IDs, release, time, detector, wavelength coverage when available, footprint, source URLs, and quality/provenance fields.
3. Retrieve small cutouts only for selected observations, with size and count limits.
4. Show an observation timeline, image cutouts, playback and frame stepping, and a reproducible URL.
5. Preserve quality and scientific uncertainty. Block invalid subtraction rather than presenting it as meaningful.
6. Provide a useful no-coverage, service-error, and incomplete-metadata experience.

## Optional considerations

The challenge screenshot frames the following as optional: detector-aware coaddition, on-the-fly spectra, add/subtract across times, field-of-view selection, overlays such as Gaia or WISE, queryable coordinates in the URL, and metadata including contamination flags. They are desirable extensions, not evidence that the corresponding data are already present or compatible.

## Scientific safeguards from supplied references

- The 102 channels are not 102 simultaneous complete images.
- Never merge all six detector arrays without validating wavelength, footprint, calibration, masking, and observation time.
- Verify wavelength comparability, WCS registration, scaling, background treatment, PSF, and masks before differencing.
- Distinguish apparent motion from variability and processing artifacts.
- Show flags, provenance, and uncertainty; unknown quality is not clean quality.
- Use “potential moving source” or “unverified candidate.” Do not claim a Planet X discovery.
- Require at least three suitable epochs before describing a candidate tracklet.

## Reference inventory

- `SPHEREx_Team_Research_Brief.pdf`: research question, data spike, validation pitfalls, UX research, and MVP gates.
- `PLANET_X_Independent_Architecture_and_Research_Roadmap.pdf`: architecture and milestone sequence, synthesized from a 16-page blueprint and the research brief.
- `frontend_execution_plan.txt`, `backend_execution_plan.txt`, and `scientific_processing_execution_plan (2).txt`: implementation suggestions, subject to validation against the official archive and scientific safeguards.
- Four challenge screenshots supplied in the user message: challenge statement, optional feature list, and NASA data-resource links.
- The master prompt references `SPHEREx_Sky_Detective_Solution_Blueprint.pdf`, but that file was not attached. The roadmap says it synthesizes that missing blueprint.

## Current delivery boundary

The implementation includes the public archive investigation workbench, external contextual catalog adapters, guarded FITS comparison/stack/spectrum jobs, source detection and candidate tracklets, JPL known-orbit comparison, and a protected Control Center. Mandatory TOTP is the default; optional organization SSO uses OIDC with provider-asserted MFA when enabled. Compose provides PostgreSQL, Redis/RQ, ClamAV, MinIO, and an HTTPS Caddy overlay. Real public endpoints, IdP/SMTP credentials, DNS, and production operations are environment-dependent. New-orbit determination from unknown detections, spacecraft-state correction, immutable external audit retention, and independent deployment/security review remain outside this implementation.
