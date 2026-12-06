# Transit classification on the fixed mission/star split

The catalog-only RBF SVM reached 81.64% balanced accuracy on 2,017 signals from 1,815 held-out stars. The paired gain over the shipped SVM at the full eligible training size was 0.00 points (95% star-bootstrap CI 0.00 to 0.00). The incumbent qualifies for retention. These measurements do not evaluate the restored flux views.

| Training signals | Seeds | Accuracy | Balanced accuracy |
|---:|---|---:|---:|
| 1,500 | 41–43 | 79.33–79.57% | 80.90–81.31% |
| 5,000 | 41–43 | 79.62–79.82% | 81.35–81.67% |
| 6,071 (all eligible) | 41–43 | 79.82% | 81.64% |
| 10,000 | unavailable | — | — |

Full-size ROC-AUC was 0.881 and average precision was 0.781. The [machine-readable curves](catalog-learning-curve.json) contain all four metrics, intervals and signal counts for every seed. Unresolved dispositions, held-out stars and repeated quarters of one star cannot supply the additional independent training labels needed for the 10,000-signal arm.

The original training contract at 4325538 admits 2,018 test rows. Applying today's duration-shorter-than-period validation removes exactly Kepler:K06549.01 (13.93-hour transit, 0.540246-day orbit). Group assignment precedes filtering and matches the shipped split construction.

The two-branch reference CNN was trained with masked global/local views of the shipped historical sample. On 53 validation signals from 37 stars, accuracy was 75.47%, 73.58% and 75.47% for seeds 41, 42 and 43. Validation selected the epoch. These are development results and carry no promotion decision. [Validation metrics](cnn-legacy-validation.json)

## Reproduce

Use the dependencies and local cache layout in the [light-curve data card](../../../data/lightcurves/restored-data-card.md). GOLD contains arrays from complete archive stars. MODEL_PYTHON needs PyTorch in addition to NumPy. Use fresh JSON output paths for frozen results.

    python scripts/restored_learning_curve.py LOCAL/catalog-learning-curve.json
    python scripts/prepare_transit_reference.py GOLD --cache CACHE
    python scripts/restored_learning_curve.py --gold GOLD LOCAL/gold-learning-curve.json
    MODEL_PYTHON scripts/train_transit_reference.py GOLD/reference-panel.npz
    python scripts/summarize_transit_reference.py GOLD LOCAL/gold-reference-cnn.json

The two SVMs and CNN use a common Gold test panel. The scored-image comparison uses the shipped plot renderer and classifier margin and reports endpoint abstentions. The catalog-only table is a separate, larger cohort. The final Gold curve depends on the full archive assessment.
