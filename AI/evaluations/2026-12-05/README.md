# AI release evidence · 5 December 2026

The model selection used held-out observations and the criteria agreed before testing. The previous branch commit is `879ff49ad444e499f23da06135f9c4eb21905781`.

| Feature | Status | Evidence |
|---|---|---|
| Student learning and mission calculator | Ready for the supported educational topics | Intended card first on 12/12 original questions, 12/12 audited rewordings and 35/36 additional frozen rewordings. Every selected card had a citation. |
| Explorer retrieval and answering | Experimental | 30/30 expected documents in the first three distinct passages, 26/30 questions with an accepted passage in the first three and 23/30 first. Target was 27/30 in the first three. All 10 unsupported questions led to abstention. |
| Satellite semantics | Experimental | The six-epoch Sentinel experiment missed all three internal promotion criteria and regressed on external water recall and dry-land false alarms. All three original ONNX files remain available. |
| Light-curve image and numeric classifiers | Experimental screening | The image classifier rejects too few real false positives on outside stars. The numeric candidate added a false alarm on fresh stars. The branch keeps the existing classifier weights. |

### Light curves and leakage

The 221-row Gold pilot reused 136 training-star rows and 43 validation-star rows in the audited candidate split. The UI examples were selected partly for correct predictions. Both can overstate performance. The candidate's split audit found zero identical rendered plots or common mission-qualified star IDs across partitions. The training script now rejects duplicated plots across partitions. Other shared properties of the observations and plot style can still influence predictions.

Independent image tests used MAST observations from stars outside both visual training cohorts. Products were selected by deterministic star-ID hash before scoring, excluding legacy sample stars. Short-period, single-target selections and standardized plots limit the scope. TESS used 24 Sector 1 products. Kepler used 21 of 24 selected Quarter 6 products. Three unavailable negative products are recorded. FITS headers and SHA-256 identify the original products. Epochs are in the mission time system. [MAST Kepler archive](https://archive.stsci.edu/kepler/search_retrieve.html) and [MAST TESS archive](https://archive.stsci.edu/missions-and-data/tess/data-products).

| Mission | Model | Planets found | Non-planets rejected | Planet precision | Planet recall | Balanced accuracy |
|---|---|---:|---:|---:|---:|---:|
| TESS | Branch | 11/12 | 5/12 | 61.1% | 91.7% | 66.7% |
| TESS | Candidate | 7/12 | 12/12 | 100% | 58.3% | 79.2% |
| Kepler | Branch | 11/12 | 3/9 | 64.7% | 91.7% | 62.5% |
| Kepler | Candidate | 2/12 | 6/9 | 40.0% | 16.7% | 41.7% |

A grayscale ink change flipped five baseline TESS calls. Contrast normalization kept every tested call stable across both renderings on all 45 stars. This repairs a presentation sensitivity while the outside false-positive rate remains high. [TESS products and margins](external-tess-s01.json) and [Kepler products and margins](external-kepler-q6.json).

The numerical threshold experiment used the audited split of 2,024 signals. At a validation-selected threshold of 0.002334595, false positives fell from 365 to 364 with 753/830 positives retained. Kepler contributed the single improvement. On 15 TESS records from stars with no labeled training records, both the candidate and branch detected 6/7 positives. The candidate flagged 4/8 negatives against 3/8 on the branch. The deployed baseline used a different 2,018-signal test split. The two internal test sets cannot directly compare its accuracy against this candidate. [Threshold experiment](numeric-threshold.json) and [fresh records](numeric-unseen.json).

### Satellite experiments

Training used DynamicEarthNet and Landsat-SCD. The six-epoch run audited source images and spatial groups across partitions, emphasized 47 training pairs with bare-soil-to-impervious transitions and no labeled water, and injected local shadow augmentations. These transitions are a construction proxy. The shadows are simulated. Real shadow-specific labels and georeferencing remain gaps. Both vegetation directions and water changes came from the reference transitions.

On 120 held-out DynamicEarthNet pairs the six-epoch model achieved **11.54% water recall**, **0.562% dry-ground false positives** and **46/120** correct vegetation directions. The respective gates were at least 18.28%, at most 0.136%, and at least 60/120. A prior two-epoch experiment achieved 7.0% water recall and 55/120 vegetation directions. The six-epoch artifact is excluded from the serving bundle. [Experiment and data fingerprint](dry-construction-candidate.json).

The external cohort contains 12 named locations from the TERRA-CD 2019/2024 test split, selected by fixed hash order before model scoring. The reference classes combine sparse and dense vegetation. These provider-derived masks are independent of our training labels and may contain errors. Full physical footprint independence could not be verified.

| Sentinel experiment | External water precision | External water recall | External dry-ground false positives |
|---|---:|---:|---:|
| Existing branch | 4.45% | 14.69% | 0.62% |
| Previously proposed replacement | 0.79% | 0.85% | 0.21% |
| Two-epoch retrain | 0.02% | 0.07% | 0.51% |
| Six-epoch retrain | 0.80% | 6.98% | 1.69% |

On the identical external pairs, the other serving choices found 11.62% of directional water changes (ImageNet) and 0% (YOLO). [All three serving models](terra-serving-models.json).

Results pool pixel counts. Local HTTP benchmarks used 20 warm comparisons per model at 605 × 680 and 598 × 665 including upload decoding, inference and both overlays. Median / p95 milliseconds were 228 / 247 for Sentinel, 231 / 261 for ImageNet and 233 / 248 for YOLO. Azure latency was outside this measurement. The branch default still marked 0.60% of the earlier supplied dry-site pair as water gain and 0.31% as water loss. These are unverified model outputs. The screenshots lack ground-truth masks. [Dry-site replay](dry-site-replay.json). The colleague's separate failed inputs were unavailable. [TERRA-CD revision](https://huggingface.co/datasets/omkarsoak/TERRA-CD/tree/594292967d250b2e8e7fa577f2ec4b730e40819f), [product hashes](terra-products.json), [per-location counts](terra-scores.json) and [timings](api-latency.json).

### Explorer and student NLP

The passage reference IDs were annotated from the local source texts after the questions were frozen. This is an internal review, without external adjudication. The 30-question panel produced 29 answers with verifiable source quotes. A valid quote can still omit the requested detail. Examples included the relationship between star temperature and habitable-zone width, and a response about water recovery to a question about the station's combined air and water system. On the existing held-out and challenge suites, 13/25 supported answers met both the source and content checks, and all 13 unsupported questions led to abstention. The passage retrieval target and answer quality remain open. [Passage ranks](explorer-source-check.json) and [answer-level results](../../models/research-rag-v1/evaluation.json).

The student calculator uses shared validation for chat and structured requests. The same mission of three crew for seven days returned 18.795 kg baseline oxygen and 23.4938 kg with a 25% reserve through both endpoints. A nine-day follow-up retained the crew size. [Audited student questions](student-audited-questions.json).

### Reproduce

From the repository root, run `python scripts/evaluate_explorer_release.py explorer-results.json` after installing the pinned model assets. To replay the FITS cohort, install Astropy and run `python scripts/evaluate_external_transits.py AI/evaluations/2026-12-05/external-tess-s01.json <fits-directory> results.json`. The Kepler JSON uses the same command. Keep the manifest and the downloaded products separate from training inputs. For satellite replay, pass a release folder, directory of TERRA-CD images and masks, and `terra-products.json` to `scripts/evaluate_external_change.py`. The expected filenames and checksums are in the manifest. These panels have now been used for model selection. Further promotion decisions need additional untouched stars and regions.

## Targeted error fixes

The city vegetation model uses paired natural-color observations and a per-date forest trained on 48 named TERRA-CD cities. Ten other cities determined the thresholds. Twenty more provided the final comparison. Training tiles, validation tiles, the final tiles and the earlier review cities were selected by city name before fitting. Image file hashes were disjoint across the new partitions. Source labels are the provider's land-cover masks. Actual map footprints across differently named cities have not been independently surveyed.

| Model on the same 20 cities | Vegetation precision | Vegetation recall |
|---|---:|---:|
| Existing Sentinel-2 ResNet18 | 18.23% | 28.42% |
| Existing ImageNet ResNet18 | 20.93% | 30.84% |
| Existing YOLO | 20.74% | 28.99% |
| Urban vegetation forest | 67.93% | 33.65% |

Metrics pool pixels and score gain and loss separately before pooling. This was the first urban vegetation model. The gallery now uses the paired model evaluated below. Its ability to transfer to other resolutions, landscapes and sensors remains unverified. The default visible-difference overlay measures image appearance and can respond to lighting or alignment.

Three attempts to reduce water errors had distinct failure modes. A DynamicEarthNet-trained color filter retained zero true water changes on the 12 new TERRA-CD locations. The city forest improved water precision to 21.35% on the 20-city comparison but detected only 0.75% of labeled water changes. A separate directional classifier trained on paired dates, including dry construction and persistent water as negatives, found 53.58% of labeled changes on another 20 cities, with 2.61% precision and 13.30% of dry cells falsely flagged. None of these water candidates qualified for use. The public-facing API marks water inconclusive and exposes raw masks for review.

For canonical light-curve plots a positive margin now requires a central dip deeper than the median on both sides by at least two robust noise scales and one downsampled plot row. Otherwise it returns inconclusive. On fresh stars, false positive calls fell from 9/12 to 5/12 on TESS and from 8/10 to 1/10 on Kepler. Planet-like calls on real planets fell from 10/12 to 8/12 and from 11/11 to 4/11 respectively. Overall 20/45 results were inconclusive. This measures the trade-off from abstention. Three of 48 selected FITS products were unavailable. The numeric nonlinear candidate traded one fewer false alarm for one extra missed planet on the 15 outside TESS stars, so the numeric weights were retained.

[Per-cohort scores, source hashes and predictions](targeted-error-tests.json) · [Training dataset](https://huggingface.co/datasets/omkarsoak/TERRA-CD/tree/594292967d250b2e8e7fa577f2ec4b730e40819f)

To reproduce the vegetation fit, run the following commands. The two prior selection files list the city filenames excluded from training and evaluation. The frozen per-partition filenames and source hashes are also recorded in the evidence file.

```sh
python scripts/collect_city_cover_cases.py city-cases previous-12/selection.json next-12/selection.json
python scripts/train_city_cover.py city-cases urban-vegetation-v1.npz city-cover-metrics.json
```

## Recall follow-up

For urban RGB, loosening the original model's thresholds recovered some missed vegetation but reduced precision. On a fresh 20-city panel, recall rose from 30.19% to 33.61% while precision fell from 60.24% to 55.57%. The gallery uses a separately trained paired classifier. It learns change directly from both dates, including their differences in color and texture. Each training example is also presented in reverse time with its corresponding label. Training covered 137 tiles from 48 cities. Ten other cities set the decision threshold, maximizing recall among settings with at least 60% validation precision.

| On the final 20 previously unscored cities | Correct vegetation flags | Labeled changes found | F1 |
|---|---:|---:|---:|
| Earlier urban vegetation model | 64.34% | 42.64% | 51.29% |
| Paired urban vegetation model used by the branch | 59.72% | 53.51% | 56.44% |

The earlier 33.65% vegetation recall came from a different panel. Gains and losses are scored as distinct events, pooled over cells. The exported gallery overlay matched the measured counts exactly. It recovered 12,309 additional correct changes at a cost of 14,118 additional incorrect flags. Individual city recall ranged from 17.8% to 88.1%. This model is scoped to aligned urban Sentinel-2 RGB images. [City-level results](urban-paired.json) and [threshold comparison](urban-recovery.json).

### Water and infrared

A matched experiment compared RGB and RGB plus near-infrared on DynamicEarthNet. Both models used the same training samples and held-out pixels. Input JPEG pixel intensities are compressed sensor data. The split used distinct locations, with 512 sampled usable cells per training pair and 4,096 per validation or test pair. The 120 test pairs represent 10 locations and 491,520 paired samples. The same locations may recur across months. The research models selected thresholds using validation F1. Neither experiment used the outside cities to train or tune.

| Per-date water model | Validation precision | Validation recall | Test precision | Test recall |
|---|---:|---:|---:|---:|
| RGB | 12.91% | 3.87% | 54.27% | 13.50% |
| RGB plus infrared | 20.71% | 11.69% | 70.82% | 62.27% |

One test location accounted for 4,458 of 6,620 correctly identified water changes. A separate paired infrared experiment recovered 70.40% at 30.58% precision on test and 27.29% at 13.17% precision on validation. This spread prevents a general water claim for ordinary RGB uploads. Water remains inconclusive in the gallery. The earlier 0.75% water recall was measured on TERRA-CD urban RGB, so it cannot be compared directly with infrared recall. [Matched sensor results by location](infrared-matched.json) and [directional infrared experiment](infrared-paired.json).

The following commands reproduce and replay the research-only per-date model. Use paired, coregistered 1024 × 1024 DynamicEarthNet RGB and single-channel infrared JPEG files. Supply a writable experiment directory for the cache, produced weights, and output mask. Mask values are 4 for gain, 8 for loss, 0 for no flag, and 255 for excluded cells. Cloud, shadow and registration quality still require review.

```sh
python scripts/evaluate_infrared_change.py DATA_ROOT data/Imagery_Data/gold/catalogs/dynamic-earthnet-pairs-v1.jsonl EXPERIMENT/samples.npz EXPERIMENT/results.json
python scripts/screen_infrared_water.py EXPERIMENT/per-date-nir.npz EXPERIMENT/results.json earlier_rgb.jpeg earlier_infra.jpeg later_rgb.jpeg later_infra.jpeg EXPERIMENT/water.png
```

## Vegetation error labels and the branch update

The nine error codes in the [diagnostic audit](vegetation-errors/audit.json) distinguish stable cells, correct gain and loss, false change on stable vegetation or other cover, missed gain and loss, and either direction reversal. The PNGs keep these codes as palette indices. In the [Las Vegas example](vegetation-errors/Nevada_LasVegas_N_2019_2.png), orange/red and yellow indicate false change on stable vegetation and other stable cover respectively. Pink and violet indicate missed gain and loss. Green and blue indicate correct gain and loss. The same palette applies across all 20 cities.

On the previous model's 20 diagnosis cities, 28,235 false flags occurred on stable vegetation, 12,526 on stable nonvegetation and 106 reversed the direction. Of 52,632 missed direction-specific changes, 51,951 were within two pixels of a reference vegetation boundary. The false-alarm rate among stable cells was 5.20% at boundaries and 1.89% in interiors. It was 19.37% where the dates differed in mean RGB brightness by at least 30 byte levels and 0.37% elsewhere. Those associations do not identify the true cause of individual errors. Independently shifting an unchanged scene by two pixels made the previous model flag 10.15% of interior cells.

The earlier dataset listing stopped at the first 1,000 training filenames. Fetching all four pages exposed 3,653 tiles across 232 named cities. The expanded fit used 237 pairs from 98 cities. Ten separate validation cities selected the vegetation classifier using directional F1 among candidates reaching 64% precision. The paired CNN scored 55.26% validation F1 and the boosted tree scored 56.74%. The latter learns from absolute colors, neighborhood texture, within-scene color ranks and differences in both temporal directions. These changes were tested together. Their individual contributions have not been isolated.

| Same 20 reserved TERRA-CD cities, pooled over direction-specific events | Precision | Recall | F1 |
|---|---:|---:|---:|
| Gallery vegetation v2 | 60.05% | 45.82% | 51.98% |
| Gallery vegetation v3 | 70.17% | 54.16% | 61.13% |
| Sentinel RGB water flags | 2.86% | 4.88% | 3.61% |
| Paired CNN water candidate | 62.79% | 2.05% | 3.97% |

The vegetation model improved F1 in 19 cities. Portland, Maine fell from 55.30% to 55.04%. Recall across cities ranged from 34.2% to 80.4%. Median CPU scoring took approximately 0.8 seconds for the selected classifier and 1.3 seconds for the incumbent on the same machine, excluding upload and the gallery's separate base model. All 20 final gallery overlays reproduced the scored counts. No named city or identical source RGB file crossed training, validation, diagnosis and final partitions. This test uses one tile per new city from the same dataset and sensor family. It does not establish accuracy for other sensors or ordinary photos. [Per-city scores and water error categories](unseen-change-cities.json) · [Partitions and gallery replay](vegetation-release-replay.json).

Controlled error tests exposed a regression before the final gallery check. On unchanged images with a uniform color tint, the unguarded winner flagged 114,454 of 1,152,000 interior cells (9.94%), compared with 814 (0.07%) for v2. The final gallery withholds an estimate if all observed values are explained by an exact monotonic per-channel adjustment or if the common region matches exactly after a shift of up to two grid cells. All 20 tint, 20 dimming and 20 shift controls received an inconclusive outcome. All 20 identical-image controls were evaluated with zero change, and all 20 real test pairs retained full coverage. The checks recognize exact transformations. Mixed lighting, compression, local movement and seasonal differences remain sources of error.

Water changes occupied 78,425 of 15,532,032 training cells (0.50%). Only six validation tiles had any water changes. On the final panel the Sentinel model produced 5,433 false flags on stable dry cells. The stricter CNN reduced those to 16, but recovered just 81 of 3,954 actual changes. It remains a research candidate. The next water experiment should collect paired RGB plus near- and shortwave-infrared observations with shoreline labels, hard dry negatives and an independent sensor/region split.

### Reproduce this comparison

Run from the repository root. The collector restores exact filenames from the committed manifests and downloads the pinned source revision. Training uses NumPy, Pillow, requests, scikit-learn, SciPy, CatBoost with CUDA and PyTorch. Export and evaluation use ONNX and ONNX Runtime. Keep training artifacts in a local experiment directory. GPU training may vary slightly between runs. The branch ships the exact evaluated ONNX vegetation weights.

```sh
python scripts/collect_change_error_cohort.py EXP --replay
python scripts/label_vegetation_errors.py EXP/paired-vegetation-holdout EXP/labels
python scripts/train_relative_change.py EXP/city-cover-78 EXP/change-errors-v3 EXP/models
python scripts/train_context_change.py EXP/city-cover-78 EXP/change-errors-v3 EXP/models
python scripts/evaluate_change_error_cohort.py EXP/change-errors-v3 EXP/models EXP/unseen-change-cities.json
python scripts/verify_change_release.py EXP/city-cover-78 EXP/change-errors-v3 EXP/paired-vegetation-holdout AI/evaluations/2026-12-05
```

The last command verifies the shipped artifact against the committed scores. The 20 reserved cities now belong to this recorded evaluation. Future tuning requires another untouched cohort.

## Registered RGB vegetation release

The gates were committed at `0bafc7e` before evaluation. The 660 training, 120 validation and 120 test pairs come from 55, 10 and 10 distinct DynamicEarthNet locations respectively. Earlier releases had already published results from the test locations. This is a single frozen comparison on a historical benchmark. All model and threshold decisions used training or validation. The final policy and checksums were committed at `fb054f7`. All random sampling and the 2,000 paired location-bootstrap draws used seed 20261205.

| Final directional vegetation metrics | Default Sentinel v2 | Registered v3 |
|---|---:|---:|
| Strict precision | 23.38% | 25.06% |
| Strict recall | 36.46% | 34.81% |
| Strict F1 | 28.49% | 29.14% |
| Precision within 2 pixels | 33.70% | 35.62% |
| Recall within 2 pixels | 52.41% | 50.20% |
| Eligible cells evaluated | 100.00% | 96.50% |

Four test pairs had insufficient alignment evidence. The end-to-end recall denominator includes their reference changes. Strict scoring requires the correct direction at the pixel. The tolerant score allows a reference event of the same direction within a radius of two cells (many-to-one matches are possible). The paired 95% interval for the F1 difference was −0.61 to +2.48 percentage points. For recall the interval was −3.11 to −0.59 points. The observed F1 difference does not establish a regional improvement. The precision/recall release gates apply to pooled point estimates. [Final metrics, intervals and support by location](registered-final.json) · [Paired differences and gate decisions](registered-release-decision.json).

Train-time examples included same-date images displaced by subpixel and 1–3 pixel translations and unchanged labels. Boundary cells had double the change-loss weight. Three candidates used alignment training alone, one-date photometric augmentation, or that augmentation plus valid-mask channel standardization. Validation F1 was 18.29%, 18.65% and 18.01% respectively when used alone. Combining their scores with the registered Sentinel prior gave 22.14%, 22.43% and 22.21%. Only the augmented combined option ships. This comparison does not isolate the effect of boundary weighting. [Training and validation](registered-consensus-validation.json).

Registration uses masked phase correlation with local checks and a tracked-feature fallback. The runtime withholds estimates for insufficient correspondences, residuals above 1.5 grid pixels, or displacement above 12 grid pixels. A four-region tone and displacement fit checks held-out pixels for mixed lighting and local shifts. The final fit accounts for saturated highlights. The 20 known city controls were diagnostic during development. All 60 original perturbations and 80 new half-tint, gradient, local-shift and mixed perturbations abstained. All 20 identical controls had zero flags, all 20 localized edits retained an estimate, and all 20 real urban pairs retained some coverage. A retained estimate does not prove an edit was localized correctly. Irregular shadows, perspective changes, and other sensors remain open. [Per-scene controls](registered-controls.json).

### Reproduction

Use the existing catalog and a data root containing its bronze and silver files, Python 3.12, the AI runtime dependencies, PyTorch with an ONNX exporter, ONNX, and requests. The release weights can be used directly for inference. To reproduce training and validation, run the following from the repository root, placing intermediate artifacts outside Git.

```sh
python scripts/train_registered_vegetation.py DATA_ROOT EXP alignment
python scripts/train_registered_vegetation.py DATA_ROOT EXP augmented
python scripts/train_registered_vegetation.py DATA_ROOT EXP normalized
python scripts/evaluate_registered_change.py DATA_ROOT EXP val EXP/validation.json
python scripts/check_registered_controls.py PRIOR_CITY_DIAGNOSIS FROZEN_CITY_COHORT EXP EXP/validation.json EXP/controls.json
```

The previous section's collector restores the two city folders. To reproduce the historical final comparison from the exact shipped weights, copy `models/rgb-change-v3/model.onnx` to `EXP/augmented.onnx`. Use a fresh output path. The evaluator verifies the frozen weights, code and gate checksums before reading the test labels.

```sh
python scripts/evaluate_registered_change.py DATA_ROOT EXP test EXP/final-replay.json --frozen AI/evaluations/2026-12-05/registered-frozen.json
python scripts/summarize_registered_release.py AI/evaluations/2026-12-05
```

Water training stopped at the data-acquisition gate. The paired infrared scenes have real water and cloud references but lack verified hard-negative subclasses. The [acquisition specification](water-acquisition.md) records regional separation, bands, labels, sources, licensing and expected size. No new water checkpoint or directional water metrics are claimed.

## Translation follow-up

The [v3.1 evaluation and release decision](followup-report.md) includes the validation policy, edit-mask localization, paired fresh-city intervals, Xinjiang transfer results and the four historical abstentions.

The [city cross-validation and Rennes transfer report](city-round-report.md) compares registration, shadow augmentation and per-date vegetation classifiers, and records the consolidation proposal.
