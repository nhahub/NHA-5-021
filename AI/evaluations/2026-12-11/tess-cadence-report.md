# TESS product-family challenge

The original development panel contained 227 eligible TESS signals. Of 105 two-minute signals, 100 were positive. Of 122 FFI and QLP signals combined, only four were positive. Inferring the label solely from product family reached 96.04% balanced accuracy in grouped development folds. This is a sampling shortcut.

The follow-up deliberately selected the opposite combinations. It supplied 24 two-minute negatives and two QLP positives, all on distinct training stars. The frozen product-family rule misclassified every one. These 26 stars are a training diagnostic. They cannot establish independent production accuracy.

| Development model | Correct negatives out of 24 (seeds 41 / 42 / 43) | Correct positives out of 2 |
|---|---:|---:|
| catalog_svm | 14 / 14 / 14 | 2 / 2 / 2 |
| shape_boosting | 19 / 19 / 19 | 2 / 2 / 2 |
| morphology_boosting | 19 / 20 / 19 | 2 / 2 / 2 |

No holdout predictions were made. Keep the deployed classifier pending independent validation. Collect additional examples across product families and both labels.

[Challenge results](tess-cadence-challenge.json) · [Original shortcut audit](tess-cadence-shortcut.json) · [Frozen development protocol](transit-development-protocol.json) · [Gold dataset](https://github.com/HassanG04/AI_in_Space/releases/tag/lightcurves-gold-2026-12-12)
