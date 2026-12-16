# Scientific development checks · 15 December 2026

No production classifier or independent test result changed. These commands run from the repository root. Use an external working directory for the arrays and predictions. Keep the native scientific and neural environments separate if necessary.

## Transit classification

The earlier December 11 out-of-fold predictions were matched to the earlier development manifest by signal ID, mission, physical group, label and row order. All 903 rows belonged to training. For each seed (41, 42, 43), predicted positives have decision scores of at least zero. The table gives the mean of the three balanced accuracies, each computed as the average of positive and negative recall.

| Earlier training panel | Signals | Positives | Refitted SVM | Shape boosting | Morphology boosting |
|---|---:|---:|---:|---:|---:|
| Kepler | 676 | 209 | 82.44% | 84.45% | 88.32% |
| TESS | 227 | 104 | 76.25% | 83.09% | 83.92% |

These are recomputed historical development scores, **not** new training on the published 2,208-signal Gold collection. The source was the local December 11 development-predictions.csv (SHA-256 91b01ec79ddf0e9f59969e5f9ce11ce8dea35e6e11d44c83e2b8a9e4bb5087d9). Product-family confounding remains a risk, particularly for TESS.

Run the following with GOLD pointing to extracted Gold and OUT pointing to a new, empty directory outside the repository. Preparation verifies checksums across the release and excludes unresolved or conflicted signals from the training panel. Four outer and three inner folds group by physical star. Use the astronomy environment with NumPy, pandas, PyArrow, SciPy, scikit-learn and Astropy for preparation, classical models and summarization. Neural fits require PyTorch, NumPy and Pillow.

~~~sh
python scripts/transit_benchmark.py prepare "$OUT" --gold "$GOLD"
python scripts/transit_benchmark.py classical "$OUT"
python scripts/transit_networks.py "$OUT"
python scripts/transit_benchmark.py summarize "$OUT"
python -m unittest tests.test_transit_benchmark
~~~

The new benchmark adds fold-fitted PCA plus logistic regression, a two-view CNN, a residual network, multimodal fusion and a chart CNN. Alternate charts rerender the same measured bins and only test sensitivity to style. The sigmoid Brier value is an uncalibrated diagnostic. The summary reports missing arms and paired gain intervals based on resampling whole stars. A fresh cohort and sufficiently precise class recall in both missions are required before release.

## Satellite change detection

The local city archive contains both dates and label files for 48 fitting cities and 10 validation cities. The city sets have no overlap. The development runner uses the production registration and abstention policy, a per-date U-Net and a Siamese U-Net. It reports withheld comparisons as missed in all-pair scores and reports answered-only scores separately. Shadow and two-pixel shift controls assess false change. Replay timings include the existing pipeline, so they cannot establish deployment latency.

~~~sh
python scripts/evaluate_vegetation_unets.py "$ARCHIVE" "$OUT/vegetation.json" --epochs 24
python -m unittest tests.test_vegetation_development
~~~

ARCHIVE contains city-cover-78. Use the imagery environment with PyTorch, OpenCV, ONNX Runtime, NumPy and Pillow. Training uses only the named training files and evaluates only the validation file list. The test folder also houses the validation files.

The included acquisition protocol and [scene manifest](vegetation-scenes.json) identify 12 Sentinel-2 observations across six additional regions. The metadata test checks the seasonal windows and required bands. Scene-wide cloud cover does not verify local pixel quality. This inventory supplies neither independent labels nor a final geographic evaluation. Acquire imagery, verify registration and obtain blinded labels using the [protocol](vegetation-expansion.json) before scoring these regions. Keep RGB water inconclusive.

~~~sh
python scripts/audit_vegetation_catalog.py AI/evaluations/2026-12-15/vegetation-expansion.json "$OUT/scenes.json"
~~~
The December 15 integrity pass verified all 2,208 current array checksums. Six rows were quarantined and 715 were unresolved. No scored physical group or identical array crossed partitions. The SHA-256 of signals.parquet was 7d0fb09c3ac8083a7d599968cf4cb19b6ca890716ac60110e105362d12a495c1.

## Current Gold development comparison

The 929 resolved training signals include 676 Kepler signals (209 positives, 600 stars) and 253 TESS signals (106 positives, 251 stars). Validation and test signals contributed no predictions. Scores average three star-grouped outer-fold runs with seeds 41, 42 and 43. Intervals show paired differences in balanced accuracy in percentage points against the refitted SVM, using 2,000 whole-star resamples. [All metrics, cohort counts and checksums](transit-results.json).

| Model | Kepler balanced accuracy | Kepler gain, 95% interval | TESS balanced accuracy | TESS gain, 95% interval |
|---|---:|---:|---:|---:|
| Catalog SVM | 82.23% | Reference | 75.09% | Reference |
| PCA + logistic regression | 76.06% | -9.85 to -2.38 | 79.89% | -1.01 to +10.54 |
| Shape boosting | 84.09% | -1.24 to +4.89 | 83.97% | +4.06 to +13.50 |
| 1D CNN | 75.11% | -10.24 to -3.83 | 68.73% | -11.58 to -1.05 |
| 1D ResNet | 76.38% | -8.89 to -2.73 | 68.50% | -11.84 to -1.23 |
| Multimodal | 78.74% | -6.43 to -0.45 | 76.82% | -3.70 to +7.16 |
| Chart CNN | 62.54% | -23.67 to -15.57 | 63.60% | -17.58 to -5.63 |
| Same CNN, alternate rendering | 58.42% | -27.72 to -19.72 | 62.17% | -18.48 to -7.67 |

Shape boosting has the highest mean balanced accuracy. The TESS gain merits independent testing. The Kepler interval crosses zero. Positive recall fell from 87.08% to 80.38% on Kepler and from 88.05% to 85.85% on TESS. Chart rendering sensitivity and product-family confounding still require external checks. No classifier was replaced.

## Vegetation development comparison

The benchmark used 48 fitting cities and ten disjoint validation cities. All models answered ten real pairs and ten two-pixel shift controls. All withheld ten shadow controls. Shadow abstention provides no evidence of accurate localization. Directional scores pool pixels within each seed and average across seeds. Intervals resample cities 2,000 times with matched seeds. [Counts and intervals](vegetation-dev.json).

| Model | Directional F1 | Gain recall | Loss recall | Change located | Stable false flags | Shift errors per seed | F1 gain, 95% interval (points) |
|---|---:|---:|---:|---:|---:|---|---:|
| Production | 18.72% | 8.83% | 24.82% | 19.17% | 8.90% | 0 | Reference |
| Per-date U-Net | 39.10% | 24.28% | 48.57% | 40.06% | 6.69% | 1095, 2677, 1292 | +16.39 to +23.63 |
| Per-date, shared footprint | 39.10% | 24.27% | 48.52% | 40.02% | 6.68% | 0, 0, 0 | +16.37 to +23.61 |
| Siamese U-Net | 10.90% | 6.17% | 7.17% | 6.79% | 0.53% | 45, 0, 564 | -13.08 to -2.77 |
| Siamese, shared footprint | 10.91% | 6.20% | 7.16% | 6.80% | 0.53% | 0, 0, 0 | -13.07 to -2.76 |

The initial per-date network flagged unchanged boundaries after a shift. In a follow-up development run, setting the later image equal to the earlier one outside valid overlap before convolution eliminated those errors on these ten controls. Both versions score only supported predictions. The shared-footprint change was developed after inspecting failures and requires independent replication. These results do not cover the earlier 20-pair evaluation or six new regions. Replay times include the original model used for registration, so they do not establish a standalone speed or memory comparison. Water remains inconclusive.
