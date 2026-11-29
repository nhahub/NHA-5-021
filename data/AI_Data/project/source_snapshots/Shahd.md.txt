# Shahd Usama — AI Knowledge, Learning, Workspace, Exports & Accessibility

**Owner:** Shahd Usama Kassem Awad  
**Branch:** `shahd-usama` (**only this engineer writes to this branch**)  
**Features:** **9 — AI Research Assistant; 10 — Student Experience; 11 — Research Workspace; 12 — Reports & Export; 13 — Accessibility**  
**Source validation deadline:** **22 Oct 2026 (proposed)**  
**Dependencies:** Fares Hesham (datasets), Hassan (image compare/annotations), Fares Ahmed + Zeina (candidate explanations and light-curve scores).  
**Core references:** *Nasa Features.md*, Features 9–13; proposal PDF pp. 3, 7–10.

## Your mission

Design and progressively deliver the **student/researcher experience** over NVIP's scientifically validated results. Lead **trusted educational/AI knowledge research**, an evidence-grounded assistant, guided learning, saved research, basic reporting, and cross-cutting accessibility. Your five features cover a much wider surface than any other lane; deliver a safe, narrow academic MVP first.

## W1 — Trustworthy science content and simulator assumptions

Research **authoritative material** before implementing AI responses:

1. NASA and archive-produced introductions to exoplanets, Kepler, TESS, transit analysis, light curves, mission/instrument descriptions and data interpretation.
2. Student-friendly materials explaining units, source quality, scientific uncertainty, false positives, image comparison, and research ethics.
3. Reference values for a **lunar base mission simulator** (proposed scenario from detailed notes: **4 astronauts for 30 days**). Seek **cited engineering assumptions/ranges** for water, oxygen, food, electricity/power, payload mass, budgets, resource recycling and environmental hazards. Separate *published reference values*, *pedagogical assumptions* and *invented game parameters*; never imply the simulator is a validated mission-design tool.
4. Source format/license/attribution, last accessed date, scientific authority and stable URL for each text or data asset. Verify a few actual downloadable pages/records.
5. Proposed permitted knowledge set and citation retrieval schema: `document_id`, title, institution/author, publication/version, URL, retrieval date, passage id, and disclaimer/uncertainty.
6. Map expected assistant questions to required **real NVIP outputs** (dataset profile, image pair/source, candidate evidence, score, missingness) and decide when “insufficient evidence” is required.
7. Write `research/shahd-usama/knowledge-and-simulator-sources.md` using the source template with a bibliography, tested access and metadata. If simulator input values cannot be well sourced, **defer simulator** rather than inventing authoritative NASA data.

Possible **research starting points** (validate specific pages): [NASA Science](https://science.nasa.gov/), [NASA Exoplanet Exploration](https://science.nasa.gov/exoplanets/), [NASA TESS](https://science.nasa.gov/mission/tess/), [NASA Moon to Mars](https://www.nasa.gov/moontomars/), and NASA Space Apps challenge source links.

**Deliver by Thu 22 Oct:** a vetted knowledge-source shortlist, authority/licensing notes, accessible educational entry points, assistant retrieval/citation plan and a cited **assumption register** (or explicit missing evidence) for lunar resources.

## Deliver in the correct order

### Feature 13 — Accessibility: MVP baseline from the beginning

- Semantic headings, labels and alt text; full keyboard access; visible focus; no keyboard traps.
- Color-independent chart encodings, sufficient text/chart contrast, readable typography/font zoom.
- Screen reader labels for filters, chart summaries, image comparison modes, dialog/annotation actions and dynamic AI updates.
- Plan voice commands and text-to-speech as **later enhancement**, not a prerequisite to start accessible design.
- Acceptance test: keyboard-only user can navigate an actual end-to-end scientific journey. Use current WCAG principles as design goals, but do not claim compliance without audit.

### Feature 10 — Student Learning Mode / Guided Analysis

1. A newcomer sees plain-language explanations of datasets, columns, units, mission origins, missingness and limitations.
2. Guided route: choose dataset → inspect → prepare → visualize → interpret. Use actual Fares Hesham outputs.
3. Explain transit dips versus confirmed planets and scores versus habitability using Fares Ahmed/Zeina evidence.
4. Optional AI Tutor receives retrieved evidence and respects user knowledge level; does not invent values/measurements.
5. **Lunar Mission Simulator** (stretch): mission brief for **4 people / 30 days**, resources (water, oxygen, power, food, payload mass/budget), choices and consequences. Every assumption has source, unit and declared simplification. Prefer a deterministic, auditable educational ruleset before any AI-generated scenarios.

### Feature 9 — AI Research Assistant (bounded, grounded)

Support first a few explicit questions, grounded in the platform:

- “What does this NASA dataset contain, and how complete is it?”
- “What changes were flagged between these two images, and what uncertainty exists?”
- “Why does this candidate have higher research priority than another?”
- “What evidence is still missing, and what should a researcher check next?”

Requirements: retrieval/tool use only from **approved source registry + NVIP products**, visible citations, no fabricated NASA rows, time/units shown, permission-aware access, prompt-injection-resistant treatment of untrusted text, clear “unknown” behavior and research idea suggestions labeled as ideas. **RAG/LLM vendor selection is not fixed by the proposal** and needs cost/retention review.

### Feature 11 — Research Workspace

MVP: one signed-in/research-session user can save and later reopen references to datasets, analyses, annotations, candidate bookmarks and results **with version identifiers**. Specify ownership/visibility. Collaboration across researchers/universities is **post-MVP** unless authentication, access checks and tenant isolation are demonstrably implemented.

### Feature 12 — Reports & Export

MVP: export one source-cited report or CSV/JSON snapshot containing dataset/candidate/image IDs, chart or analysis links, input/model versions, timestamps and limitations. PDF generation/presentation-style reports are follow-on work after verifying the base export and authorization. Respect image/data licenses and attribution.

## Interfaces and evidence Shahd must publish

- `knowledge_document` data dictionary with citation and access rights.
- `assistant_query` input/output contract with `answer`, `cited_source_ids`, `dataset_version`, `known_limitations`, `missing_evidence`, `next_steps`.
- `workspace_item` object with owner, resource ref, version, created date and visibility, tested for cross-user access denial.
- `report_manifest` containing source IDs, user analysis choices, processing/model versions, links, report-generation date and warnings.
- `simulator_assumption` registry: parameter, unit, value/range, cited source, published/estimated/educational assumption status, time horizon and calculation rule.
- A **real integrated UX contract** from each lane by **29 Oct** and accessibility review notes against later builds.

## Acceptance criteria

- [ ] Trusted science/learning resource registry with working references and access terms.
- [ ] Simulator inputs audited, or clearly documented **deferred**; never fabricated as NASA-certified.
- [ ] Guided workflow explains units, confidence/priority difference, uncertainty and missing evidence.
- [ ] Assistant prototype answers fixed questions using **real data + cited passages** and abstains when unsupported.
- [ ] No private workspace content leaks between users; permissions defined before sharing/collaboration.
- [ ] A saved analysis and basic export can be reopened/traced to source/versions if included in MVP.
- [ ] End-to-end keyboard navigation, chart alternatives, labels and color-independent feedback tested.
- [ ] UI and API requirements are reviewed with Hassan, Fares Ahmed, Zeina and Fares Hesham.
- [ ] Only `shahd-usama` branch is written to; **admin** merges PR to `main`.

## Recommended issue sequence

`SH-01` Knowledge and reference registry → `SH-02` Global accessibility baseline → `SH-03` Guided dataset/student flow → `SH-04` Source-grounded assistant demo → `SH-05` Saved analysis → `SH-06` Basic export → `SH-07` Lunar assumptions + optional simulator → `SH-08` Integration and usability tests.

## Codex / Antigravity split

**Codex:** bounded retrieval/assistant interfaces, citations/permissions tests, workspace/export persistence contracts and deterministic simulator calculations if approved.  
**Antigravity:** student research UX, guided content, source-backed explanations, accessibility testing, simulator interaction, integrated journey review.  
**Human Shahd:** select/check authoritative sources, resolve science content, coordinate consumers and approve demo claims.

See [`github.md`](github.md) for repository policy and [research handoffs](research/README.md).
