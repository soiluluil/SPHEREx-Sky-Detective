# Application QA matrix

## Scope and acceptance boundary

This matrix separates repository-level automated evidence from scientific acceptance, manual accessibility review and operator-owned deployment evidence. Mocked browser fixtures prove defined UI behaviour; they do not prove upstream availability or scientific calibration.

## Latest automated evidence

Verified against PR #49 head `ad955c262155d7a04d371c4296e8451495229c0e` on 25 December 2026.

| Area | Latest evidence | Status |
|---|---|---|
| Backend tests and security lint | CI run [51817782369](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782369): 111 tests passed; Bandit passed; pip-audit passed with one explicitly documented Pillow VEX exception | PASS, with VEX |
| Browser end-to-end | CI run [51817782369](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782369): 14 Playwright tests passed, including keyboard search, mobile overflow, hostile deep-link values and MFA recovery-code affordance | PASS |
| CodeQL | [Run 51817782368](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782368) | PASS |
| Secret scan | [Run 51817782160](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782160) | PASS |
| Live SPHEREx/IRSA sample | [Run 51817782385](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782385) | PASS for the fixed sample only |
| Backup/restore drill | [Run 51817782172](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782172): isolated PostgreSQL, local files and S3-compatible object restore | PASS for automated mechanics; not production DR |
| Supply-chain inventory | [Run 51817782311](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782311): CycloneDX SBOMs and Trivy HIGH/CRITICAL container scan | PASS for workflow execution; review generated inventory before release |
| OWASP ZAP passive baseline | [Run 51817782245](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782245): 66 PASS, 0 FAIL, 2 WARN | PASS with two findings requiring human triage; not a penetration test |
| Docker Compose configuration | CI run [51817782369](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782369): local, object-storage and production configuration validation | PASS for static/config validation; not a deployed service |
| ClamAV integration | CI run [51817782369](https://github.com/soiluluil/SPHEREx-Sky-Detective/actions/runs/51817782369): clean fixture accepted and EICAR test signature rejected | PASS for tested scanner path |

## Application and science coverage

| Area | Evidence / boundary | Status |
|---|---|---|
| Home page, Control Center, API health, coordinate/wavelength validation and detector allow-list | FastAPI route and validation tests | Covered |
| ePSF algorithm control | Synthetic FITS fixture with known injected source, WCS pixel solid angles and variance-weighted fit | Synthetic control only; calibrated reference-catalogue validation remains open |
| SPHEREx DR1 FITS structure | 18 official cutouts, three per detector; IMAGE, BUNIT, WCS, FLAGS, VARIANCE and wavelength metadata checked | Scoped six-detector structural campaign passed; not broad release certification |
| Official ePSF calibration comparison | 18 embedded ePSF tables compared with separately published DR1 calibration zones | 18/18 exact numerical matches in the recorded campaign; empirical isolated-star residual distributions remain open |
| Catalogue SED comparison | 13 2MASS/AllWISE comparisons over overlapping wavelengths | Diagnostic interpolation only; not bandpass-integrated absolute calibration |
| D1–D4 target-fit residuals | Radial profiles, quadrant medians, core-to-wing ratios and normalized fit diagnostics | Triage flags remain; independent astronomy review required |
| OIDC/MFA/proxy security | Issuer/subject/verified-email and AMR/ACR checks, proxy cookie tests, role-boundary tests, recovery-code lifecycle | Automated regression coverage passed; live identity-provider tenant and production proxy remain unverified |
| IRSA URL / SSRF boundary | Exact HTTPS host/path validation, credentials and traversal rejection, redirects disabled | Regression coverage passed in latest CI |
| FITS/raster upload bounds | HDU, axis, pixel and expanded-size preflight plus raster dimension limits | Regression coverage passed in latest CI; fuzzing remains external/manual |
| ZIP upload safety | Reject traversal, symlinks, encrypted entries, oversized entries and extreme compression ratios; never extract archive contents | Regression coverage passed in latest CI |
| Malware scanner failure behaviour | Fail-closed unavailable-scanner tests plus real daemon clean/EICAR integration | Automated coverage passed |
| Deep-link injection and accessibility semantics | Typed query validation; labelled controls, named buttons, image alt, main landmark and primary heading checks | Automated checks passed; human assistive-technology review remains open |
| Keyboard-only primary search and mobile overflow | Playwright keyboard flow and 360px viewport overflow check | Automated checks passed; physical-device review remains open |
| Gaia DR3, AllWISE, SIMBAD and CDS name resolver | Read-only live smoke workflow | Availability is time-dependent; this PR's fixed IRSA sample is not a substitute for a full provider matrix |
| Redis worker execution and recovery | Compose/config checks and backup drill | Full deployed multi-worker acceptance remains open |
| Desktop/mobile visual evidence | Playwright fixture screenshots and walkthrough artifact | Automated fixture evidence only; not live-data or accessibility sign-off |

## Remaining acceptance gates

### Scientific review

- Validate bandpass integration using vetted high-resolution reference-star SEDs, verified detector/sub-channel mapping and pipeline-calibrated photometry.
- Investigate D1–D4 residuals across multiple isolated, non-variable stars, detector zones and sky fields.
- Complete empirical isolated-star PSF residual distributions and variance/covariance validation.
- Obtain independent qualified astronomy sign-off. Structural tests and diagnostic scripts are not scientific certification.

### Security and accessibility review

- Commission an authorized external penetration test covering authenticated IDOR/privilege escalation, SSRF/DNS rebinding, session/CSRF boundaries, upload parser fuzzing and business-logic abuse.
- Review the two ZAP warning categories against the actual HTML context and cache policy; retain evidence of disposition.
- Perform human screen-reader, contrast, keyboard and physical-device testing.
- Review live OIDC tenant configuration, production secrets, proxy trust, Redis rate limits and storage/network policies.

### Operator-owned deployment evidence

- Verify host, DNS, TLS, monitoring, alerting and incident response in the actual deployment.
- Configure encrypted off-site backup retention and complete a production-environment restore drill.
- Verify real object-storage credentials, bucket policies, network ACLs and worker behaviour in the target environment.
- Local Windows Docker Desktop validation requires the owner's machine or a provisioned Windows runner. Public demo deployment remains deliberately deferred.

## Dependency advisory exception

The current dependency audit suppresses only `CVE-2026-137940` under the scoped VEX in [VULNERABILITY_EXCEPTIONS.md](VULNERABILITY_EXCEPTIONS.md). Pillow 13.0.0 is the latest published release as of 25 December 2026; 13.1.0 is the upstream patched version but is not yet available on PyPI. The application source has no `PIL.ImageMath` usage. This is a temporary, narrowly scoped exception—not a claim that Pillow 13.0.0 is generally patched. Recheck after the scheduled upstream release, upgrade, remove the suppression and rerun all checks.

## Current disposition

Repository-level automated checks on PR #49 head are green. Phase 2 is **not complete**: independent science sign-off, external penetration testing, manual accessibility review, live provider/deployment verification and production backup/restore evidence remain outstanding. Do not describe the project as independently audited, scientifically certified or production-deployed based only on these automated results.
