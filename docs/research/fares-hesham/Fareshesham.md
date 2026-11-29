# Fares Hesham — NASA Dataset Discovery, Preparation & Profiling

**Owner:** Fares Hesham Mohammed Taghian  
**Branch:** `fares-hesham` (**only this engineer writes to this branch**)  
**Features:** **1 — Data Discovery & Profiling; 2 — Automatic Data Preparation & Visualization**  
**Source validation deadline:** **22 Oct 2026 (proposed)**  
**Cross-team role:** shared source registry, metadata standard, quality-score explanation and data/visualization handoff for every other lane.  
**Core references:** *Nasa Features.md*, Features 1–2; proposal PDF pp. 2, 5–6, 9–10.

## Your mission

**Collection update — 25 October 2026:** supplied space-weather and near-Earth
object samples are in [data/General_Data](../../../data/General_Data/README.md); the distinct
catalog exports and archive are in [data/Exoplanet_Data](../../../data/Exoplanet_Data/README.md).
Actual files are available; source acceptance is pending. Next: publish source
URLs/dates/rights, units and dictionaries, inspect nested NeoWs records/archive,
agree common identifiers, then implement deterministic preparation with provenance.
See the [collection audit](../team-data-audit-2026-10-25.md).

Let users discover selected NASA datasets, understand what each dataset contains and how trustworthy/complete it is, prepare it reproducibly and produce meaningful default visualizations. Your lane also supplies the *common data-contract foundation* for imagery, candidates, and light curves without overwriting their domain-specific science rules.

## W1 — Source research and schema feasibility

1. Investigate at least **two diverse NASA dataset/catalog sources** that can appear in Data Discovery; at least **one** must provide **structured records** retrievable as CSV, JSON, table or API output.
2. Good starting points to evaluate (not prevalidated endpoints): [NASA Open Data](https://data.nasa.gov/), [NASA Earthdata](https://www.earthdata.nasa.gov/), [NASA Exoplanet Archive](https://exoplanetarchive.ipac.caltech.edu/) and official mission portals from the two NASA Space Apps challenge pages cited in `pipeline.md`.
3. Actually fetch samples and record source names, official URLs, descriptions, update dates, row/column counts when meaningful, schemas, units, identifiers, nulls and duplicate behavior.
4. Some archives list files or granules rather than table rows. Be explicit about the **unit of measurement**: a “row count” for a dataset catalog is not the number of pixels inside an image.
5. Define dataset-type tags (`imagery`, `light_curve`, `candidate`, `general`), provider/source ID, mission/instrument where supplied, observation vs retrieval dates, file format and license/access restrictions.
6. Document retrieval failure, permissions, API paging, rate limits and sample sizes. Write reports `docs/research/fares-hesham/general-dataset-<name>.md` using the standard template.
7. Coordinate the **asset metadata proposal** with Hassan, Zeina and Fares Ahmed before the W2 freeze.

**Deliver by Thu 22 Oct:** two evaluated source options, one real structured sample with complete data dictionary, one visual/space-science dataset listing, verified access commands and a proposed global source registry.

## W2–W4 — Feature 1: Data Discovery & Profiling

### User workflow

User opens a NASA dataset catalog → filters by subject/mission/type/time → chooses a dataset → reads purpose/source/shape/schema/units → sees profile/quality warnings → selects an analysis.

### Minimum implementation

- Metadata-backed list/search for **controlled catalog subset**; distinguish data actually ingested from externally discoverable but unavailable datasets.
- Dataset detail: source, mission, description, observation/coverage dates, format, update info, ingestion status, preview and provenance.
- Profiling: row/column counts where applicable, inferred/declared types, numeric distributions, null/NaN/flagged fraction, duplicate keys/rows, units and date range.
- Domain-aware warnings: missing coordinate/time, inconsistent units, invalid physical ranges, ambiguous ID joins.
- A **proposed transparent data-quality rubric**; separately display each component, such as completeness, type validity, uniqueness, timeliness *when relevant*, provenance/metadata coverage. Report weighting, applicability, missing metrics and computation version. A single numeric number alone is misleading.

**Possible Gold profile:**

```text
dataset_id, source_id, domain, title, description, record_count,
column_count, columns_json, numeric_summary_json, missingness_json,
duplicate_summary_json, data_quality_components_json,
data_quality_score_0_100, quality_method_version,
profiled_at_utc, source_version, warnings_json
```

Use `null` if unavailable or inappropriate (for example, columns in a pure imagery product). **Never manufacture row counts for uninspected sources.**

## W2–W7 — Feature 2: Automatic Data Preparation & Visualization

### Preparation sequence

1. Snapshot raw records unchanged in Bronze + original metadata, checksum/URL and retrieval timestamp.
2. Validate typed fields/units, parsing of missing/flagged values, dates and identifiers.
3. Apply clearly versioned rules: remove or mark invalid rows only with audit counts, normalize units when feasible, deduplicate only on documented keys, preserve original columns.
4. Save Silver records + dataset transformation lineage and “before vs after” report.
5. Build Gold curated data and a visualization suggestion catalog based on semantic type, sample size, missingness and valid x/y relationships.
6. Let the user choose suggested charts or basic custom options. Potentially recommend charts with an assistant later, **only if** suggestions are grounded in actual column metadata.

### Chart rules to investigate

| Fields available | Appropriate first chart | Common error to prevent |
|---|---|---|
| Date/time + comparable numeric measure | Time-series line | Unsorted dates, mixed temporal resolution |
| Category + numeric measure | Aggregated bar | Taking meaningless sum of IDs |
| Numeric + numeric | Scatter with labeled units | Treating IDs as continuous physical quantities |
| One continuous numeric field | Histogram/distribution | Mixing nulls / units / sentinel values |
| Location with valid coordinates | Map/footprint view | Confusing geographic coordinates and star coordinates |
| Astronomical time + flux | Specialist light-curve view (Zeina contract) | Discarding the time system or quality flags |

Do not claim automatic feature engineering works on *all* scientific formats; ship a small reliable set first.

## Shared outputs and integration

- `source_registry` contract and ingest manifests; preserve original source and per-domain dictionary.
- `dataset_profile` tables and bounded data-quality score algorithm with independent components.
- `prepare_dataset` invocation contract and immutable transformation history.
- Visualization recommendation rules and one runnable end-to-end sample suitable for web app / Power BI integration.
- A compact, stable sample payload for **Hassan**, **Fares Ahmed**, **Zeina**, and **Shahd** by **29 Oct**; keep target/mission domain fields optional instead of forcing false defaults.

## Acceptance criteria

- [ ] Two source investigation reports; ≥1 structured dataset downloaded/tested with sample IDs.
- [ ] Dataset search/preview/Profile all work on real samples and distinguish unknown metrics from zero.
- [ ] Data-quality score is interpretable, versioned and separately decomposed; no unsupported universal quality claims.
- [ ] Bronze immutable; Silver transformations replayable; Gold charts trace to inputs.
- [ ] Before/after dataset checks include changed record counts, nulls, units, and duplicate effects.
- [ ] Source metadata contracts accepted by dependent lane owners.
- [ ] Negative cases: malformed rows, unusable columns, bad units, time parsing, API errors.
- [ ] Docs, reproducibility commands, samples and PR to `main` are ready for **admin-only** merge.

## Recommended issue sequence

`FH-01` NASA source shortlist → `FH-02` Structured sample + dictionary → `FH-03` Unified source registry → `FH-04` Quality profile → `FH-05` Bronze/Silver preparation → `FH-06` Chart suggestion/demo → `FH-07` Cross-lane integration.

## Codex / Antigravity split

**Codex:** connectors, profile code, reproducible transformation jobs, quality checks/tests, API-ready tables.  
**Antigravity:** dataset selection and chart UX, error/warning clarity, quality score explanation and accessible plotting.

See [`github.md`](../../github.md) for repository policy and [research handoffs](../README.md).
