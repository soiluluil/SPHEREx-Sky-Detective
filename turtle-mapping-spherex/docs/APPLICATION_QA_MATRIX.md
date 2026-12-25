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
| ePSF photometry algorithm control | Synthetic FITS fixture with normalized ePSF and a known 25 µJy injected source; WCS pixel solid angles and variance-weighted fit | Automated synthetic flux-recovery test passed in CI run [51772374327](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51772374327); comparison with calibrated reference catalogues / IRSA Spectrophotometry remains pending |
| Live six-detector SPHEREx DR1 FITS screening | 18 official IRSA DR1 cutouts (three per detector); IMAGE, BUNIT, celestial WCS, FLAGS, VARIANCE and wavelength metadata checked | PASS for this scoped target campaign: all 6 detectors structurally valid in [run 51781074524](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51781074524); archive returned 200 rows capped, broader release/field/product matrix remains open. Machine report is PASS_WITH_REVIEW_FLAGS because D1–D4 target-fit reduced chi-square exceeds diagnostic triage level 5. See [campaign report](SCIENCE_CAMPAIGN_RESULTS_2026-12-25.md) |
| Real catalogue-based photometry comparison | 2MASS J/H/Ks + AllWISE W1/W2 matches and 13 SPHEREx ePSF flux comparisons over the overlapping reference wavelength range | Diagnostic completed in run 51775481340; log-log effective-wavelength interpolation only, not bandpass-integrated calibration. D1 lacks reference wavelength overlap; one D6 point overlaps W2; residuals and caveats in campaign report |
| Real PSF/reference comparison | Embedded ePSF zones from 18 science cutouts compared to separately published official DR1 detector calibration FITS | 18/18 numerical comparisons matched exactly (max absolute and RMS difference 0.0) in run 51775481340; empirical isolated-star residual analysis remains pending |
| OIDC issuer/MFA and reverse-proxy cookie path | OIDC verified-email/subject/issuer binding, exact AMR/ACR matching, Secure cookie behind exact trusted proxy IP, untrusted forwarded-header spoof rejection, isolated Caddy edge network | Automated regression tests passed in latest CI; actual provider tenant, claims mapping, DNS/TLS and production proxy configuration still require owner-controlled deployment evidence |
| IRSA archive URL / SSRF boundary | Exact HTTPS hostname, default port, no credentials, encoded traversal and path-segment validation | New regression tests cover hostile URL authorities and paths; latest CI result pending |
| ZIP archive upload safety | Path traversal, symlink, encrypted-entry, oversized-entry and extreme compression-ratio checks; archive contents never extracted | New backend regression tests added; latest CI result pending |
| Malware scanner failure behavior | Required ClamAV absent/unavailable, clean fixture and harmless EICAR test signature | Fail-closed and protocol regression tests added; real daemon integration remains covered by CI; latest combined result pending |
| Front-end deep-link injection | Query parameters validated by type/range/date format before populating controls; Playwright HTML-like payload test | Regression test added; latest browser E2E result pending |
| Software supply-chain inventory | CycloneDX Python/container SBOMs, Trivy HIGH/CRITICAL image report and weekly Dependabot updates | Passed on PR head #51781080834; CycloneDX Python/container SBOM and Trivy HIGH/CRITICAL image report artifact generated; report review is still required |
| Container startup and passive DAST | Production-style Docker image startup smoke plus OWASP ZAP baseline passive scan against an ephemeral local API | Initial baseline [#51775585212](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51775585212) produced 63 PASS, five WARN categories and zero FAIL; [report artifact](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51775585212/artifacts/17844841553). CSP, cache-control, COOP/CORP and query-injection regression remediations added; fresh scan pending. Not an external penetration test |
| Search → inventory → selected cutout → preview | Playwright browser flow with controlled API fixtures | Covered |
| Source detection → Gaia overlay → one-to-one cross-match | Playwright browser flow with controlled API fixtures | Covered |

| Keyboard-only primary search flow and mobile horizontal overflow | Playwright browser tests | Added in the current hardening PR; pending CI execution and manual assistive-technology/device review |
| NASA tutorial shortcut retrieval failure | Playwright browser test | Covered |
| NASA tutorial shortcut partial retrieval | Playwright browser test | Covered |
| Empty search results and disabled cutout action | Playwright browser test | Merged test suite; latest main CI run passed (see README run 51769193039) |
| Archive HTTP failure and search-control recovery | Playwright browser test | Merged test suite; latest main CI run passed (see README run 51769193039) |
| Invalid wavelength range error preservation | Playwright browser test | Merged test suite; latest main CI run passed (see README run 51769193039) |
| Authentication, MFA, admin permissions and session expiry | Backend tests cover mandatory MFA enrollment and TOTP verification, admin-vs-superadmin separation, distinct publish permission, logout revocation, inactive-account invalidation, expired sessions and cross-origin login rejection | Automated protected-route permission matrix, mandatory MFA enrollment/TOTP, admin-vs-superadmin, logout and inactive-account tests passed in CI run [51772656399](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51772656399); live OIDC provider, production proxy/cookie configuration and independent security review remain open |
| FITS upload, quarantine, malware scanner and publish lifecycle | App-level filesystem and S3-compatible upload → pending review → publish → archive → read/delete lifecycle test; CI starts a real ClamAV daemon and submits clean/EICAR fixtures through the INSTREAM scanner client | Real ClamAV integration PASS in CI run [51771936302](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51771936302): clean fixture accepted and EICAR test signature rejected through the application's INSTREAM scanner client. App-level S3-compatible lifecycle test added with an in-memory S3 protocol fixture; real RustFS/MinIO deployment credentials and network ACL verification remain environment-specific |
| Redis worker execution and recovery | Compose health/config checks and isolated backup checks | Not yet accepted end-to-end |
| Gaia DR3, AllWISE, SIMBAD and name resolver live connectivity | Scheduled/manual read-only live smoke workflow writes per-provider availability report | Latest main upstream smoke workflow completed successfully (run 51769193041); inspect its artifact/report for per-provider detail; availability is not science validation |
| Accessibility semantics | Playwright checks for labelled form controls, named buttons, image alt attributes, one main landmark and one primary heading | Automated regression test added; screen-reader, keyboard-only and color-contrast review remain manual |
| Desktop/mobile visual evidence | Playwright showcase test captures desktop and mobile screenshots and records a browser walkthrough; CI uploads files as an artifact | PASS in CI run [51771936302](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51771936302): desktop/mobile screenshots and recorded walkthrough uploaded as the `ui-showcase-evidence-51771936302` artifact. The evidence uses mocked fixture data, not live archive data, and is not an accessibility sign-off |
| Local Windows Docker Desktop deployment | Not accessible from GitHub Actions | Requires user machine or a provisioned test host |
| Public demo deployment | Owner decision: keep the project on GitHub and do not deploy publicly at this stage | Deferred by request; not a blocker for repository-only scope |

## Existing baseline evidence

The latest main-branch CI run [51769193039](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193039) passed on commit `7ad326a86c1a524a674279ce5c44beed87d430ae`. The latest upstream smoke run [51769193041](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193041) and live SPHEREx retrieval/preview run [51769193021](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51769193021) also completed successfully. These are repository-level/runner-level evidence, not a local Windows Docker Desktop or public production deployment sign-off.

The live SPHEREx tutorial run 51752102249 retrieved one official DR1 D2 product and verified its FITS metadata, WCS center offset and PNG preview. It does not validate all application integrations or user journeys.

## Required evidence before Phase 2 can be marked complete

1. All browser and backend checks pass on the final QA commit.
2. A clean Docker Compose application starts with database, Redis, API, worker and malware scanner healthy.
3. Authentication and role matrix passes: anonymous, regular admin with each permission boundary, superadmin, MFA enrollment, invalid/expired session, logout and CSRF/origin rejection.
4. Upload lifecycle passes with clean, malformed, oversized and malware-test fixtures; quarantine, publish and public-search visibility are verified.
5. Real upstream smoke checks are recorded separately for IRSA, Gaia DR3, AllWISE, SIMBAD and CDS name resolution. Upstream outages must be reported as unavailable, not passed.
6. Desktop and mobile browser checks cover core search, selection, preview, errors and keyboard navigation.

## Current disposition

Phase 2 remains **in progress**. The live DR1 campaign now provides scoped six-detector FITS evidence, 13 catalogue SED consistency comparisons, 18 exact ePSF calibration-table comparisons, 72/72 off-source control fits and per-detector target-fit residual metrics (see [campaign report](SCIENCE_CAMPAIGN_RESULTS_2026-12-25.md)). Backend OIDC/MFA/proxy regression tests, strict IRSA URL allow-listing, ZIP traversal/symlink protections, ClamAV fail-closed behavior, browser deep-link input validation, backup/restore, CodeQL, secret scan and local passive DAST have automated coverage; the latest run of the expanded suite is still pending. CycloneDX SBOM and Trivy image inventory were added and await their first successful artifact. Independent scientific sign-off, a broader multi-field/release science campaign, empirical stellar PSF residuals, external penetration testing, real identity-provider configuration, full object-storage upload lifecycle and local Windows Docker Desktop and manual screen-reader/keyboard/color-contrast review remain open. Public deployment is deliberately deferred by owner request.


Latest live science rerun #51781074524 on PR head `bed7992`: 72/72 off-source control fits measured, median absolute SNR 1.13, zero >5σ candidates. Per-detector target-fit median reduced chi-square: D1 8.36, D2 12.97, D3 17.02, D4 5.22, D5 1.67, D6 1.48. D1–D4 exceed the diagnostic triage level of 5 and require scientific reviewer investigation; automated campaign status is PASS_WITH_REVIEW_FLAGS, not scientific sign-off.


## Post-merge verification — 2026-12-25

PR #18 is merged into `main` at `f9d046ac90cf2ac4d6aa9e4265af57db024ab1e3`. The latest post-merge CI [#51782153403](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153403) passed its backend/security, Compose, real ClamAV, browser E2E and backup/restore jobs. Separate post-merge backup/restore [#51782153313](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153313), live SPHEREx sample validation [#51782153406](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153406), secret scan [#51782153451](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153451), and live upstream smoke checks [#51782153290](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153290) passed. CodeQL [#51782153373](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153373), SBOM/Trivy [#51782153310](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153310), and container publishing [#51782153328](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51782153328) were still running at the time of this update.

Automated QA does not close the remaining environment-dependent items: local Windows Docker Desktop, manual keyboard/screen-reader/contrast review, live production IdP/proxy verification, independent scientific review, external penetration testing, and the explicitly deferred public deployment.
