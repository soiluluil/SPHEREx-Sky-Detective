# Application QA matrix

## Scope and acceptance boundary

This matrix tracks application-level verification separately from scientific validation and production operations. A mocked browser test proves that the interface handles a defined response; it does not prove that IRSA, Gaia, AllWISE, SIMBAD, or a user's deployment is reachable.

## Automated coverage

| Area | Automated evidence | Status |
|---|---|---|
| Home page and Control Center route | FastAPI route tests | Covered |
| API health and security headers | FastAPI route tests | Covered |
| Search coordinate and wavelength validation | FastAPI tests; browser error-state tests | Covered |
| Detector allow-list | FastAPI route tests | Covered |
| Search → inventory → selected cutout → preview | Playwright browser flow with controlled API fixtures | Covered |
| Source detection → Gaia overlay → one-to-one cross-match | Playwright browser flow with controlled API fixtures | Covered |
| NASA tutorial shortcut retrieval failure | Playwright browser test | Covered |
| NASA tutorial shortcut partial retrieval | Playwright browser test | Covered |
| Empty search results and disabled cutout action | Playwright browser test | Added in this QA branch; CI result pending |
| Archive HTTP failure and search-control recovery | Playwright browser test | Added in this QA branch; CI result pending |
| Invalid wavelength range error preservation | Playwright browser test | Added in this QA branch; CI result pending |
| Authentication, MFA, admin permissions and session expiry | Backend security implementation and targeted unit tests | Partial; requires full role/session matrix |
| FITS upload, quarantine, malware scanner and publish lifecycle | Backend implementation | Not yet accepted end-to-end |
| Redis worker execution and recovery | Compose health/config checks and isolated backup checks | Not yet accepted end-to-end |
| Gaia DR3, AllWISE, SIMBAD and name resolver live connectivity | Service adapters with retry/cache logic | Not yet verified against all live upstreams in this QA pass |
| Desktop/mobile visual and accessibility review | No browser-device evidence attached | Not yet verified |
| Local Windows Docker Desktop deployment | Not accessible from GitHub Actions | Requires user machine or a provisioned test host |

## Existing baseline evidence

The main-branch CI run 51762121435 passed backend tests, Bandit, dependency audit, Compose validation, isolated backup restore, and browser E2E. This is repository-level evidence, not a live deployment sign-off.

The live SPHEREx tutorial run 51752102249 retrieved one official DR1 D2 product and verified its FITS metadata, WCS center offset and PNG preview. It does not validate all application integrations or user journeys.

## Required evidence before Phase 2 can be marked complete

1. All browser and backend checks pass on the final QA commit.
2. A clean Docker Compose application starts with database, Redis, API, worker and malware scanner healthy.
3. Authentication and role matrix passes: anonymous, regular admin with each permission boundary, superadmin, MFA enrollment, invalid/expired session, logout and CSRF/origin rejection.
4. Upload lifecycle passes with clean, malformed, oversized and malware-test fixtures; quarantine, publish and public-search visibility are verified.
5. Real upstream smoke checks are recorded separately for IRSA, Gaia DR3, AllWISE, SIMBAD and CDS name resolution. Upstream outages must be reported as unavailable, not passed.
6. Desktop and mobile browser checks cover core search, selection, preview, errors and keyboard navigation.

## Current disposition

Phase 2 is **in progress**. The repository has a useful automated baseline and this QA branch expands browser coverage for empty results and upstream failure handling. The remaining live-environment, role-matrix, upload-lifecycle, upstream-service and responsive/accessibility evidence must be collected before claiming complete application QA.
