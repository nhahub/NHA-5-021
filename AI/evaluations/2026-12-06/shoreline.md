# Shoreline sensitivity on matched windows

Neither model family passed the water gate. The original center-window test measured only stable ground and water. The supplementary test recovered **362 gains and 519 losses** among 32,523 jointly usable pixels. All models missed every labeled loss. The per-date Prithvi head exceeded the 1.22% dry false-flag limit by 7.75 percentage points.

| Arm | Gain precision | Gain recall | Gain F1 | Gain IoU | Loss recall | Dry false flags | Stable-water false flags |
|---|---:|---:|---:|---:|---:|---:|---:|
| RGB v2 | 0.84% | 2.76% | 1.29% | 0.65% | 0% | 6.70% | 3.06% |
| RGB per-date v3 logits | undefined | 0% | 0% | 0% | 0% | 0% | 0% |
| Six-band Prithvi per-date | 1.35% | 4.60% | 2.08% | 1.06% | 0% | 8.97% | 6.07% |
| Six-band Prithvi paired | undefined | 0% | 0% | 0% | 0% | 9.23% | 24.11% |

Loss F1 and IoU were zero for every arm. Loss precision was zero except for RGB per-date, which made no predictions. A seed-mean precision is undefined if any seed made zero predictions. Per-date Prithvi's combined directional F1 was 1.28% versus 0.91% for v2, with a paired two-region 95% interval of 0.00 to +0.37 points for the difference. That interval does not establish superiority. The paired head scored zero. The [matched report](shoreline-comparison.json) includes both comparator intervals, per-direction metrics, counts, provenance and abstention denominators.

## Sampling and limits

Before scoring, we [froze the window rule](shoreline-protocol.json). It searches clear reference imagery outside the original window. It gives priority to windows with both directions of change and uses total changes as a tiebreaker. No model prediction enters selection, fitting or threshold choice. The original test regions are already known. These are separate windows within those regions, deliberately enriched for change. The [original stable-window measurements](prithvi-regional-metrics.json) are reported separately.

The Swedish window had 302 usable cells and 12 gains. The Ugandan window had 32,221 usable cells, 350 gains and 519 losses. Zomba supplied no disjoint window with a clear labeled transition. Uganda is the only location with measured losses. Confidence intervals from two event clusters are descriptive and highly discrete.

The original training and validation windows, encoders, seeds and threshold selection were reused. Sentinel-2 L2A true-color pixels were averaged to the same 30 m footprint for RGB references. Categorical outputs use nearest-neighbor resampling back to the 224-pixel grid. The six-band heads use calibrated observations. Their scores do not represent website inference.

    python scripts/acquire_shoreline_windows.py FLOODS SUPPLEMENT
    python scripts/evaluate_prithvi_floods.py SUPPLEMENT WEIGHTS LOCAL/shoreline-prithvi.json
    python scripts/score_shoreline_references.py SUPPLEMENT LOCAL/shoreline-prithvi.json LOCAL/shoreline-comparison.json

See the [main report](README.md) for the environment, source terms and cache layout.
