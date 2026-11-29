# NVIP Implementation Roadmap

**Baseline start:** 16 October 2026 (proposed). **Academic MVP target:** 3 December 2026. **Final evidence/demo target:** 24 December 2026. These dates are **suggested planning assumptions** rather than deadlines present in the source PDF; the administrator should confirm capacity, cloud access, and academic submission date. Scope is intentionally staged to avoid promising 13 production-grade features in ten weeks.

## 1. Planning principles

- Deliver **two genuinely working scientific flows** before breadth: image time comparison + explainable exoplanet candidate prioritization.
- The **source feasibility gate** controls further work. The hardest unknowns are same-area temporal images, usable light-curve labels and candidate joins, not writing web screens.
- Use the source PDF's **five implementation phases** (foundation, processing, AI, serving/analytics, integration/validation) and the detailed notes' 13 implementation feature IDs.
- Keep cloud architecture faithful to the proposal; a local-first demo is acceptable while cloud costs and permissions are being approved, **but cloud completion cannot be claimed without Azure evidence**.
- Owners build and peer-review through PRs. Only the administrator merges into protected `main`.

## 2. Calendar and milestone acceptance

| Week / phase | Dates (2026) | Specific outcome | Gate / evidence |
|---|---|---|---|
| **W0: Align** | **Fri 16 Oct** | All five read the PDF and detailed 13 features; assign branches; identify unresolved questions and risks. | Admin records agreement on boundaries and GitHub policy. |
| **W1: Foundation / source feasibility** | **16–22 Oct** | Source searches + working downloads, image-pair checks, candidate/LC ID joins, trusted education/science references; architecture/schema v0.1. | **G1: Source registry and first sample dataset approved by Thu 22 Oct.** |
| **W2: Foundation / contracts** | **23–29 Oct** | Unified metadata schema, data-quality rubric, Bronze manifests, data dictionary, ingestion prototypes, UI/API payloads. | **G2: Approved interface contract and reproducible sample ingestion.** |
| **W3–W4: Domain processing** | **30 Oct–12 Nov** | Silver/Gold sample tables; image registration/comparison; Kepler/TESS time/flux preparation; candidate explorer skeleton; accessible guided views. | **G3: Two traceable, working domain pipelines with tests.** |
| **W5–W6: AI models** | **13–26 Nov** | Baseline change detection; leak-safe light-curve ML training/metrics; model registry/manifests; scientifically bounded research-priority scoring. | **G4: Independent validation and uncertainty documented.** |
| **W7: Serving & analytics** | **27 Nov–3 Dec** | Versioned API/SQL outputs, basic web demo and Power BI sample views where available; both MVP flows connected. | **G5: Integrated academic MVP demo by 3 Dec.** |
| **W8–W9: Product quality** | **4–17 Dec** | Assistant with citations, basic workspace, export, student path, WCAG-inspired audit; improve demos; fix important defects. | **G6: Reproducible user journeys and acceptance tests.** |
| **W10: Final validation** | **18–24 Dec** | End-to-end regression, science review, cloud/cost notes, complete docs/demo recording and admin sign-off. | **G7: Freeze and final handoff by 24 Dec.** |

**Team scheduling note:** W0 is the initial kickoff day and overlaps W1. If the team cannot work over weekends or has an academic submission earlier than 24 December, move milestones and reduce stretch scope rather than removing safety gates.

## 3. Parallel engineering lanes and dependencies

| Owner / file | Week 1 evidence (due 22 Oct) | W2–W4 build | W5–W7 integration | W8–W10 polish |
|---|---|---|---|---|
| **Fares Hesham** · [Fareshesham.md](research/fares-hesham/Fareshesham.md) · **F1, F2** | 2+ candidate NASA general datasets; one structured CSV/API proven; column dictionary, profile and source registry | Build profiling/quality & reproducible preparation to shared Silver/Gold; chart rules | Provide APIs/data marts and Power BI-ready sample; resolve schema mismatches | Performance, edge-case tests, data docs |
| **Hassan Gebril** · [Hassan.md](research/hassan-gebril/Hassan.md) · **F3–F5** | One viable NASA image source; **same-location two-dates sample**; record required metadata | Image index, comparison modes, registration diagnostics and annotation contract | CV change baseline + reviewable overlays; Visual Explorer demo | False-change analysis, reliability, UX collaboration |
| **Fares Ahmed** · [FaresAhmed.md](research/fares-ahmed/FaresAhmed.md) · **F6, F8** | Kepler/TESS candidate catalogs, joins/units/status and ranking inputs | Candidate Silver/Gold, searchable catalog, initial transparent priority scheme | Consume **Zeina's** confidence output when ready; scoring explanation and missing data | Sensitivity, expert ranking review, integrate student explanations |
| **Zeina Emad** · [Zeina.md](research/zeina-emad/Zeina.md) · **F7** | Real Kepler/TESS LCs, `time`/`flux`/quality, label and false-positive evidence, candidate join | Normalization, features, leakage-safe split, simple baseline | Evaluate imbalanced ML; calibration and provenance; publish frozen contract to Fares Ahmed | Robustness/ablation and scientific notes |
| **Shahd Usama** · [Shahd.md](research/shahd-usama/Shahd.md) · **F9–F13** | Authoritative knowledge sources, learning resources and cited lunar resource assumptions | Design assistant grounding, learning journey, accessibility specification, UX/API contract | Grounded assistant prototype, basic save/export and coordinated integrated UI | Audit accessibility, harden answers, student walkthrough; simulator only if capacity |

### Explicit dependencies

```mermaid
flowchart LR
    Q[Fares Hesham: shared metadata / quality] --> I[Hassan: image products]
    Q --> E[Zeina: standardized LC data]
    Q --> C[Fares Ahmed: catalog data]
    E --> P[Fares Ahmed: confidence-aware priority]
    I --> U[Shahd: image assistant / workspace]
    P --> U
    U --> D[Integrated web journeys]
    I --> D
    P --> D
```

**Deadline-sensitive integration agreement:** by **29 Oct**, every lane must publish proposed schema + two sample payloads; by **12 Nov**, change shared contracts only via reviewed PR; by **26 Nov**, Zeina supplies confidence results and Fares Ahmed supplies priority integration. If unavailable, use a **clearly labeled fixture** for interface testing, never as scientific evidence or scored result.

## 4. Scope management / MoSCoW

| Level | Work | Rationale |
|---|---|---|
| **Must — MVP** | F1 dataset browse/profile; F2 basic preparation/charting; F3 same-area visual compare; F4 defensible change baseline; F5 single-user annotations; F6 candidates; F7 measured confidence baseline; F8 transparent priority; minimal accessibility F13 | Both science stories work with source lineage. |
| **Should — if feasible after G5** | F9 evidence-grounded Q&A for fixed tasks; F10 learning mode/guided analysis; F11 save/reopen; F12 one reliable export; richer F13 | Raises educational usefulness without distorting science. |
| **Could — post-MVP** | Full research collaboration/multi-tenancy; large-batch pipelines; production RAG and voice controls; comprehensive PDF reports; F10 lunar simulator with validated assumptions; advanced CV/embeddings | High cost/effort and dependency on platform maturity. |
| **Not assumed now** | Proven habitability, confirmed exoplanet discovery, planetary mission dynamics as real simulation, real-time archive coverage, enterprise security/SLA or monetization | Not substantiated by current source research. |

**F13 is never postponed wholesale**: basic keyboard access, labels, text alternatives, focus and color-independent charts apply to every MVP screen. More expensive voice/TTS options can follow.

## 5. Definition of Done (any PR)

- Scope matches one issue and the named owner's branch; linked acceptance criteria are checked.
- Actual test/sample evidence and source URLs are attached where science data is involved.
- Data dictionary, units, timestamps, missing fields, errors and assumptions are documented.
- Reproducible run commands + tests; no secrets / big raw files; changes pass applicable CI.
- Cross-module schema changes are acknowledged by consumers before admin review.
- User-visible scores include science limitations; UI works by keyboard for touched flows.
- Codex implementation and Antigravity UX/integration review completed where applicable; conflicts resolved by owner.
- Admin approves and **alone performs the merge**. PR approval and merge are **separate** decisions.

## 6. Critical risks and conditional actions

| Risk | Early warning | Response / owner |
|---|---|---|
| No reliable overlapping NASA imagery | Same-area pairs are different footprints/quality or missing dates | Hassan selects alternative NASA source or reduces comparison to validated case; block change claims. |
| Candidate/light-curve IDs cannot join | Mismatched mission IDs, duplicate/ambiguous star references | Fares Ahmed + Zeina document mapping with tests; avoid false links. |
| Exoplanet ML label leakage | Repeated star appears across train/test or labels derived from predictors | Zeina rebuilds splits/features and reruns baseline before claiming performance. |
| High model error / weak calibration | PR-AUC baseline poor or probabilities uncalibrated | Show raw uncalibrated score with warning, not false 96% confidence; prioritize review. |
| Azure access/cost limits | Unapproved credentials, budget, compute quotas | Demo with reproducible local prototype; keep Azure deployment as blocked milestone. |
| Overloaded student/AI features | 5 advanced features competing for one lane | Shahd sequences F13 baseline → guided F10 → limited F9/F11/F12; simulator stretch. |
| Uncontrolled concurrent agent edits | Conflicts, untraceable commits or cross-branch changes | One worktree/one owner for a file; use explicit handoff issue; enforce branch restrictions. |

## 7. Meetings, board, release cadence

- **Daily asynchronous update** in each GitHub issue: completed, evidence, next action, blocker and ETA (no need for unnecessary meetings).
- **Twice-weekly short integration review** during W2–W7 with interface consumers present.
- **Weekly demo** with actual source-backed artifacts; label mocked screens explicitly.
- Labels suggested: `source-validation`, `data-engineering`, `imagery`, `exoplanets`, `ml`, `student-ux`, `accessibility`, `blocked`, `contract-change`, `needs-admin`.
- Release tag proposal: `v0.1-source-gate`, `v0.2-domain-demo`, `v0.3-academic-mvp`, `v1.0-final-academic-demo` (not created yet).

## 8. Admin's decision checklist

- [ ] Confirm the proposed dates and academic submission date.
- [ ] Name the single GitHub admin/merger and provide GitHub usernames of all five engineers.
- [ ] Decide repository visibility and whether organization-level push restrictions are supported.
- [ ] Confirm Azure tenant/subscription and small research budget (or mark local-only).
- [ ] Approve dataset source suitability on 22 October.
- [ ] Confirm API/metadata contracts by 29 October.
- [ ] Refuse scientific claims without held-out evidence and provenance.
- [ ] Merge only PRs passing checks and explicit review.

**Traceability:** source PDF pp. 5–11 (shared Azure pipeline, medallion, MLOps, MVP, five phases, risks) + detailed `Nasa Features.md` for the 13 feature IDs. Exact dates, MVP split and branch/agent procedures are **proposed management decisions**.
