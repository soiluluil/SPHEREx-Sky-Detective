# Application QA matrix

## Scope and acceptance boundary

This matrix separates repository automation from scientific acceptance, human accessibility review, independent security testing and operator-owned deployment evidence. Mocked browser fixtures prove defined UI behaviour; they do not prove upstream availability, scientific calibration or production readiness.

## Last fully verified automated baseline

The last complete seven-workflow evidence set was verified on code head `ad955c262155d7a04d371c4296e8451495229c0e` on 25 December 2026:

| Area | Evidence | Status |
|---|---|---|
| Backend tests and security lint | CI [51817782369](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782369): 111 tests passed; Bandit passed; pip-audit passed with one scoped Pillow VEX | PASS on that head |
| Browser end-to-end | CI [51817782369](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782369): 14 Playwright tests passed | PASS on that head |
| CodeQL | [51817782368](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782368) | PASS on that head |
| Secret scan | [51817782160](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782160) | PASS on that head |
| Live SPHEREx/IRSA sample | [51817782385](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782385) | PASS for fixed public sample only |
| Backup/restore | [51817782172](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782172) | PASS for isolated mechanics |
| SBOM / Trivy | [51817782311](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782311) | Workflow passed; artifacts still require reviewer triage |
| OWASP ZAP passive baseline | [51817782245](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782245): 66 PASS, 0 FAIL, 2 WARN | Human triage remains; not a penetration test |
| Compose and ClamAV | CI [51817782369](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782369) | Configuration and clean/EICAR path passed |

**Important:** commits added after `ad955c2` are not covered by that historical run set. The current PR head must pass fresh CI before merge.

## New repository automation added after the verified baseline

The following tests/workflows were added on the current hardening branch. Their first run on the latest head is required before marking them PASS.

| Area | New implementation | Acceptance evidence |
|---|---|---|
| CALSPEC reference SED and live standard campaigns | All three primary white dwarfs have archived six-detector DR1 FITS campaigns; 47 measured fits and 47 bandpass comparisons were re-evaluated against official CALSPEC models and IRSA Cent responses. Results and per-detector residuals are recorded in `SCIENTIFIC_VALIDATION_RESULTS_2026-12-25.md`. | Core-gate and response-curve fixes committed; latest workflow rerun required; independent astronomy sign-off still required |
| Pillow advisory lifecycle | Source guard rejects ImageMath/_imagingmath/lambda_eval use; daily watcher checks official advisory plus a non-yanked PyPI release before opening an upgrade issue | `test_pillow_imagemath_guard.py`, `test_pillow_advisory_watcher.py`, `pillow-advisory-watch.yml` |
| Authenticated object permission | A logged-in view-only administrator cannot edit or publish a known dataset ID | Regression in `test_admin_security_matrix.py`; not a full independent IDOR assessment |
| Upload parser fuzzing | Atheris target covers FITS, raster and ZIP upload validators; 90-second PR fuzz and 15-minute weekly run; corpus/crash artifacts retained | PR run 51821100352 passed: 165,725 executions in 91 seconds; corpus/crash artifact uploaded |
| Accessibility automation | Axe-core WCAG 2.1 A/AA scan added; failed run 51821100294 identified low-contrast daytime text; theme-day muted text palette was darkened in the latest branch commit | Latest-head browser CI rerun still required; human screen-reader/contrast/device review remains separate |
| Deployment preflight and monitor | Operator-triggered preflight plus 15-minute scheduled GitHub Actions monitor check DNS, HTTPS/TLS validation, health JSON, security headers and OIDC discovery | Unit tests pass; owner must set `PUBLIC_BASE_URL` and `OIDC_DISCOVERY_URL` (optional `OIDC_EXPECTED_ISSUER`) and retain successful live runs |

## Application and science coverage

| Area | Evidence / boundary | Status |
|---|---|---|
| Home page, Control Center, API health, coordinate/wavelength validation and detector allow-list | FastAPI route and validation tests | Covered by existing tests |
| ePSF algorithm control | Synthetic FITS fixture with known injected source, WCS pixel solid angles and variance-weighted fit | Synthetic control only |
| SPHEREx DR1 FITS structure | 18 official cutouts, three per detector; IMAGE, BUNIT, WCS, FLAGS, VARIANCE and wavelength metadata checked | Scoped six-detector structural campaign passed; not broad release certification |
| Official ePSF calibration comparison | 18 embedded ePSF tables compared with separately published DR1 calibration zones | 18/18 exact numerical matches in the recorded campaign; empirical isolated-star residual distributions remain open |
| Catalogue SED comparison | 13 2MASS/AllWISE comparisons over overlapping wavelengths | Diagnostic interpolation only; not bandpass-integrated absolute calibration |
| D1–D4 target-fit residuals | Radial profiles, quadrant medians, core-to-wing ratios and normalized fit diagnostics | Triage flags remain; independent astronomy review required |
| OIDC/MFA/proxy security | Issuer/subject/verified-email and AMR/ACR checks, proxy cookie tests, role-boundary tests, recovery-code lifecycle | Automated regression coverage; live identity-provider tenant and production proxy remain unverified |
| FITS/raster/ZIP uploads | Declared size limits, traversal/symlink/encryption checks, ClamAV fail-closed behaviour | Regression coverage; new sustained Atheris workflow awaits first run and triage |
| Accessibility semantics and keyboard use | Labels, names, alt text, landmarks, keyboard search and 360px overflow checks | Existing keyboard/mobile checks passed on the previous baseline; new contrast fix needs latest-head axe verification; human testing remains |
| Gaia DR3, AllWISE, SIMBAD and CDS resolver | Read-only live smoke workflow | Time-dependent; fixed IRSA sample is not a full provider matrix |

## Remaining acceptance gates

### Scientific review
- Confirm real DR1 observation coverage for G191B2B, GD153 and GD71, CALSPEC model pedigree/header and per-detector campaign artifacts; do not infer coverage from the workflow definition alone.
- Complete response-integrated photometry for the actual standard observations using verified detector/sub-channel maps and pipeline-calibrated reference products.
- Investigate D1–D4 residuals across multiple isolated, non-variable standards, detector zones and sky fields.
- Complete empirical isolated-star PSF residual distributions and variance/covariance validation.
- Obtain independent qualified astronomy sign-off. No scientific certification is claimed.

### Security
- Complete the first Atheris PR and weekly runs; triage and minimize any crash corpus.
- Commission an authorized external penetration test covering authenticated IDOR/privilege escalation, SSRF/DNS rebinding, session/CSRF boundaries, parser fuzzing and business-logic abuse.
- Review both historical ZAP warning categories against actual HTML context and cache policy.
- Verify the live IdP tenant, production secrets, proxy trust, Redis fail-closed configuration and storage/network policy.

### Accessibility
- Pass the latest-head axe WCAG 2.1 A/AA browser audit after the daytime contrast palette remediation.
- Conduct human screen-reader, keyboard-only, contrast and physical-device testing (including mobile and zoom/reflow).

### Operations
- Run the new deployment preflight against the real staging HTTPS URL and OIDC discovery endpoint.
- Perform an authenticated staging login and verify MFA claims, secure cookie flags and role boundaries.
- Configure actual monitoring/alerts and encrypted off-site retention with separate key custody.
- Complete a production-environment restore drill. CI's disposable RustFS/age round-trip is not production disaster-recovery evidence.

## Pillow advisory exception

The current dependency audit suppresses only `CVE-2026-137940` under [VULNERABILITY_EXCEPTIONS.md](VULNERABILITY_EXCEPTIONS.md). The upstream fix is merged in commit `f1d7ae1`, but the official GitHub advisory still lists no patched release and Pillow 13.1.0 remains unreleased. The application source is guarded against use of Pillow ImageMath. Do not remove the exception until a published release is explicitly confirmed patched by the advisory and the full audit passes without suppression.

## Current disposition

Repository automation has been expanded. Atheris fuzzing passed (165,725 executions); the previous CI run found a coordinate expectation test failure and daytime contrast violations, both corrected in the branch. The live CALSPEC artifacts cover all six detectors for all three standards, with 47 measured fits and bandpass residuals; independent astronomy sign-off remains incomplete. External penetration testing, human accessibility review, authenticated production OIDC verification, owner-controlled DNS/TLS/monitoring and production off-site backup/restore remain operator/external tasks. Require fresh CI on the exact latest head before merge.
