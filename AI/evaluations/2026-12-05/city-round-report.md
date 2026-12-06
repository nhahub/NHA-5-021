# One vegetation model with a shared registration step

## Decision

The augmented per-date vegetation head is the candidate for further verification. On the 20 previously reported Sentinel-2 city pairs it localized 52.64% of annotated vegetation changes, versus 22.15% for the current optional model. On city-disjoint cross-validation it gained 25.63 strict directional F1 points over Sentinel v2 (95% paired city interval +22.09 to +29.57). The average shadow and stable-ground rates were within the measured seed noise. One seed produced more shadow flags than v3.1. The candidate failed the separate Rennes transfer check. Keep Sentinel v2 as default and retain both registered options. The proposed consolidation is for approval only.

## Development results

Percentages are pooled over eligible reference cells. Strict F1 requires the correct gain/loss direction. Localization recall counts either direction inside a reference change. The stable-ground column counts false changes on unchanged cells of real scenes. Shadows and identity pairs have no underlying ground change. Withheld predictions count as misses on changed cells. Each trained arm reports the mean of three seeds.

| System or experiment | F1, 27 cities | 95% paired F1 difference vs v2, points | Localization recall, 20 cities | Stable-ground false flags | Shadow false flags |
|---|---:|---:|---:|---:|---:|
| v2 | 19.84% | +0.00 to +0.00 | 27.36% | 13.06% | 4.300% |
| v3 | 20.96% | -0.70 to +3.02 | 22.15% | 7.05% | 3.689% |
| v3.1 | 20.96% | -0.70 to +3.02 | 22.15% | 7.05% | 0.251% |
| E0a | 19.49% | -0.62 to -0.13 | 26.72% | 12.80% | 0.284% |
| E2-frozen | 7.97% | -16.61 to -8.27 | 9.76% | 10.17% | 0.591% |
| E0b-paired | 27.02% | +2.23 to +12.74 | 17.50% | 0.39% | 0.000% |
| E0b-paired-aug | 21.75% | -3.70 to +7.80 | 13.82% | 0.25% | 0.000% |
| E2 | 48.61% | +24.94 to +32.94 | 57.61% | 7.07% | 0.197% |
| E2-aug | 45.46% | +22.09 to +29.57 | 52.64% | 6.89% | 0.245% |

The 20-city score uses 128,066 labeled change cells and 1,182,654 stable cells. All arms returned zero flags on the 20 identity controls. The burned seven cities belonged only to development folds. Three nine-city folds shared the same assignments across arms. Each new fit used 48 separate training cities plus the 18 cities outside its scored fold. Validation for the noise measurement used another ten cities. A hash check covered 170 distinct source images from 85 provider city IDs and found no cross-partition duplicates. Grouping used provider IDs. Historic encoder pretraining exposure remains unknown. [Fold results](city-round-crossfit.json) · [Image and label audit](city-round-lineage.json) · [Comparisons and intervals](city-round-comparison.json)

Seed variation was measured before interpreting differences. On the separate ten-city validation panel, seeds 41, 42 and 43 gave ranges of 1.63 points for strict F1, 1.62 for localization recall, 0.43 for stable false flags and 0.13 for shadow false flags. Differences below the respective floor count as no difference. These are empirical floors from the reference learner. The city interval uses 2,000 paired resamples of the 27 evaluation cities, conditioned on fitted models. It does not capture all uncertainty from retraining. [Frozen protocol](city-round-protocol.json) · [Noise measurements](city-round-audit.json)

The TERRA-CD reference masks come from a provider classification procedure using spectral indices and sample validation. Different cities test generalization across locations under the same reference procedure. Matching that procedure is easier than transferring to a different sensor and land-cover definition. [Dataset authors’ methods](https://arxiv.org/html/2605.14651v1)

## Registration and shift training

E0a uses the v2 weights, the same registration support as v3.1 and the same withholding rules. Compared with raw v2, its strict F1 difference was −0.35 points. This is **no difference** under the 1.63-point floor. Compared with v3.1 it found more real-city changes (26.72% versus 22.15%) and also flagged more stable pixels (12.80% versus 7.05%). Switching from v2 to v3 also changes the prediction head and training objective, so this comparison alone cannot assign causality to augmentation.

A second control trained the v3 architecture on the original 660 pairs for 480 steps, with identical seed, crop draws, loss, photometric perturbations, overlap masks and inference settings. Only the image shift on unchanged training crops was disabled. On the 27 cities it scored 20.71% F1 versus 20.96% with shift training, **no difference**. Removing the shift raised 20-city localization recall from 22.15% to 24.77% and the stable-pixel false-flag rate from 7.05% to 9.53%. This single-seed intervention shows a sensitivity/false-alarm trade-off. It does not support blaming shift augmentation for the large cross-domain accuracy gap. [Matched fit and per-city counts](city-round-matched-training.json)

## Shadow failure and head design

The failing tile was Rockville, Maryland. Under the same simulated shadow applied to all 20 sources, v3.1 rejected 19 comparisons with a 99.9th-percentile channel error of 1.07–1.94 intensity levels. Rockville reached 2.10 against a strict cutoff of 2.00. Its worst error was 2.89, within the other cutoff of 4. The comparison therefore passed through to the vegetation classifier, which produced 3,288 false flags. The light-only controls expose a boundary in the withholding rule. They do not establish that a looser cutoff would be safe when true change and shadow coexist. [Per-shadow diagnostics](city-round-frozen.json)

The paired vegetation classifier with augmentation reduced its shadow flags to zero for all three seeds, including before withholding, but localized only 13.82% of real changes. Reading the existing v3 per-date cover outputs directly also performed poorly. Retraining per-date vegetation classifiers on city land-cover masks was the change associated with better localization. Augmentation reduced the per-date model’s CV F1 from 48.61% to 45.46% and its localization recall from 57.61% to 52.64%. Its false-flag rates were within the measured seed variation. Plain E2 missed the predeclared strict no-increase criterion on development stable cells by 0.02 points, an amount well inside the noise floor.

E2 with augmentation produced 3,123, 3,333 and 3,192 post-gate shadow flags across the 20 controls. Its mean meets the numerical development gate. Its worst seed exceeded the 3,288 reference by 45 pixels. Without the withholding rule it produced 91,054–95,718 shadow flags. Most of the protection still comes from checking whether lighting alone explains the image pair. [Seed-by-seed results](city-round-comparison.json)

## Independent geographic check

We obtained new aerial pairs from Rennes, France. We verified the per-date files against the pinned archive, used the original Urban Atlas land-cover legend, and excluded unclassified cells and wetlands. Agricultural and forest land count as vegetation in this transfer test. This measures a directional **land-use proxy** at 0.5 m resolution. It cannot capture seasonal greenness within the same class. Rennes is a single new region, so a location-bootstrap confidence interval for the holdout is unavailable. [Original class definitions](https://rcdaudt.github.io/hrscd/) · [Pinned HRSCD-Clean data](https://huggingface.co/datasets/EPFL-ECEO/HRSCD_clean/tree/b4ff0fe0c32fe105ab453592c55b173b6b624ece)

**Random geographic test sample.** Of 32 tiles, 17 had eligible reference pixels, totalling 1,083,888. All were stable. The false-flag rates for v2, v3.1 and augmented E2 were 43.06%, 1.02% and 3.78%. Registration withheld 31 of 32 pairs. This panel supports a stable-cell assessment only. The false-flag denominator includes withheld cells, so a low rate here can reflect withholding. A meaningful change-recall comparison requires positive reference cells. [Registry](city-round-holdout-registry.json) · [Per-tile results](city-round-holdout.json)

**Supplementary geographic validation partition.** After finding no positives in the original random sample, we froze a label-stratified rule for the publisher’s separate validation partition, retained the original result and used the same models and thresholds. The additional panel includes 12 stable tiles and 12 with directional reference changes, totalling 201,152 eligible change cells. The three training seeds were refit on 75 development cities, with no French data in the fit. Scores on this enriched panel describe the selected mix. They do not estimate region-wide prevalence. [Supplement protocol](city-round-enriched-protocol.json) · [Frozen identities and labels](city-round-enriched-registry.json) · [Scored tiles](city-round-enriched.json)

| System or experiment | Strict F1 | Difference vs v2, points | Localization recall | Stable false flags |
|---|---:|---:|---:|---:|
| v2 | 19.44% | +0.00 | 40.42% | 35.51% |
| v3 | 13.67% | -5.77 | 8.14% | 1.51% |
| v3.1 | 13.67% | -5.77 | 8.14% | 1.51% |
| E0a | 18.21% | -1.22 | 11.79% | 2.44% |
| E2-frozen | 12.57% | -6.86 | 8.79% | 2.81% |
| E0b-paired | 0.84% | -18.60 | 0.42% | 0.02% |
| E0b-paired-aug | 0.40% | -19.03 | 0.20% | 0.01% |
| E2 | 15.79% | -3.65 | 13.79% | 2.55% |
| E2-aug | 15.86% | -3.57 | 14.93% | 1.99% |

Augmented E2 scored 15.86% strict F1 versus 19.44% for v2. The −3.57-point difference exceeded the measured F1 noise floor in the unfavorable direction. Plain and augmented E2 differed by 0.07 points on this panel, **no difference**. The registration policy withheld 21 of 24 pairs, including ten of the twelve change-positive tiles. Those withheld tiles contained 142,319 of the 201,152 true change cells (70.75%). The gate itself therefore limited attainable recall, independent of the downstream vegetation head. Among the remaining tiles, predictions also missed changes. This result rules out promotion under the frozen criteria.

## Water

The first water experiment read the existing per-date three-class probabilities and compared the most likely cover class across dates. The 36 Xinjiang Landsat pairs had 619 valid gain pixels and 1,446 loss pixels. The head predicted zero water transitions, yielding zero recall for each direction and undefined precision. Water training stopped at this gate. Further training would also require the previously specified date-matched hard-negative references. [Per-pair Xinjiang counts](city-round-water-probe.json) · [Data specification](water-acquisition.md)

## Consolidation proposal for approval

1. Keep the current website choices available during verification. Use the augmented per-date vegetation head as the single candidate and v2 as the reference. Store experiment IDs in evaluations; a new shipped model directory is unnecessary.
2. Separate registration, coverage and lighting checks into one shared preprocessing step. Return displacement, usable overlap, abstention reason and measured area through the existing API. Run the single vegetation predictor once on accepted observations. Keep water inconclusive.
3. Before switching the default, verify direction and localization on multiple new regions with real changes, including aligned and partly misaligned pairs, shadow-plus-change cases and difficult stable scenes. Require gains above the frozen seed floor and paired geographic intervals above zero. Check per-seed false flags and the share of withheld pairs alongside pooled rates.
4. After approval and a passing external check, retain the existing default API identifier as a compatibility alias, verify gallery and saved-client responses, and keep a rollback reference. Retire the duplicate gallery entries and old weights only after a separate removal approval.

## Reproduction

Use the same repository data and runtime as the [previous evaluation](followup-report.md). The city forests require scikit-learn. Frozen and matched-network comparisons require OpenCV, ONNX, ONNX Runtime and the training environment. The scripts use the repo-adjacent data/cache locations in `city_round_data.py`. Holdout collectors use selective archive reads with member hashes. Dedicated held-out score files are write-once. To reproduce a held-out score, use a separate experiment checkout and output directory.

```text
python scripts/city_round_water.py
python scripts/audit_city_round.py
python scripts/city_round_frozen.py
python scripts/city_round_train.py
python scripts/summarize_city_round.py
python scripts/city_round_matched.py
python scripts/city_round_holdout.py
python scripts/city_round_frozen.py --holdout
python scripts/score_city_round_holdout.py
python scripts/collect_city_round_strata.py
python scripts/city_round_frozen.py --holdout --panel enriched
python scripts/score_city_round_holdout.py --panel enriched
```


The full backend suite ran 243 tests with 230 passes and 13 skips. Three additional checks in this round cover directional counts, stable-only scoring and city grouping. All three are included in the total.
