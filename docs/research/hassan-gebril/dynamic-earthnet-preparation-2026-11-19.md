# DynamicEarthNet collection and preparation — 19 November 2026

## Scope and current execution state

Owner: Hassan Gebril, branch `hassan-gebril`, features F3/F4. The owner authorized
working on the shortlisted datasets and publishing the verified work to this
branch. This increment collects the compressed DynamicEarthNet distribution and
prepares vegetation/water gain-loss comparisons. It does not merge `main`.

Collection and preparation are complete locally: the 7,085,823,166-byte archive
passed CRC checks for all 109,576 files. Its recorded SHA-256 is
`38a846be3c54df7b3e22a364aa8711c1839a681676b43f9b7a97b49d943a4870`.
All 1,800 monthly observations decoded correctly. There are 900 same-month
annual pairs: 660 train, 120 validation and 120 reserved test, grouped into
55/10/10 source locations. No pair was lost during preparation.

The [quality report](../../../data/Imagery_Data/gold/catalogs/dynamic-earthnet-quality-v1.json)
records the exact source, class counts, split and processing hashes. Offline
verification compared all 3,675 extracted image/label files against their saved
hashes and recomputed all 900 semantic and gain/loss mask pairs. The original
split file is retained separately as the 3,676th extracted source file.

The [image audit](../../../data/Imagery_Data/gold/catalogs/dynamic-earthnet-spatial-audit-v1.json)
found zero exact duplicate observation groups and no supported cross-split
overlap among 2,400 January/July comparisons. Of 225 annual pairs sampled for
registration, 168 had sufficient reciprocal matches; none exceeded the
six-pixel displacement flag. The remaining 57 were not verified by this method.
This is a sampled diagnostic, not full geographic or alignment certification.

The first neural experiment also completed. Dataset preparation is complete for
this benchmark increment; the fitted baseline does **not** meet scientific
acceptance. Numerical evidence and remaining work are below.

## Source and representation

The [original DynamicEarthNet data](https://mediatum.ub.tum.de/1650201) and
[validation/test label supplement](https://mediatum.ub.tum.de/1738088) are published
by TUM under CC BY-SA 4.0. Cite Toker et al., *DynamicEarthNet: Daily Multi-Spectral
Satellite Dataset for Semantic Change Segmentation*, CVPR 2022.

This collection uses the [SitsSCD authors' compressed distribution](https://github.com/ElliotVincent/SitsSCD),
from their work *Satellite Image Time Series Semantic Change Detection: Novel
Architecture and Analysis of Domain Shift*. Its public Drive file ID is
`1cMP57SPQWYKMy8X60iK217C28RFBkd2z`. The inspected release has 7,085,823,166 bytes.
The downloader records retrieval time, SHA-256, byte count and ZIP integrity.
The retained SHA-256 is an NVIP snapshot checksum, not a checksum independently
published by the dataset authors.

Each nominal daily observation consists of a three-channel RGB JPEG and a
one-channel near-infrared JPEG. These decode to uint8 values, 0–255, on a
1024 × 1024 grid. **Do not apply a surface-reflectance scaling formula or derive
physical NDVI from these compressed values.** Original calibrated data would be
required for that purpose. The release has no geographic transforms or sensor
quality masks; source location IDs and the authors' temporal grid support the
benchmark pairings. Exact exposure times remain unknown.

## Preparation rules

1. Preserve the complete source ZIP. Verify its byte count, retained snapshot
   hash and every member's ZIP CRC before preparation.
2. Decode the 24 exact monthly dates that have labels for each source location.
   Keep unlabelled daily observations inside the original archive rather than
   generating invented daily labels.
3. Validate image modes, shapes and types; reject unknown label codes. Preserve
   extracted original bytes and their hashes separately from derived masks.
4. Use the supplied 55/10/10 split by complete location. Dates, crops and both
   sides of every comparison stay in the same split. Check decoded duplicates
   across splits and run image-only spatial/registration diagnostics.
5. Pair each calendar month in 2018 with that month in 2019. This reduces one
   obvious seasonal mismatch but does not remove acquisition, seasonal or
   gap-filling effects. All-zero encoded pixels are excluded from both dates;
   this is a padding heuristic, not verified cloud detection.
6. Save the exact semantic transition and separate gain/loss flags. Do not
   smooth source labels or relabel them to improve a model's score.

## Data dictionary

| Field/product | Meaning and units |
|---|---|
| `aoi` | Source location identifier; it is not a verified country name |
| `nominal_date`, `day_index` | Frame date and zero-based day offset from 2018-01-01; gap-filled pixels may originate on other dates |
| `rgb_path`, `infrared_path` | Original extracted JPEGs; uint8 feature values, not physical units |
| `label_array_path`, `label_month_index` | Source uint8 array of 24 monthly class maps and selected month |
| `decoded_sha256` | Exact decoded four-channel image identity for duplicate checks |
| `transition_path` | Derived uint8 PNG: `7 * before_class + after_class`; 255 means excluded |
| `gain_loss_path` | Derived uint8 PNG with four independent bits; 255 means excluded |
| `valid_pixels` | Count retained by both dates' encoded-padding filter |
| `crs`, `spatial_footprint`, `observation_time_utc` | Null where unavailable; no coordinates or exposure times are fabricated |

Land-cover codes are 0 impervious surface, 1 agriculture, 2 forest/other
vegetation, 3 wetlands, 4 soil, 5 water and 6 snow/ice. The source class convention
is documented in the [distribution's dataset configuration](https://github.com/ElliotVincent/SitsSCD/blob/main/configs/dataset/dynamicearthnet.yaml)
and original paper. This preparation retains all seven classes, including snow.

Gain/loss flags are bit 1 vegetation gain, bit 2 vegetation loss, bit 4 water
gain and bit 8 water loss. Vegetation combines classes 1 and 2; water is class 5.
Wetlands remain separate. A water-to-forest pixel therefore has transition code
37 and flag value 9, representing both vegetation gain and water loss. Agriculture
to forest remains visible in the full semantic transition but is not a gain of
total vegetation area. Within-class changes are outside this label definition.

## Reproduction

Use Python 3.12 and `requirements/requirements-imagery-spatial.txt` in an isolated environment.
The CUDA installation command is documented in that requirements file. Collection
and preparation need only the base imagery dependencies; spatial diagnostics
add OpenCV, while the optional neural experiment adds PyTorch.

```text
python scripts/download_dynamic_earthnet.py
python scripts/prepare_dynamic_earthnet.py
python scripts/audit_dynamic_earthnet.py
python scripts/validate_dynamic_earthnet.py
python scripts/review_dynamic_earthnet.py
python scripts/train_dynamic_earthnet_baseline.py
```

The source ZIP and extracted monthly originals belong under
`data/Imagery_Data/bronze/raw/dynamic-earthnet/`. Derived PNG masks belong under
`data/Imagery_Data/silver/processed/dynamic-earthnet-v1/`. Both are ignored by Git.
Portable indexes, hashes and reports belong under `data/Imagery_Data/gold/catalogs/`.
The local review page is `output/dynamic-earthnet-review/index.html`; its coloured
overlays come from supplied reference labels, not model predictions.

The baseline fits a shared four-band land-cover model and compares its
predictions at both dates. It uses only training locations for updates and fixed
validation crops for checkpoint selection. The reserved test split is not scored.
Inspect the saved metrics for the actual budget and outcome; a short baseline
does not establish a converged model, global accuracy or transfer to Landsat.

## Measured baseline and verification

The model has 488,247 parameters and uses RGB plus infrared input. The run made
480 optimizer updates (six rounds × 80, eight 128 × 128 crops per update),
or 3,840 sampled crop instances. The training/validation loop took 148 seconds
on the local GPU, excluding collection, preparation and audits. This is a small
initial experiment, not completion of model development.

Each validation pass used four fixed 256 × 256 crops from every validation
pair: 31,457,280 paired pixels, covering 25% of each image. The selected
checkpoint is round 1, chosen by average IoU across the four change types.
Later land-cover training reduced training loss but did not improve that change
metric. Validation was reused for selection; it is not an independent final test.

| Predicted change | Precision | Recall | IoU |
|---|---:|---:|---:|
| Vegetation gain | 19.83% | 22.21% | 11.70% |
| Vegetation loss | 28.61% | 38.23% | 19.56% |
| Water gain | 4.34% | 12.45% | 3.32% |
| Water loss | 19.95% | 28.73% | 13.35% |

Four-change mean IoU is 11.98%; single-date land-cover mean IoU is 24.46%
over classes present in the selected validation result. Agriculture and wetland
IoU are zero. Snow/ice has no validation reference pixels and its IoU is undefined.
Do not interpret the latter as perfect performance. False positives are frequent,
especially for water gain. These metrics use different labels and sampling from
the Landsat runs and must not be compared as a direct leaderboard.

The [numerical result](results/dynamic-earthnet-baseline-v1.json) preserves the
confusion matrix, counts, model/data/code hashes and experiment settings.
The [learning history](results/dynamic-earthnet-learning-history-v1.json) records
every validation round. Model weights and executed source snapshots remain under
ignored `output/dynamic-earthnet-baseline-v1/`; the reserved test set was not
scored. Further work should compare a paired change objective, class-aware
sampling and pretrained spatial features, while preserving location separation
and documenting each experiment. This run alone does not isolate underfitting
from class imbalance, domain shift or post-classification error amplification.

Verification executed locally:

- Archive size, retained SHA-256 and CRC integrity for all 109,576 members.
- Decode/shape/type/label checks for all 1,800 monthly observations; zero unknown
  label values or exact decoded-image duplicate groups.
- SHA-256 checks for 3,675 extracted image/label files; all 900 derived mask pairs
  independently recomputed from the preserved labels.
- Image audit: 2,400 cross-split comparisons and 225 annual registration samples,
  with the supported/unsupported outcomes stated above.
- Complete Python suite: 152 passed, no failures, errors or skips; two Node client
  tests passed. Project snapshot integrity and all 79 AI-data checks also passed.
- Documentation structure/link checks and `git diff --check` passed. Documentation
  validation does not verify scientific correctness.

The first browser test attempt could not launch in the restricted process
environment; all five browser tests and the final full suite passed when run with
the required local process access. The first image matcher also admitted
many-to-one degenerate transforms; reciprocal matching, transform checks and a
regression fixture fixed that defect before the accepted audit or model run.

## Remaining scientific limits

The source frames are gap-filled; nominal dates do not guarantee fresh
observations at every pixel. JPEG compression and missing original quality
metadata constrain physical interpretation. Image matching cannot prove
geographic independence or establish reference-label accuracy. Water-area labels
do not measure water volume, and vegetation-cover labels do not establish biomass
or the cause of a change. Independent Delta reference annotation and actual
consumer integration remain separate work.

Observed review examples include changing snow coverage, crop appearance and
water edges. Even matching calendar months do not establish a permanent
land-use change. In the source labels, snow/ice occurs in training but not
validation/test, so the latter cannot establish snow/ice recall. No all-zero
four-band pixels were found in the prepared monthly images; the padding rule
therefore excluded zero pixels. That does not establish that the images are
free of clouds, shadows or gap-filling artifacts.

See the [selected reference overlays](results/dynamic-earthnet-reference-examples.png)
for four training examples. These are class-transition illustrations, not model
predictions or a randomly selected accuracy sample. The local gallery includes
eight examples. Vegetation combines agriculture and forest/other vegetation;
wetlands and within-vegetation transitions retain their distinct semantic codes.

SECOND and the full TERRA-CD collection are not included in this increment.
The previously inspected three TERRA-CD pairs remain exploratory samples, with
their original suitability limitations recorded in the
[shortlist](imagery-dataset-shortlist-2026-11-19.md).
