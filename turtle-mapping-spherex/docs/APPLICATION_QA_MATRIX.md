# Application QA matrix

## Scope and acceptance boundary

This matrix separates automated repository evidence from scientific acceptance, human accessibility review, independent security testing and operator-owned deployment evidence. Mocked browser fixtures prove defined UI behaviour; they do not prove upstream availability, scientific calibration or production readiness.

## Latest complete automated evidence

All listed workflows completed successfully against the current PR branch head `8ced6eb00984c887aa14efeeb9321106d12ee201` on 25 December 2026.

| Area | Workflow evidence | Result |
|---|---|---|
| Backend tests and security lint | [CI #51828293272](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580037) | **136 passed**, 1 warning; Bandit and pip-audit completed |
| Browser end-to-end and axe | [CI #51828293272](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580037) | **15 passed**, including axe WCAG 2.1 A/AA |
| Compose validation and ClamAV | [CI #51828293272](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580037) | Local/object-storage/production Compose validation and clean/EICAR upload scan passed |
| Backup/restore | [#51828293342](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580036) | Isolated PostgreSQL, SQLite, local upload and S3-compatible restore passed |
| CodeQL | [#51828293304](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580086) | Python and JavaScript/TypeScript passed |
| Secret scan | [#51828293278](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580042) | Complete Git history scan passed |
| Live SPHEREx/IRSA sample | [#51828293294](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580020) | Fixed public tutorial sample passed |
| CALSPEC primary-standard campaigns | [#51828293289](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580021) | GD153 17/17, GD71 14/14, G191B2B 16/16 bandpass comparisons; **47 total, zero failed comparisons** |
| Upload parser fuzzing | [#51828293323](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580048) | **213,347 executions in 91 seconds**; corpus/crash artifact uploaded |
| OWASP ZAP passive baseline | [#51828293275](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580115) | **66 PASS, 0 FAIL, 2 WARN**; warnings need human triage |
| SBOM / Trivy | [#51828293325](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51827580027) | Python and container SBOMs and vulnerability inventory generated; review artifacts before release |

## Scientific validation details

The live primary-standard campaigns used official HST/CALSPEC white-dwarf models, official IRSA 68-subchannel middle-pixel responses and SPHEREx DR1 observations. Response band is selected from measured CWAVE across all six wavelength bands; detector IDs are not treated as wavelength-band IDs. Incomplete measured samples are reported as failed comparisons rather than silently skipped. All 47 measured fits were compared successfully on the latest run.

| Standard | Bandpass residual medians D1 / D2 / D3 / D4 / D5 / D6 | ePSF review |
|---|---|---|
| GD153 | +4.28 / +1.69 / +5.54 / +2.96 / +38.57 / +7.01% | No automated ePSF fit flags; D5 bandpass residual is a substantial outlier |
| GD71 | −3.09 / −2.91 / −10.65 / −9.21 / +5.00 / −0.57% | D1–D4 reduced-chi-square review flags |
| G191B2B | +2.77 / +2.60 / +8.72 / +7.56 / +15.81 / +12.71% | D1–D4 reduced-chi-square review flags |

These residuals are diagnostics, not calibration acceptance scores. Small sample sizes and incomplete systematic/correlated uncertainty budgets prevent a defensible calibration correction. A qualified independent astronomy reviewer must inspect FITS cutouts, residual maps, source isolation, variance/background/crowding assumptions and larger-sample behaviour before scientific sign-off. Full details are in [SCIENTIFIC_VALIDATION_RESULTS_2026-12-25.md](SCIENTIFIC_VALIDATION_RESULTS_2026-12-25.md).

## Application and science coverage

| Area | Evidence / boundary | Status |
|---|---|---|
| Home page, Control Center, API health, coordinate/wavelength validation and detector allow-list | FastAPI route and validation tests | Automated coverage |
| ePSF algorithm control | Synthetic FITS fixture with known injected source, WCS pixel solid angles and variance-weighted fit | Synthetic control only |
| SPHEREx DR1 FITS structure | Live six-detector campaigns; IMAGE, BUNIT, WCS, FLAGS, VARIANCE and wavelength metadata checked | Scoped structural campaigns passed; not broad release certification |
| Official ePSF calibration comparison | Embedded ePSF tables compared with separately published DR1 calibration zones | Numerical comparison passed; empirical isolated-star residual distributions remain open |
| CALSPEC bandpass photometry | 47 actual fitted observations compared with CALSPEC through official IRSA responses; no extrapolation | 47/47 comparisons completed; diagnostic only |
| Catalogue SED comparison | 2MASS/AllWISE effective-wavelength interpolation | Partial broad-band consistency diagnostic only |
| OIDC/MFA/proxy security | Issuer/subject/verified-email and AMR/ACR checks, proxy cookie tests, role-boundary tests, recovery-code lifecycle | Automated regression coverage; live identity-provider tenant and production proxy remain unverified |
| FITS/raster/ZIP uploads | Declared size limits, traversal/symlink/encryption checks, ClamAV fail-closed behaviour and Atheris fuzzing | Automated coverage; independent parser review remains |
| Accessibility semantics and keyboard use | Labels, names, alt text, landmarks, keyboard search, 360px overflow and axe WCAG 2.1 A/AA | Automated checks passed; human review remains |
| Gaia DR3, AllWISE, SIMBAD and CDS resolver | Read-only live smoke workflow | Time-dependent; fixed IRSA sample is not a full provider matrix |

## Remaining acceptance gates

### Scientific review
- Obtain independent qualified astronomy review and named, dated sign-off.
- Investigate GD71/G191B2B D1–D4 ePSF residual/variance flags and GD153/G191B2B D5 flux offsets.
- Validate source isolation, background/variance/covariance, response curves and pipeline-calibrated reference products over a larger sample across epochs, detector zones and brightness levels.

### Security
- Commission an authorized external penetration test covering authenticated IDOR/privilege escalation, SSRF/DNS rebinding, session/CSRF boundaries, parser fuzzing and business-logic abuse.
- Manually triage the two ZAP warnings: query values reflected into form-control state (source uses numeric/date validation and allow-listed selects; browser injection test passes) and non-storable dynamic content (intentional no-store behaviour). These are warnings, not confirmed exploitable findings.
- Verify live IdP tenant, production secrets, proxy trust, Redis fail-closed configuration, storage/bucket policy and network isolation.

### Accessibility
- Conduct human screen-reader, keyboard-only, contrast, zoom/reflow and physical-device testing.

### Operations
- Run deployment preflight against the real staging HTTPS URL and OIDC discovery endpoint.
- Perform authenticated staging login and verify MFA claims, secure cookie flags and role boundaries.
- Configure actual monitoring/alerts, encrypted off-site retention and separate key custody.
- Complete a production-environment restore drill. CI's disposable RustFS/age round-trip is not production disaster-recovery evidence.

## Pillow advisory exception

The dependency audit suppresses only `CVE-2026-137940` under [VULNERABILITY_EXCEPTIONS.md](VULNERABILITY_EXCEPTIONS.md). The upstream source fix is merged, but the official advisory still has no published patched release. The application source is guarded against Pillow ImageMath use. Do not remove the exception until a published release is explicitly confirmed patched and the full audit passes without suppression.

## Current disposition

The latest branch-head automated CI and three-standard bandpass campaigns passed. Repository-level code and automated checks are in good shape, but this is **not yet a scientific certification, independent security audit, human accessibility sign-off or production-readiness approval**. Keep the remaining external and owner-controlled acceptance gates open until their evidence is completed and reviewed.


## Main-branch refresh — 2026-12-26

The current `main` head is `985b892b35e01b67a07567a57f67fb55011e982a` (merge of PR #49). The eight push-triggered workflow runs inspected for this commit completed successfully: CI, CodeQL, secret scan, backup/restore, live SPHEREx validation, live astronomy upstream smoke checks, supply-chain inventory/container scan, and OWASP ZAP passive baseline.

This confirms those automated workflow jobs completed successfully on the current main commit. It does not change the scientific disposition: the live DR1 and CALSPEC results remain diagnostic evidence with review flags, not independent scientific approval. External penetration testing, human accessibility review, live production identity-provider/proxy testing and production backup/restore remain outstanding.

PR #49 is merged; the older PR-branch-head evidence above is retained as historical detail. Do not interpret the older PR SHA as the current release commit.
