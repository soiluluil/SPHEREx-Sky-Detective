# Release and versioning guide

This document defines the project-owner release procedure for SPHEREx Sky Detective. A Git tag, a GitHub Release, a passing CI run and a published container image are separate pieces of release evidence; do not treat one as proof that the others exist.

## Versioning

- Use semantic version tags: `vMAJOR.MINOR.PATCH` (for example, `v1.1.0`).
- Keep release notes in [CHANGELOG.md](CHANGELOG.md) and summarize user-visible changes, fixes, known limitations and migration notes.
- Do not overwrite or move an already published version tag. Publish a new patch/minor/major version instead.
- Keep the repository version, README setup instructions, release notes and container metadata consistent.

## Pre-release checklist

- [ ] Start from an up-to-date `main` branch and record the exact commit SHA.
- [ ] Review all merged pull requests and confirm no unintended files, secrets, local data or generated artifacts are included.
- [ ] Confirm required CI checks pass on the exact release commit: backend tests/security scan, browser E2E, Compose validation, ClamAV integration, backup/restore, CodeQL, secret scan and supply-chain inventory.
- [ ] Review dependency-audit and Trivy/SBOM reports; document accepted advisories rather than silently ignoring them.
- [ ] Run the documented installation path and a production-style container startup smoke test in an isolated local/CI environment. This is not a public deployment.
- [ ] Review the scientific validation status and include its current limitations in the release notes. Software CI is not scientific certification.
- [ ] Review the security posture. Do not claim independent penetration testing or certification unless a dated independent report exists.
- [ ] Verify README links, screenshot assets, licence, NOTICE, dependency register and release documentation.
- [ ] Confirm the public demo status accurately. A demo is optional and must not be described as available until deployment and operational checks pass.

## Publishing a release

1. Merge the release-ready changes through the repository's protected-branch PR process.
2. Re-check the latest `main` commit and its required status checks.
3. Update [CHANGELOG.md](CHANGELOG.md) with the release date, scope, notable changes and known limitations.
4. Create an annotated Git tag from the verified commit, for example:

   ```bash
   git checkout main
   git pull --ff-only
   git tag -a vX.Y.Z -m "SPHEREx Sky Detective vX.Y.Z"
   git push origin vX.Y.Z
   ```

5. Create a GitHub Release for that exact tag. Include concise notes, installation guidance, compatibility notes and links to the scientific/security evidence. Attach only verified, reproducible release assets; do not upload credentials, private observations or unreviewed CI artifacts.
6. Confirm the tag and GitHub Release point to the intended commit and that the release workflow completed.

## Container publication

The `.github/workflows/publish-container.yml` workflow runs only for tags matching `vMAJOR.MINOR.PATCH`. It validates the tag before building and publishes the following GHCR tags from the same image digest:

- `ghcr.io/soiluluil/spherex-sky-detective:MAJOR.MINOR.PATCH`
- `ghcr.io/soiluluil/spherex-sky-detective:MAJOR.MINOR`
- `ghcr.io/soiluluil/spherex-sky-detective:MAJOR`
- `ghcr.io/soiluluil/spherex-sky-detective:latest`

The workflow builds and publishes an image only; it does not deploy the application or create a public demo. After a future intentional release, verify the package page, all expected tags, shared digest, architecture and pullability before documenting the image as available. A Git tag alone is not proof that publication succeeded.

## Post-release verification

- [ ] Open the GitHub Release page and verify tag, commit, notes and assets.
- [ ] Verify the semver, minor, major and latest package tags all resolve to the expected image digest.
- [ ] Pull and start the published container in an isolated test environment using the documented configuration.
- [ ] Run health, authentication, archive sample and upload/scanner smoke checks in that test environment.
- [ ] Verify backup creation and perform a restore drill according to the operations runbook.
- [ ] Record the workflow run URLs, image digest, test time and known issues.
- [ ] If a release regression is found, publish a new corrected version; do not rewrite a public release tag.

## Current release baseline

- Published GitHub release: `v1.0.0` (2026-12-19).
- Changelog coverage: initial `1.0.0` entry plus an `[Unreleased]` section; no `v1.1.0` tag or published release has been created.
- Public demo: not deployed; intentionally deferred.
- Production deployment: intentionally out of scope for the current repository-only project.
- Scientific validation: the live DR1 campaign is `PASS_WITH_REVIEW_FLAGS`; independent scientific validation remains outstanding.
- Independent penetration test: not performed.
- Container publication: the workflow is configured for future semantic-version tags; do not claim a new image exists until its workflow and digest have been verified.
