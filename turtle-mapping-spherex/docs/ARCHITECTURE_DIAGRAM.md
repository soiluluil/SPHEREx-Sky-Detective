# System architecture diagram

This diagram describes the current application boundaries. It is an architectural overview, not a deployment topology guarantee.

```mermaid
flowchart TD
    U[Researcher / Public User] --> UI[Browser Workbench]
    UI --> API[FastAPI API]
    API --> IRSA[NASA/IPAC IRSA SPHEREx SIA2]
    API --> CAT[CDS / Gaia DR3 / AllWISE / SIMBAD]
    API --> JPL[JPL SBDB / Horizons]
    API --> DB[(PostgreSQL or SQLite fallback)]
    API --> Q[Redis / RQ]
    Q --> W[Science Worker]
    W --> FITS[FITS processing<br/>WCS / Difference / Stack / Spectrum / Detection]
    API --> STORE[Private file storage]
    STORE --> S3[(Optional RustFS / S3)]
    API --> AUTH[Admin auth / TOTP / Optional OIDC]
    API --> SCAN[ClamAV upload scanning]
    API --> REPORT[CSV / FITS / PDF outputs]
    REPORT --> UI
```

## Component responsibilities

- **Browser workbench:** observation search, FITS inspection, sky-coordinate exploration, catalogue context, and review of derived products.
- **FastAPI:** validates requests, coordinates archive/catalogue access, manages jobs and permissions, and serves the client.
- **Science worker:** runs bounded image-processing and candidate-analysis tasks outside request handling.
- **Database and queue:** persist manifests, administrative state, and background-job status.
- **Private storage and scanning:** hold uploaded inputs and derived files behind validation and review controls.
- **External services:** provide archive observations, catalogue context, and known-body ephemerides. Their availability and terms are independent of this project.

## Important scientific boundary

Catalogue matches and detected sources are candidates. Tracklets do not independently determine new orbits, and the JPL comparison checks a user-named known object rather than confirming an unknown discovery. See [Scientific Method](SCIENTIFIC_METHOD.md).
