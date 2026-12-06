# Vegetation abstention and false alarms

On the 24 previously examined Rennes tiles, the existing gate withheld 13 for unreliable alignment and eight for insufficient alignment evidence. Removing reference change pixels solely for a diagnostic fit did not recover the missing geometric evidence consistently. A changed scene can destabilize matching, but the evidence does not support a general explanation that real change alone inflated a lighting residual.

| Rennes arm | Answered | All-pairs directional F1 | Answered-only F1 | All-pairs localization recall | Stable pixels falsely flagged |
|---|---:|---:|---:|---:|---:|
| v2 | 24/24 | 19.44% | 19.44% | 40.42% | 35.51% |
| v3.1 | 3/24 | 13.67% | 33.95% | 8.14% | 1.51% |
| Per-date vegetation, previous gate | 3/24 | 15.86% | 35.37% | 14.93% | 1.99% |
| Per-date vegetation, revised gate | 5/24 | 15.37% | 26.73% | 18.84% | 4.38% |

The revised gate uses spatially distributed reciprocal feature matches and robust translation consensus. A fallback looks for independent edge patches that agree on a translation. The first feature-only attempt recovered zero additional tiles. Edge consensus recovered one stable tile and one change-enriched tile. The mean F1 difference from the previous per-date gate was −0.49 points, within the earlier 1.63-point seed noise floor. The increase in stable false flags matters even though two additional tiles received answers.

| Fraction of labeled pixels changed | Tiles | Original withheld | Revised withheld |
|---|---:|---:|---:|
| None | 12 | 11/12 | 10/12 |
| Above zero through 5% | 3 | 3/3 | 3/3 |
| Above 5% through 20% | 1 | 1/1 | 1/1 |
| Above 20% | 8 | 6/8 | 5/8 |

The robust local exposure fit evaluates held-back pixels. A second check allows RGB rounding when testing a smoothly varying brightness field. Rockville's shadow-only pair changed from 3,288 full-grid false flags to an abstention. All 20 shadow controls were withheld. In the existing v3.1 inference replay, all 60 original and 80 mixed controls had zero flags, 80 synthetic shifted unchanged pairs received estimates with zero interior flags, and all 20 real city and 20 localized-edit pairs remained answered. These control counts apply to that replay. They do not measure accuracy of a different learned head.

Results and per-tile residuals are in [the final Rennes run](rennes-final-gate.json). The feature-only attempt is in [the first gate run](rennes-gate.json) and individual controls are in [the regression replay](edge-gate-controls.json).

    python scripts/evaluate_rennes_gate.py LOCAL/rennes.json
    python scripts/replay_satellite_gate_controls.py LOCAL/controls.json
    python -m unittest tests.test_satellite_research_gate

The scripts use the December 5 source caches and geographic registry. The controls also require the shipped ONNX Runtime dependencies. There is no production gate change in this experiment.
