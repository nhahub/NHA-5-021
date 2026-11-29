# NVIP Unified Project & Data Pipeline

> **Applies to both visual imagery and exoplanet intelligence.** This is the technical execution contract for human engineers, Codex and Antigravity. It describes a *target design*; individual components must be validated before deployment.

## 1. Objectives, source of truth, boundaries

1. Reuse **one** ingestion/provenance/quality/lakehouse/serving pattern for multiple NASA data domains.
2. Support two controlled end-to-end demos: (A) dated imagery comparison/change annotations, and (B) exoplanet candidate confidence plus distinct research-priority ranking.
3. Produce reproducible evidence: source, timestamp, sample, schema, lineage, transformation version, tests, model version and limitations.
4. Allow later student experience, AI assistant, workspaces and exports without inventing results.

**Source hierarchy:** (a) original PDF high-level architecture/science and MVP, (b) `Nasa Features.md` detailed **13-feature IDs**, (c) accepted ADRs/contracts, (d) owner branch research evidence. Where the proposal calls Visual Explorer “Feature 1” and Candidate Explorer “Feature 2”, these are *two top-level product modules*, not the implementation feature IDs 1 and 2. Do not silently mix numbering systems.

## 2. Target architecture

```mermaid
flowchart TD
    S[NASA / MAST data source + source registry] --> V[Source feasibility and access verification]
    V --> ING[Azure Data Factory or local batch ingestion]
    ING --> B[(Bronze / immutable raw + source manifest)]
    B --> QA[Schema + access + quality checks]
    QA --> SIL[(Silver / standardized metadata and clean science data)]
    SIL --> FE[Feature engineering + provenance catalog]
    FE --> GO[(Gold / Delta analysis-ready data)]
    GO --> C[CV: image alignment and change detections]
    GO --> L[Light-curve ML + catalog features]
    L --> CONF[Candidate confidence + calibration evidence]
    CONF --> PRI[Separate priority scoring + explanation]
    C --> M[Versioned model outputs / MLflow]
    PRI --> M
    GO --> SQL[Synapse / SQL marts or local equivalent]
    M --> SQL
    SQL --> API[Versioned API + web app + Power BI]
    API --> IMG[Visual Explorer]
    API --> EXP[Candidate Explorer]
    API --> EDU[Student, assistant, workspaces]
```

**Target cloud:** Azure Data Factory → ADLS Gen2 Bronze → Databricks/PySpark → ADLS Gen2 Silver → metadata/features → ADLS Gen2 Gold/Delta → MLflow → Synapse/SQL → Power BI / unified app. **Academic-MVP allowance:** use local Parquet/DuckDB plus an equivalent source manifest and versioned transformations to prove correctness *before* Azure deployment; preserve the same logical schemas and layering. Any deviation must be written as an Architecture Decision Record (ADR) in a PR.

## 3. Medallion layer contracts

| Layer | May contain | Must retain | Must not contain |
|---|---|---|---|
| Bronze | Original FITS, CSV, JSON, image assets or pointers | Original source URL/id, retrieval time, checksum, license/access note, original headers, manifest | Cleaned values masquerading as raw |
| Silver | Validated observation metadata, normalized light curves, candidate and star tables, aligned-image metadata | Parent Bronze references, transforms, UTC date conventions, units, quality flags | Untraceable derived quantities |
| Gold | Dataset profiles, curated indices, image pairs/change masks, model-ready features, prediction/ranking outputs, reports | Parent Silver version, feature definition, model/scoring version, evaluation/limits | Unsupported “confirmed” planet/habitable claims |

Proposed logical layout (object storage *prefixes*, not necessarily files committed to Git):

```text
bronze/{earth_observation,space_imagery,kepler,tess,exoplanet_archive}/
silver/{imagery,visual_metadata,light_curves,stellar_metadata,transit_candidates,annotations}/
gold/{image_index,image_embeddings,change_detection,visual_annotations,
      ml_features,candidate_predictions,habitability_features,research_priority,mission_statistics}/
```

Use **Parquet/Delta** for tables when available; raw imagery and FITS remain as source objects with manifests. Every new dataset must have a data dictionary and record-level provenance key.

**Local path contract (25 October 2026):** the initial shared sample uses
`data/{AI_Data,Exoplanet_Data,lightcurves,Imagery_Data,General_Data}/`.
See the [data index](../data/README.md) and [layout decision](adr/001-local-data-layout.md).
This purpose-based local layout retains the logical Bronze/Silver/Gold distinctions;
source originals and derived outputs must remain separate within each domain.

## 4. Dataset source gate — do this before implementation

Every member **must** file one or more `docs/research/<branch>/<source-name>.md` investigations, based on [`docs/templates/source-investigation.md`](templates/source-investigation.md). A source is **ACCEPTED** only if all relevant checks are demonstrated:

- An authoritative URL, access terms/licensing and a dated retrieval attempt.
- Working programmatic access/download of **at least 3 representative records** (or a documented small-source exception); record identifiers, file types, sizes and errors.
- A schema/sample and dictionary with units, missingness, duplication, quality flags and science interpretation.
- A known stable key and mapping into the unified metadata model.
- A concrete explanation of which required features it enables and which it cannot support.
- A reproducible retrieval command/notebook/script and an estimated runtime/storage/API cost (measure or flag as estimate).
- A test plan for unavailable records, duplicates, unexpected units, rate limits and corrupt downloads.

**Imagery-specific hard gate:** show *two real observations of the same spatial footprint / astronomical target* from different capture dates; capture location or footprint/target, mission, instrument, image identifiers, URLs, date, format and processing level where available. Do **not** claim same-area comparison until overlap and alignment feasibility are verified. Never interpret cloud cover, illumination, season, different instruments or reprojection artifacts as physical change without caveats.

**Exoplanet-specific hard gate:** demonstrate candidate identifiers, star join keys and units; identify status/label semantics and label creation source. **Light-curve-specific:** demonstrate time axis/unit/reference, flux definition/normalization, quality masks, mission/campaign/sector and candidate-vs-false-positive label links where available. Distinguish catalog disposition from independent ground truth.

## 5. Shared interfaces — propose / validate / freeze

The following names are a **proposed MVP contract**. Owners must request changes by a small PR; no engineer silently renames a shared column.

### 5.1 Source asset record (all domains)

| Field | Proposed type | Requirement |
|---|---|---|
| `asset_id` | string | Required unique within platform; may be derived namespace + source ID |
| `source_id` | string | Required archive/catalog reference |
| `source_record_id` | string | Required provider-specific id |
| `domain` | enum `imagery`, `candidate`, `light_curve`, `general` | Required |
| `mission` | nullable string | Populate when provided |
| `instrument` | nullable string | Populate when provided |
| `observation_time_utc` | nullable datetime | Capture time, **not** ingestion time |
| `target_id` | nullable string | Astronomical target / candidate / canonical place identifier |
| `spatial_footprint` | nullable geometry/JSON | Include CRS for Earth imagery where supplied |
| `source_url` | string | Required retrievable record URL, not fabricated |
| `content_format` | string | FITS, CSV, JPEG, PNG, GeoTIFF, etc. |
| `processing_level` | nullable string | Required only if source provides it |
| `retrieved_at_utc` | datetime | Required |
| `raw_sha256` | nullable string | Required for downloaded bytes; null for pointers |
| `source_metadata_json` | JSON | Preserve original provider fields |
| `dataset_version` | string | Source/snapshot version used |

Null means “not provided/known”; never invent science metadata to satisfy a schema.

### 5.2 Owner-specific contracts

**Imagery — Hassan (F3–F5):** `image_id`, `observation_date`, `location` (geospatial footprint/target, explicit CRS where relevant), `mission`, `instrument`, `image_url`, `format`, `source_id`, `processing_level`. Image pairs: `image_a_id`, `image_b_id`, overlap/alignment diagnostics, `comparison_mode`, mask reference, model/preprocessing version, limitations. Annotation: `annotation_id`, `image_id`/pair, geometry in **image coordinate frame**, `label`, `note`, `author_id`, version, timestamp, linked evidence, visibility.

**General datasets — Fares Hesham (F1–F2):** `dataset_id`, title, source, description, update/retrieval date, record_count, column_count, schema & units, missing/duplicate summaries, feature availability, quality metrics. Profile component definitions must be recorded; a 0–100 quality score is a **transparent, proposed heuristic**, not a universal measure of science validity. Chart recommendation rules must test datatype, units and missingness.

**Candidates — Fares Ahmed (F6/F8):** `candidate_id`, `mission`, `catalog`, `star_id`, `orbital_period_days`, `candidate_radius_earth`, stellar attributes with units, `disposition`, missingness flags, source version, optional confidence *link*, priority score *and explanation*. Preserve KOI/TOI/source identifiers and do not assume same IDs across missions.

**Light curves — Zeina (F7):** `light_curve_id`, `candidate_id`/`star_id` link, `mission`, `sector_or_quarter`, `time_value`+`time_system`, `flux_value`+`flux_definition`, `quality_flag`, normalizer, source version, label and label provenance. Predictions: `candidate_id`, `model_version`, `dataset_version`, `evaluated_at`, `score`, `calibrated` boolean, measured metrics, uncertainty/limitations.

**Student/AI/workspace — Shahd (F9–F13):** knowledge sources with URI, author/agency, edition/access date and retrieved passage; assistant answers with **citations** and insufficient-evidence behavior; simulation parameter registry with unit, value range, science reference and simplification; saved project/user/resource permissions; accessible UX criteria.

### 5.3 API sketch (not implemented)

```text
GET  /api/v1/datasets?domain=&mission=
GET  /api/v1/datasets/{dataset_id}/profile
POST /api/v1/datasets/{dataset_id}/prepare
GET  /api/v1/images?location=&start=&end=&mission=
POST /api/v1/images/compare
POST /api/v1/annotations
GET  /api/v1/candidates?mission=&status=
GET  /api/v1/candidates/{candidate_id}
GET  /api/v1/candidates/{candidate_id}/light-curve
GET  /api/v1/candidates/{candidate_id}/scores
POST /api/v1/assistant/query
POST /api/v1/workspaces/{workspace_id}/items
GET  /api/v1/reports/{report_id}
```

Each API response exposing science should carry `source_ids`, `dataset_version`, `computed_at`, `processing_version`, and `limitations`; ML results additionally carry `model_version` and performance/calibration context. Authenticated writes will require explicit authorization rules. This API is **illustrative** and will not be considered frozen until integration review.

## 6. Data quality, experiment design, and evaluation

| Workstream | Minimum checks / measured evidence |
|---|---|
| Data discovery | Schema, column types/units, null fraction, duplicates, sample row count, source availability, quality-component transparency |
| Data preparation | Deterministic transforms, before/after profile, no silent row loss, versioned handling of missing/invalid values |
| Imagery | Exact source pairing, target overlap, registration error/quality, resolution & CRS, visual review set, failure modes |
| Change detection | Manually reviewed benchmark or trustworthy labels, precision/recall or region-level metrics appropriate to evidence, false-change examples |
| Light curves | Train/validation/test separation by star/target (avoid repeated-observation leakage); time/mission validation where feasible, imbalanced-class **PR-AUC**, precision, recall, confusion matrix, calibration if reporting probability |
| Priority ranking | Explicit criteria and weights, expert-review examples, sensitivity to weights/missing data, top-K agreement where feasible |
| AI assistant | Retrieval citation correctness, grounding on available data, refusal to fabricate missing evidence, prompt injection resistance |
| UX/accessibility | Keyboard-only complete flow, visible focus, labeled controls, readable alt text, contrast independent of color coding, human review |

**Research-priority policy:** calculate only from available catalog data and documented scoring rules. Example components from the PDF: candidate evidence, potential-habitability *proxies*, observation quality, novelty and follow-up value. Weights are **not fixed by the proposal**; Fares Ahmed must propose and test weights, account for missingness, and avoid merging calibrated candidate probability with a subjective ranking as though they were the same quantity.

**No model claims without testing:** numeric thresholds are initial planning targets, to be recalibrated against the actual dataset. Persist MLflow experiment ID, model version, feature/schema version and data split definition when MLflow is in use; provide a local manifest equivalent in early-stage testing.

## 7. Execution workflow and agent coordination

```mermaid
flowchart LR
    A[GitHub issue + feature owner] --> B[Source research + sample evidence]
    B --> C[Codex: schema / ingestion / code / tests]
    C --> D[Antigravity: UX / documentation / independent review]
    D --> E[Owner: integration + evidence checklist]
    E --> F[Draft PR from owner branch to main]
    F --> G[CI + peer feedback]
    G --> H{Admin sign-off?}
    H -- Changes --> B
    H -- Yes --> I[Admin merges to main]
```

- Humans are accountable; neither agent creates or merges PRs under privileged credentials without specific authorization.
- **Codex**: implement narrow issue scope; write tests and executable ingestion/transformation; document data invariants.
- **Antigravity**: review UX and scientific communication, prepare source-evidence notes, interface and accessibility checks, propose integration issues; may implement approved front-end scope in a separate worktree.
- Use **one named owner branch per workstream**, separate worktrees and non-overlapping assigned paths; hand off through committed Markdown notes or PR comments, not hidden chat context.
- If both agents need the same file, one acts as writer and the other reviewer until a handoff commit is made.
- No direct pushes to `main`, no force push, no silent contract edits, no secrets or privileged Azure billing/deploy actions.

## 8. Exit criteria and handoffs

**Gate 0 — Scope:** full read-through of proposal & 13 features, agreed science guardrails, roles and repository admin recorded.

**Gate 1 — Sources (critical blocker):** one tested source per relevant lane, actual samples, provenance and dictionary; imagery same-area two-date proof; exoplanet candidate-lightcurve join feasibility. Any lane unable to pass is **blocked**, not “complete.”

**Gate 2 — Data products:** reproducible Bronze/Silver/Gold job(s) for controlled samples; quality reports; all input/derived artifact links traceable.

**Gate 3 — Scientific processing:** baseline visual change pipeline and light-curve model with meaningful held-out evaluation; candidate confidence & research-priority distinction, explanations and warnings.

**Gate 4 — Product:** two end-to-end journeys through one app/API contract; basic dataset profile, annotation, candidate explorer, guided user entry; portable demo data; accessibility baseline.

**Gate 5 — Release:** integration tests; no critical privacy/security or scientific misrepresentation failures; workflow runbook; Azure cost report (if provisioned); demo scripts and admin approval.

## 9. Dependency map and escalation

- **Fares Hesham → everyone:** unified source registry, quality/profile conventions, export of curated datasets.
- **Hassan → Shahd:** imagery search/comparison/annotation payloads usable in the assistant and saved workspace.
- **Zeina → Fares Ahmed:** candidate-linked light-curve predictions and calibrated-score metadata. Fares Ahmed can prototype priority on catalog properties *without pretending to have Zeina's scores*.
- **Fares Ahmed → Shahd:** candidate explanations, ranked results and missing-evidence signals for research guidance.
- **Shahd → everyone:** early accessibility/interface contract feedback, later assistant and workspace integration.

When blocked for >1 working day: record the blocker, attempted evidence, owner, impact on dates, and proposed workaround in the PR/issue. Do not quietly fake NASA data. See [roadmap.md](roadmap.md) and member instructions.

## 10. References and science safeguards

- Source PDF: [`docs/references/NASA Visual Intelligence Platform Proposal.pdf`](references/NASA%20Visual%20Intelligence%20Platform%20Proposal.pdf), especially §§6–8 (architecture, Medallion, AI), §§14–16 (MVP, implementation phases, risks).
- Detailed Arabic/English feature set: [`docs/references/Nasa Features.md`](references/Nasa%20Features.md).
- Challenge inspiration cited by the team: [NASA Space Apps — A World Away](https://www.spaceappschallenge.org/2025/challenges/a-world-away-hunting-for-exoplanets-with-ai/) and [Embiggen Your Eyes!](https://www.spaceappschallenge.org/2025/challenges/embiggen-your-eyes/). Links are **research starting points, not validated dataset endpoints**.
- Keep `source_url`, processing differences and limitations visible. NASA association through public data **does not imply NASA endorsement**.
