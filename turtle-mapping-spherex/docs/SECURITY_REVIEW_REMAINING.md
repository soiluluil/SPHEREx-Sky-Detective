# Security review: remediation status and external-review gates

**Assessment type:** code-assisted repository review, not an independent penetration test.

## Controls already present in the repository

- Random per-process fallback for session signing when no configured secret is supplied; production must still provide a stable secret.
- HTTP-only/SameSite session cookies and security response headers.
- Argon2id password hashing and TOTP support for administrator accounts.
- Rate limiting on selected public preview endpoints, with Redis fail-closed support when explicitly enabled.
- Fixed IRSA host/path validation for archive cutout URLs and redirects disabled in the archive client.
- Upload type/size validation, private storage/quarantine controls, and malware scanning in the production Compose path.
- Bandit, pip-audit (with one documented temporary Pillow advisory exception), and CodeQL Python/JavaScript workflows.
- Security threat model and regression tests for Redis rate-limit outage behavior.

## Remaining work before calling this a complete security review

| Area | Remaining evidence |
|---|---|
| Authentication/session | Verify production secret provisioning/rotation, logout invalidation, CSRF posture, cookie flags behind the actual proxy, TOTP recovery and abuse paths. |
| Authorization | Negative tests for every admin route and role boundary; prove no IDOR or privilege escalation across all object/job/admin endpoints. |
| Uploads | Malformed/polyglot FITS and image fuzzing, decompression/resource exhaustion, scanner timeout/fail-closed tests, archive extraction traversal tests. |
| SSRF | Test redirects, DNS rebinding, IPv4/IPv6 literals, alternate encodings, proxy environment variables and all outbound URL-taking code paths. |
| Rate limiting | Verify production Redis configuration sets fail-closed, trusted proxy/client IP handling, per-account quotas, and multi-worker consistency. |
| Dependencies/containers | Resolve the temporary Pillow advisory exception when upstream fix exists; scan built images by digest, pin base images, produce SBOM and scan OS packages. |
| Operations | Verify secrets/log redaction, bucket policies, network isolation, alerting and incident response against the deployed environment. |
| Independent review | External tester must record exact commit, scope, tools, findings, severity, reproduction evidence, remediation and retest. |

## Release gate

Do not state that the application passed a penetration test or independent security audit until a qualified third party has tested the deployed environment and supplied a report. Automated scanners and this self-assessment are supporting evidence only.


## External review execution package

The controls listed above are implementation claims and repository evidence, not a third-party verdict. Before requesting an assessment, prepare an isolated staging deployment and a reviewer-safe evidence bundle using [Independent Security Review Package](INDEPENDENT_SECURITY_REVIEW_PACKAGE.md).

Minimum review deliverables:

- Written authorization, scope, test window, staging URLs and emergency contact.
- Exact Git commit, container image digest, deployment configuration class and test account roles (never share production secrets).
- Test plan and tool/version inventory, including manual authorization and business-logic testing.
- Findings with severity, affected component, reproducible steps, impact, evidence and recommended remediation.
- Retest results tied to remediation commits and a final signed report.
- Explicit exclusions and residual risks.

Do not run destructive, high-volume or intrusive tests against public NASA/IRSA services or any third-party endpoint. Test application-controlled staging surfaces and use mocks/fixtures for upstream services unless the service owner has explicitly authorized testing.

### Evidence register

| Review item | Status | Evidence / owner |
|---|---|---|
| Repository self-assessment and threat model | Available; not independent | This document and SECURITY_THREAT_MODEL.md |
| Automated CodeQL / secret scan / dependency audit | Main-branch CI runs passed; not a penetration test | Link exact run IDs from README |
| Production authentication and session configuration | Pending deployment evidence | Operator to attach sanitized configuration evidence |
| Admin role/IDOR negative test matrix | Pending full test evidence | Independent reviewer |
| FITS parser/upload fuzzing and scanner fail-closed behavior | Pending staging evidence | Independent reviewer |
| SSRF, proxy and DNS-rebinding assessment | Pending staging evidence | Independent reviewer |
| Container/SBOM/image-digest review | Pending | Reviewer and release engineer |
| Independent penetration test and retest | Not performed | Qualified third party |

The release gate remains closed until a qualified independent reviewer has tested the agreed deployed scope and issued a report. Do not describe the product as independently audited or penetration-tested before then.
