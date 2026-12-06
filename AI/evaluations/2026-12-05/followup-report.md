# Should the gallery register a small shift and answer?

## How released v3 decides

1. Map the pair to a common 256 × 256 analysis grid.
2. Keep jointly observed pixels, including any valid user-supplied mask.
3. Estimate the displacement using phase correlation and local tiles.
4. When that evidence is weak, try tracked image features.
5. Withhold if alignment cannot be estimated or its residual or displacement is too large.
6. Check for a global color adjustment or a pure grid translation.
7. Check for spatial lighting differences and local warps that can explain the comparison.
8. If any check withholds the pair, return an inconclusive reason with zero eligible predictions.
9. Otherwise align the later date to the earlier grid and combine the vegetation model with the Sentinel prior.
10. Report directional vegetation change on valid overlap. Gallery water remains inconclusive.

## Decision

Ship v3.1 on the development branch as an optional gallery choice. Keep Sentinel v2 as the default. On seven fresh cities v3.1 scored 14.73% strict F1 against 15.34% for v2. The paired difference was −0.62 percentage points (95% interval −2.09 to +1.10), below the promotion requirement. Released v3 and v3.1 produced identical strict scores in all three geographic panels.

The optional release passed its narrower gates. It answered all 80 translated unchanged pairs with zero interior vegetation flags, preserved historical recall and edit IoU, and reduced shadow controls with erroneous estimates from 20 to one. That remaining shadow produced 3,288 false vegetation flags. On the 20 copied edits, v3.1 found only 34.01% of edited cells. On the 20 real city pairs it found 22.15% of annotated change cells when direction was ignored. Reliable localization of real vegetation change remains open.

The branch exposes the policy through the gallery selector, the health model list and the existing multipart endpoint. The response includes the mode, displacement, residual and any reason for withholding. The manifest references the existing v3 and Sentinel weights. A future Azure release would need to package the v3.1 manifest and translation runtime and update its model-list smoke check.

## Experiment

The three systems used frozen weights. The alternative accepts a 0.5–3 analysis-pixel translation only when a half-cell refinement reproduces the later observation exactly across at least 94% of the observed footprint. It runs the models on equally resampled inputs, projects flags back to the earlier grid, and requires residual ≤0.65 px and phase response ≥0.80. If the translation is verified but confidence is insufficient, it abstains. It also withholds smooth exposure-only changes. Other pairs follow released v3. This exact-agreement rule makes the experiment deliberately narrow. Camera noise, compression and genuine edits can all break agreement.

The [gates](followup-gates.json) and [control expectations](followup-control-expectations.md) were committed before evaluation. Settings were chosen on 120 separate validation pairs and controls from ten validation locations. The chosen settings correctly answered 36 of 40 pure shifts with zero false answers and withheld all 30 lighting controls. Abstentions count as misses for reference changes. Strict metrics require the correct direction and cell. Tolerant metrics allow the same direction within a Euclidean radius of two cells.

## Historical DynamicEarthNet benchmark

120 pairs across ten previously reported locations. P and R are precision and recall.

| Model | Strict P | Strict R | Strict F1 | 2 px P | 2 px R | 2 px F1 | Pairs withheld |
|---|---|---|---|---|---|---|---|
| Sentinel v2 | 23.38% | 36.46% | 28.49% | 33.70% | 52.41% | 41.02% | 0.00% |
| Released v3 | 25.06% | 34.81% | 29.14% | 35.62% | 50.20% | 41.67% | 3.33% |
| Candidate | 25.06% | 34.81% | 29.14% | 35.62% | 50.20% | 41.67% | 3.33% |

## Four historical pairs withheld by v3

| Pair | Residual (px) | OpenCV response | Normalized FFT peak | Tracks | Measured limitation | Recovered? |
|---|---|---|---|---|---|---|
| den-5195_3388_13-01-2018-2019 | unavailable | 0.3536 | 0.0759 | 0 | insufficient consistent feature tracks | No |
| den-5195_3388_13-03-2018-2019 | unavailable | 0.0045 | 0.0306 | 4 | insufficient consistent feature tracks | No |
| den-5195_3388_13-04-2018-2019 | unavailable | -0.0658 | 0.0752 | 2 | insufficient consistent feature tracks | No |
| den-5195_3388_13-05-2018-2019 | unavailable | 0.0839 | 0.0354 | 2 | insufficient consistent feature tracks | No |

A residual requires enough matched tracks. A raw FFT peak can exist even when matches cannot establish displacement. The observations do not identify cloud or water as the cause.

## Control results

Rates below use the interior for translations. “Answered FPR” excludes withheld cells. A dash means no cells were answered. Other control scores use the full grid.

| Shift | Mode | Withheld / 20 | Pairs with any false flag | Interior FPR | Answered FPR |
|---|---|---|---|---|---|
| 0.5 px | Sentinel v2 | 0 | 20 | 4.68% | 4.68% |
| 0.5 px | Released v3 | 0 | 20 | 1.55% | 1.55% |
| 0.5 px | Candidate | 0 | 0 | 0.00% | 0.00% |
| 1 px | Sentinel v2 | 0 | 20 | 7.25% | 7.25% |
| 1 px | Released v3 | 20 | 0 | 0.00% | — |
| 1 px | Candidate | 0 | 0 | 0.00% | 0.00% |
| 2 px | Sentinel v2 | 0 | 20 | 13.37% | 13.37% |
| 2 px | Released v3 | 20 | 0 | 0.00% | — |
| 2 px | Candidate | 0 | 0 | 0.00% | 0.00% |
| 3 px | Sentinel v2 | 0 | 20 | 18.18% | 18.18% |
| 3 px | Released v3 | 20 | 0 | 0.00% | — |
| 3 px | Candidate | 0 | 0 | 0.00% | 0.00% |

| Control (20 pairs each) | Model | Withheld | Pairs with flags | Edit IoU | Edit-pixel recall | Outside-edit FPR |
|---|---|---|---|---|---|---|
| identity | Sentinel v2 | 0 | 0 | — | — | 0.00% |
| identity | Released v3 | 0 | 0 | — | — | 0.00% |
| identity | Candidate | 0 | 0 | — | — | 0.00% |
| dim | Sentinel v2 | 0 | 20 | — | — | 5.96% |
| dim | Released v3 | 20 | 0 | — | — | 0.00% |
| dim | Candidate | 20 | 0 | — | — | 0.00% |
| tint | Sentinel v2 | 0 | 20 | — | — | 5.41% |
| tint | Released v3 | 20 | 0 | — | — | 0.00% |
| tint | Candidate | 20 | 0 | — | — | 0.00% |
| half_tint | Sentinel v2 | 0 | 20 | — | — | 2.79% |
| half_tint | Released v3 | 20 | 0 | — | — | 0.00% |
| half_tint | Candidate | 20 | 0 | — | — | 0.00% |
| gradient | Sentinel v2 | 0 | 20 | — | — | 4.48% |
| gradient | Released v3 | 20 | 0 | — | — | 0.00% |
| gradient | Candidate | 20 | 0 | — | — | 0.00% |
| shadow | Sentinel v2 | 0 | 20 | — | — | 4.30% |
| shadow | Released v3 | 0 | 20 | — | — | 3.69% |
| shadow | Candidate | 19 | 1 | — | — | 0.25% |
| local_shift | Sentinel v2 | 0 | 20 | — | — | 6.96% |
| local_shift | Released v3 | 20 | 0 | — | — | 0.00% |
| local_shift | Candidate | 20 | 0 | — | — | 0.00% |
| mixed | Sentinel v2 | 0 | 20 | — | — | 8.79% |
| mixed | Released v3 | 20 | 0 | — | — | 0.00% |
| mixed | Candidate | 20 | 0 | — | — | 0.00% |
| localized_edit | Sentinel v2 | 0 | 20 | 20.64% | 43.70% | 2.90% |
| localized_edit | Released v3 | 0 | 20 | 24.17% | 34.01% | 1.06% |
| localized_edit | Candidate | 0 | 20 | 24.17% | 34.01% | 1.06% |
| real | Sentinel v2 | 0 | 20 | 12.40% | 27.36% | 13.06% |
| real | Released v3 | 0 | 20 | 13.42% | 22.15% | 7.05% |
| real | Candidate | 0 | 20 | 13.42% | 22.15% | 7.05% |

Each copied rectangle covers 1,656 cells. Its boundary is known, but an appearance edit need not be a vegetation change. The real-city row uses differences between the publisher’s per-date vegetation masks. Both checks score the union of directional flags against the edit mask.

## Fresh locations

Seven previously unreported central-city pairs, one per city. The [registry](followup-location-registry.json) freezes the names, coordinates, source partition and checksums for both dates and both independent publisher masks. Some images belong to the publisher’s training folders. None was used to train or select these project models according to the checked project records. City-centroid separation is a geographic screen. Prior exposure in upstream encoder pretraining is unknown.

| Model | Strict P | Strict R | Strict F1 | 2 px P | 2 px R | 2 px F1 | Pairs withheld |
|---|---|---|---|---|---|---|---|
| Sentinel v2 | 13.99% | 16.98% | 15.34% | 50.10% | 42.05% | 45.72% | 0.00% |
| Released v3 | 17.89% | 12.52% | 14.73% | 59.29% | 33.73% | 42.99% | 0.00% |
| Candidate | 17.89% | 12.52% | 14.73% | 59.29% | 33.73% | 42.99% | 0.00% |

| Paired strict F1 difference | Observed (points) | 95% location-bootstrap CI (points) |
|---|---|---|
| v3 minus v2 | -0.62 | -2.09 to +1.10 |
| register_then_predict minus v2 | -0.62 | -2.09 to +1.10 |
| register_then_predict minus v3 | +0.00 | +0.00 to +0.00 |

The intervals use 2,000 paired draws of seven locations with seed 20261205. One tile per city limits the precision of geographic generalization claims.

## Xinjiang transfer

The same 36 Landsat-SCD pairs cover three spatial groups. Here the labeled transitions into and out of farmland are a proxy for directional vegetation change. Unchanged cells have no absolute cover class.

| Model | Strict P | Strict R | Strict F1 | 2 px P | 2 px R | 2 px F1 | Pairs withheld |
|---|---|---|---|---|---|---|---|
| Sentinel v2 | 44.38% | 55.51% | 49.33% | 60.70% | 73.49% | 66.48% | 0.00% |
| Released v3 | 47.26% | 45.41% | 46.31% | 64.64% | 60.73% | 62.62% | 13.89% |
| Candidate | 47.26% | 45.41% | 46.31% | 64.64% | 60.73% | 62.62% | 13.89% |

| Water diagnostics | Gain TP / FP / FN | Loss TP / FP / FN | False water / known dry-transition cells |
|---|---|---|---|
| Sentinel v2 | 0 / 577 / 619 | 0 / 622 / 1446 | 322 / 300762 |
| Released v3 | 0 / 431 / 619 | 0 / 518 / 1446 | 263 / 300762 |
| Candidate | 0 / 431 / 619 | 0 / 518 / 1446 | 263 / 300762 |

Water training stopped at the [data check](followup-water-status.json). Existing infrared water/cloud labels do not identify the required date-matched shadows, dark roofs, asphalt and burn scars. Stable-dry and stable-water class rates cannot be estimated from this transfer label scheme.

## Reproduction

Use the parent release and its pinned data, weights and ONNX/OpenCV dependencies. Run the registry collector first with network access. The development data root defaults to the sibling project-organization-2026-10-25 checkout. The city control inputs and fresh cache sit under Work/output. See the [previous release instructions](README.md) for restoring the control cohorts. The validation selection must exist before the other panels. The final test and fresh runners refuse to overwrite their recorded results. For an independent rerun, use a disposable checkout with new output paths.

```sh
python scripts/followup_registry.py
python scripts/followup_ablation.py val
python scripts/followup_ablation.py test
python scripts/followup_localization.py
python scripts/followup_ablation.py xinjiang
python scripts/followup_ablation.py fresh
```

Per-case counts are available for [validation](followup-val.json), [historical test](followup-test.json), [localization](followup-localization.json), [Xinjiang](followup-xinjiang.json) and [fresh cities](followup-fresh.json).

## Integration verification

The existing multipart endpoint returned v3.1 predictions with all three modes. The gallery test selected the model through the health response. The deployed package configuration is outside this branch release. On 30 comparison cases drawn from five validation pairs, the packaged predictor matched the frozen evaluator on every eligible vegetation cell, valid mask and abstention reason. These checks used validation observations only.

The backend suite recorded 227 passes and 13 skips. All 99 frontend tests passed. Lint, the production build, documentation validation and whitespace checks passed. The production build reported its bundle-size warning.
