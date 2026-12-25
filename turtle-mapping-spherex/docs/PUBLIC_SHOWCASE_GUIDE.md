# Public showcase and portfolio guide

> This guide prepares the project for a credible public presentation. It does not claim that a public demo, walkthrough video, accessibility audit or production deployment already exists.

## 1. Showcase principles

- Demonstrate real application behaviour, not mock data presented as live science.
- Keep the existing four interface screenshots; label illustrative metadata clearly.
- Never expose credentials, private uploads, admin accounts, internal endpoints or personal data.
- Keep scientific language conservative: candidate detections and tracklets are not confirmed discoveries.
- Add a public demo URL only after deployment, security and operational checks have passed.

## 2. Recommended walkthrough (3–5 minutes)

1. **Project overview (20–30 sec):** explain the problem, SPHEREx context, and independent-project disclaimer.
2. **Real observation search (45–60 sec):** show the selected release, detector, coordinates/object query and the actual archive response.
3. **FITS investigation (45–60 sec):** open the retrieved frame, show image metadata, units, WCS and provenance.
4. **One analysis workflow (60–90 sec):** demonstrate one reproducible operation such as source detection, aperture spectrum extraction, image difference or stacking.
5. **Scientific caveats (20–30 sec):** show candidate status, limitations, uncertainty and validation status.
6. **Engineering overview (20–30 sec):** show architecture, test automation, data-source fallback and security boundaries.

For every recording, capture the application version/Git SHA and distinguish live archive data from fixtures or illustrative screenshots.

## 3. Asset capture checklist

| Asset | Target | Acceptance |
|---|---|---|
| Desktop screenshots | 1440px-wide and one common laptop viewport | Current running build; no clipped UI or placeholder credentials |
| Mobile screenshots | 390px-wide and 430px-wide | Navigation, canvas, tables and controls remain usable |
| Walkthrough video | 3–5 minutes, captions or transcript | Real end-to-end workflow; no unsupported science claims |
| Architecture visual | Existing architecture diagram plus data flow | Matches current code and external service boundaries |
| Validation example | Sanitized report excerpt | Includes provenance, checksum, method, limitations and result status |
| Security summary | Sanitized control summary | Clearly distinguishes automated scans from independent review |
| Demo URL | Only after gated deployment | HTTPS, monitored, approved public data and issue/feedback route |

## 4. Suggested README presentation order

1. Project name, concise one-sentence purpose and workflow badges.
2. Clear independent-project / not-NASA-endorsed disclaimer.
3. Short demo video or walkthrough link (when available).
4. Four existing application screenshots with descriptive alt text.
5. Key capabilities and scientific limitations.
6. Quick start and supported runtime requirements.
7. Architecture and data-flow links.
8. Automated verification evidence and latest main commit.
9. Scientific validation status and report links.
10. Security posture, external-review status and deployment caveats.
11. Data sources, attribution, license and contribution path.

## 5. Publication checklist

- [ ] Capture screenshots from the current running application; preserve existing showcase images until replacements are reviewed.
- [ ] Record desktop and mobile walkthroughs from a tested build.
- [ ] Include captions/transcript and keyboard-visible interactions.
- [ ] Verify all screenshot paths, links, alt text and README rendering.
- [ ] Confirm all shown data are public, synthetic or explicitly approved.
- [ ] Remove visible secrets and personal data from capture frames.
- [ ] Add a public demo URL only after production gates are signed off.
- [ ] Provide an issue/feedback path and a short known-limitations section.
- [ ] Re-check the README after every release so workflow evidence and tested commit stay current.

## 6. Current status

| Item | Status |
|---|---|
| README purpose, features, setup, license and disclaimers | Present |
| Four existing interface showcase screenshots | Present; labelled illustrative |
| Architecture and scientific method documentation | Present |
| Latest main-branch workflow evidence | Present; see README |
| Current desktop/mobile screenshots from running deployment | Pending |
| Screen-recorded real workflow walkthrough | Pending |
| Independent scientific validation report | Pending |
| Independent security review summary | Pending |
| Public demo and uptime monitoring | Not claimed / pending |

Do not replace the existing screenshots or remove project features as part of this showcase work. Add new assets alongside the existing set, review them, then update links only when the new assets are verified.
