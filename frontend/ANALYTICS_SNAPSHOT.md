# Scientific Analytics snapshot

Scientific Analytics at `/analytics/scientific` uses repository snapshot schema 2, generated December 1, 2026. Both preview roles receive the same aggregates. Researcher mode opens additional methodology and exposes field names and pipeline schemas. The [Dashboard Builder](DASHBOARD_BUILDER.md) remains a separate browser-local CSV workflow.

## Reproduction

From `frontend/`, use the recorded UTC generation date to reproduce the checked-in file.

```powershell
node scripts/generate-analytics-snapshot.mjs 2026-12-01
npm.cmd test
npm.cmd run test:e2e -- scientific-analytics.spec.js
npm.cmd run test:a11y
```

The generator streams the two catalog CSVs and imagery JSONL indexes, reads light-curve Parquet footer metadata, and extracts bounded summaries from policy, inventory, and evaluation artifacts. It writes one JSON file after all required sources are read and checked. An incompatible required artifact fails generation. The exact relative paths, SHA-256 checksums, and available source dates appear in the JSON and the workspace’s provenance disclosure. Checksums hash source bytes except where an artifact explicitly records LF-normalized text. Dates in release fields describe the source or dated report. The generation date describes the frontend aggregate.

The schema-2 file is 73,720 bytes formatted, 28,179 bytes compact and 7,383 bytes gzipped from compact JSON. Local generation took about 1.15 seconds. The existing plot bundle remains lazy-loaded. Interactive selection reads bounded histogram summaries and redraws one figure. The browser sends no catalog request for population analysis.

## Source inventory

| Repository artifact | Provenance and entity |
| --- | --- |
| `data/Exoplanet_Data/catalogs/Kepler.csv` | NASA Exoplanet Archive cumulative KOI snapshot. One row per `kepoi_name`, host `kepid`, disposition `koi_disposition`. Source release date unavailable. |
| `data/Exoplanet_Data/catalogs/Tess.csv` | NASA Exoplanet Archive TOI snapshot, source release 2026-10-01. One row per `toi`, host `tid`, disposition `tfopwg_disp`. Two rows have a missing disposition. |
| `data/catalog/column_dictionary.csv`, `docs/candidate-catalog.md` | Field meanings, units and catalog audit context. Unit definitions are also verified against the [KOI data dictionary](https://exoplanetarchive.ipac.caltech.edu/docs/API_kepcandidate_columns.html) and [TOI data dictionary](https://exoplanetarchive.ipac.caltech.edu/docs/API_TOI_columns.html). |
| `AI/models/priority_catalog.json`, `AI/models/priority_policy.json` | One research-priority artifact entry per eligible mission-qualified signal. Policy `priority-rubric-v1`. Scores are on a 0–100 rubric scale and evidence coverage is the fraction of rubric weight available. |
| `AI/models/manifest.json`, `AI/README.md` | NVIP exoplanet model release `nvip-exoplanet-demo-v1`. Each model entry identifies its method, artifact checksum and test signal and star counts. Evaluation date unavailable. |
| `data/lightcurves/{bronze,silver}/*.parquet` | The five footer-verified metadata products below. The snapshot includes each actual schema and SHA-256. Mission label and identifier lineage follows the repository's light-curve documentation. |
| `data/lightcurves/README.md`, `data/lightcurves/bronze/download_notes.txt` | Project notes for MAST/Lightkurve acquisition and Silver processing. Recent full photometry is local. The historical repository sample has different coverage. |
| `data/Imagery_Data/gold/catalogs/dynamic-earthnet-{observations,pairs,quality}-v1.*` | DynamicEarthNet compressed RGB from the SitsSCD distribution. One monthly observation or annual comparison pair per JSONL record. Quality report generated 2026-11-19. The generator reconciles unique IDs, actual splits and location membership. |
| `data/Imagery_Data/gold/catalogs/landsat-scd-{pairs,quality}-v2.*` | Original aligned rendered-RGB pairs by spatial group in one study region. Quality report generated 2026-11-19. Index rows represent pairs, with nominal years and split status. |
| `models/paired-land-cover-v1/manifest.json`, `docs/research/hassan-gebril/results/paired-model-benchmark.json` | Historical paired RGB model, exact evaluated artifact checksum matched to its release. Companion report dated 2026-11-25. |
| `models/rgb-change-v2/catalog.json`, each release’s `manifest.json` and `onnx-manifest.json` | Current repository satellite releases and recommended default. The generator checks release IDs, parent/runtime manifest links, and reported result fields. These artifacts establish versioned offline evidence. |
| `docs/research/hassan-gebril/results/water-change-benchmark.json`, `docs/research/hassan-gebril/water-change-benchmark.md` | Experiment counts, validation threshold selection, test results and transfer caveats. Report dated 2026-11-28. |

## Catalog counts and cohorts

| Mission | Signals | Distinct host IDs within mission | Source dispositions |
| --- | ---: | ---: | --- |
| Kepler | 9,564 | 8,214 | CONFIRMED 2,748, CANDIDATE 1,977, FALSE POSITIVE 4,839 |
| TESS | 8,148 | 7,826 | PC 4,824, FP 1,314, CP 814, KP 606, APC 488, FA 100, missing disposition 2 |

Verified counts agree with the historical audit. One catalog row represents a mission-qualified signal. Hosts are deduplicated independently. Confirmed-disposition subsets use Kepler `CONFIRMED` or TESS `CP`. The TESS `KP` category remains separate. Observational selection, repeated hosts, and source-specific vetting preclude occurrence-rate or discovery-rate estimates.

The supported combinations are one mission, all dispositions or one of its source dispositions, one of five measurements below, and one of three analytical populations. All records uses the selected disposition cohort. Numeric values retains every finite numeric value, including policy exclusions. Screened values retains the finite numeric values that pass the provisional field-level policy. When the distribution is empty, the workspace displays unavailability and preserves denominator context. It supports each mission separately.

| Measurement | KOI field | TOI field | Unit |
| --- | --- | --- | --- |
| Orbital period | `koi_period` | `pl_orbper` | days |
| Transit duration | `koi_duration` | `pl_trandurh` | hours |
| Transit depth | `koi_depth` | `pl_trandep` | ppm |
| Planetary radius | `koi_prad` | `pl_rade` | Earth radii |
| Insolation | `koi_insol` | `pl_insol` | Earth-relative flux |

The Archive’s TOI depth unit is ppm. No conversions are applied, and the workspace avoids pooling cross-mission physical distributions. Catalog values may be modeled or derived. No missing value or uncertainty is imputed by this snapshot.

Missing cells are blank. Invalid values are malformed, nonfinite, or underflowed numeric tokens. Present includes invalid tokens. The provisional screening uses positive values, with inclusive upper limits of 1,000 days for period and 25 Earth radii for radius. Missing, invalid, excluded nonpositive, excluded above threshold, and passes screening are mutually exclusive. Exclusions describe analytical scope and may include scientifically plausible catalog values. Other catalog flags and observation lineage are outside the screen.

| Mission | Missing, in measurement order above | Invalid | Nonpositive | Above threshold |
| --- | --- | --- | --- | --- |
| Kepler | 0, 0, 363, 363, 321 | 0, 0, 0, 0, 0 | 0, 0, 1, 0, 1 | 8, 0, 0, 1,880, 0 |
| TESS | 112, 4, 0, 520, 184 | 0, 0, 0, 0, 0 | 0, 0, 0, 0, 0 | 21, 0, 0, 107, 0 |

The previous audit classified one Kepler depth value as invalid and separately flagged one Kepler insolation zero. Both are finite zeros and now count as nonpositive exclusions.

The exact-value tables identify the eligible denominator and use fixed, upper-inclusive intervals. The first bin covers values at or below the first boundary. The final bin is open-ended above the last boundary. Interval widths vary in the original units. The plot uses categorical bars showing counts per interval, with no logarithmic transformation or density normalization. Text summaries identify the cohort, eligible count, range and most populated intervals. Cohort controls are native selectors and changes have a single polite status announcement.

## Light-curve inventory

| Repository artifact under `data/lightcurves/` | Verified rows | Entity and measurement context |
| --- | ---: | --- |
| `bronze/targets.parquet` | 17,594 | Catalog signal with mission and star keys, ephemeris, period in days, duration in hours/days and depth in ppm. Generated 2026-11-26 per snapshot note. |
| `bronze/download_plan.parquet` | 1,000 | Planned mission/star target with sample order, tier, seed and signal-count metadata. |
| `bronze/lc_manifest.parquet` | 1,231 | Acquired star metadata entry with cadence and segment counts, coverage, file size and clock checks. A star may have multiple observation segments. |
| `silver/silver_signals.parquet` | 1,437 | Processed signal metadata with baseline and period in days, refined epoch, shift in hours and quality flags. |
| `bronze/download_failures.parquet` | 87 | Historical failed download records with mission/star, failure reason, tier and elapsed seconds. There is no recovery field in the footer schema. |

The generator reproduces the metadata row counts from tracked footers. For this audit, an independent read with the notebook’s existing PyArrow 21 environment joined the plan, failure log and manifest by mission and star ID. Of 1,000 planned stars, 940 appear in the readable manifest and 60 do not. Another 291 readable manifest stars fall outside the plan. The 87 failure rows represent 87 stars. Of those, 27 join to readable acquisitions, matching the download notes, and the other 60 carry the `no_data` outcome. These are verified metadata relationships in this snapshot. The UI displays the entity counts separately.

The local workstation had 777 Kepler and 454 TESS Bronze Parquet files matching all manifest mission/star keys, and 1,437 Silver Parquet filenames matching the Silver metadata references. The Silver metadata contains 653 `planet`, 485 `not_planet`, and 299 `to_score` signals. This check establishes local file presence and matching identifiers. It does not validate file photometry or establish availability from a fresh Git checkout or any API. Kepler and TESS acquisition used PDCSAP flux with mission-specific BKJD/BTJD clocks and cadence choices. The local Gold light-curve directory was empty, with no tracked Gold product.

## Priority and model evidence

Kepler has 4,725 priority entries, split 69 high, 4,548 low, and 108 insufficient. TESS has 6,732, split 42 high, 6,292 low, and 398 insufficient. These agree with the prior audit. Eligible dispositions are Kepler CONFIRMED/CANDIDATE and TESS CP/KP/PC/APC. The priority policy weights radius, irradiation, transit depth, and host brightness at 30%, 35%, 20%, and 15%. High priority requires a score of at least 60 and sufficient evidence. Radius and irradiation are required, with a minimum of 85% total evidence weight. The rubric supports follow-up decisions. Classifier inference is a separate workflow.

The exoplanet model manifest identifies the RBF SVM transit-feature test cohort of 2,018 signals from 1,816 stars, and the image test cohort of 40 signals from 34 stars. The split uses mission and star, with a fixed seed. The tabular model uses screened transit features. The visual model uses normalized phase-folded renderings from the historical sample. The two TESS visual test signals are positive. The class balance and cohort differences constrain interpretation. No prospective evaluation is present here.

DynamicEarthNet has 1,800 monthly observations and 900 annual pairs across 75 locations. The pair split is 660/120/120 for train/validation/test across 55/10/10 locations. Landsat-SCD v2 has 2,385 original prepared pairs, with 606 train, 567 validation, 606 test, and 606 excluded buffer pairs. The buffer is documented and the index uses whole spatial groups. Geographic independence beyond these definitions is unverified. Inventories keep these datasets separate.

| Release | DynamicEarthNet test pairs / locations | Mean change IoU | Water threshold |
| --- | ---: | ---: | ---: |
| Historical `paired-land-cover-v1` | 120 / 10 | 13.81% | Original directional rule |
| `change-sentinel-v2` (recommended) | 120 / 10 | 13.08% | 0.70 |
| `change-imagenet-v2` | 120 / 10 | 14.17% | 0.55 |
| `change-yolo-v2` | 120 / 10 | 9.72% | 0.85 |

The historical benchmark had 60 correct vegetation and 76 correct water net directions. The current tests use the exported ONNX releases, thresholds selected on validation locations, paired RGB inputs, masks for invalid pixels, and a 256 × 256 evaluation grid. Earlier experiments had used the same test locations. IoU averages spatial overlap across four change directions. Directional water precision uses water flags as the denominator, recall uses labeled directional changes, and the dry-ground false-alarm rate uses cells labeled dry on both dates. One location can contain many related samples. Performance on novel uploads or in the Nile Delta is unverified. Online inference availability belongs to Change Detection Lab.

## Integration boundaries

Further backend aggregation requires a versioned population contract, reviewed units and lineage, and explicit handling of cohort membership. The bounded catalog query serves record discovery. Power BI needs approved report and semantic model identifiers, embedding authorization, access controls, licensing or capacity, and refresh ownership. Photometry-linked analysis needs the missing full light-curve files, a reviewed join, and documented processing and validation coverage.
