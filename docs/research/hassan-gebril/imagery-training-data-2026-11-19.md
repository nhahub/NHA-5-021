# Imagery training collection — 19 November 2026

**Follow-up correction:** the [spatial audit and experiment](imagery-spatial-experiment-2026-11-19.md)
found translated overlap between the original training and test tile groups.
The v1 split and first-model scores below are historical. New experiments use
the v2 index with overlapping training groups excluded; the first model must not
be evaluated on the reserved test group as unseen data.

## Authorized task and intended behavior

The owner clarified F3/F4/F5: compare the same area across years, identify the
direction and location of water/vegetation changes, and describe those changes
for a researcher. The original three GIBS images are a viewer sample, not a
training dataset. This task collects training data and begins a measured baseline.
Work remains local on `hassan-gebril`; no bulk imagery or assistant handoffs are
uploaded to GitHub.

The user identified NASA's **A World Away: Hunting for Exoplanets with AI** and
Resonant Exoplanets as project inspiration. NASA's
[winner announcement](https://www.nasa.gov/learning-resources/stem-engagement-at-nasa/nasa-announces-2025-international-space-apps-challenge-global-winners/)
concerns telescope/satellite observations for exoplanets and spectra. It does not
provide a labelled Earth vegetation/water change corpus. The project's
[pipeline](../../pipeline.md) also cites Embiggen Your Eyes as imagery inspiration.
The Earth-observation data selected below support the owner's explicit use case.

## Training source: Landsat-SCD

- Publisher: Yuan Panli, original Figshare release, version 1.
- Dataset DOI: [10.6084/m9.figshare.19946135.v1](https://doi.org/10.6084/m9.figshare.19946135.v1).
- Cite: Panli Yuan, Qingzhan Zhao, Xingbiao Zhao, Xuewen Wang, Xuefeng Long and
  Yuchen Zheng (2022), *A transformer-based Siamese network and an open optical
  dataset for semantic change detection of remote sensing images*, International
  Journal of Digital Earth 15:1, 1506–1525,
  [10.1080/17538947.2022.2111470](https://doi.org/10.1080/17538947.2022.2111470).
- Publisher-declared licence: CC BY 4.0. Preserve attribution and cite the paper.
- Archive: `Landsat-SCD_dataset.zip`, 4,400,617,661 bytes.
- Publisher MD5: `c66a53c2c0ef12c8d232418200e4952a`.
- Source is a research benchmark derived from Landsat-like imagery of Tumushuke,
  Xinjiang, China. It is not a NASA-authored annotation dataset or an Egypt dataset.
- Archive index contains 8,468 matched A/B/label triples. It includes 2,385
  original-named pairs and 6,083 augmented copies (rotation, crop/resize and masking).
- Each source PNG is 416 × 416. A and B are rendered RGB uint8; labels are uint8
  class IDs. Filenames supply years between 1990 and 2020. Exact capture days,
  source granule IDs, original calibrated bands, quality rasters and georeferencing
  are unavailable in this archive. Do not manufacture them.

The full archive is retained in `data/Imagery_Data/bronze/raw/landsat-scd/`, ignored by
Git. Only original-named pairs are extracted for the experiment; their exact
source bytes and hashes are preserved. The preparation reports any further exact
duplicates, missing pairs, invalid dimensions and unexpected label values.

## Labels and descriptions

The class mapping agrees with the published
[SCanNet Landsat-SCD conversion](https://github.com/DingLei14/SCanNet/blob/5de0d5793dcbad767bbd31a9f956a1592a987d24/datasets/LandsatSCD/MCDlabel_to_SCDlabel.py).
This source is used as format evidence, not executed as project code.

| ID | Meaning | Application interpretation |
|---|---|---|
| 0 | Unchanged | Its land-cover class is unknown |
| 1 | Farmland → desert | Farmland loss |
| 2 | Farmland → building | Farmland loss |
| 3 | Desert → farmland | Farmland gain |
| 4 | Desert → building | Building gain |
| 5 | Desert → water | Water-area gain |
| 6 | Building → farmland | Farmland gain |
| 7 | Building → desert | Building loss |
| 8 | Water → farmland | Water-area loss and farmland gain |
| 9 | Water → desert | Water-area loss |

Farmland is not all vegetation. This dataset cannot train forest/grass changes
that it does not label. Water means surface extent, not volume or water quality.
The absent transition classes must not be silently invented. Class zero prevents
computing total water/farmland cover at either date from these labels alone.
Descriptions count gains and losses, then net change as percentage points of the
joint valid image area. They never report a percentage relative to an unknown
initial water/vegetation area. Ground-truth descriptions and predicted descriptions
are kept separate.

## Preparation and split limitations

Exact all-white or all-black pixels in either date are excluded by a documented
padding heuristic. This is not a provider cloud mask. Genuine white/black pixels
could also be excluded, so the report counts affected reference-change pixels.
Raw labels remain unchanged.

Original tile IDs stay together across all years. Provisional groups are 10–12
and 20–22 for training, 00–02 for validation, and 30–32 for testing. Exact decoded
observation hashes are checked across splits. These names do not prove geographic
separation: original coordinates/overlap are unknown and all samples come from
one study region. Results cannot establish generalization to Egypt. The initial
experiment uses validation only; the test split remains unevaluated.

## Separate Nile Delta source windows

The collector targets four areas (farmland, Lake Burullus, desert edge, Cairo edge)
on 23 July 2018 and 29 July 2026, using Landsat 8 Collection 2 Level 2 scenes
177/038 and 177/039 through Microsoft's public Planetary Computer mirror.
Each area/date preserves a native-grid 512 × 512 GeoTIFF window with blue, green,
red, NIR, SWIR1, SWIR2, QA_PIXEL, QA_RADSAT and aerosol quality bands.
This is 8 observations forming 4 pairs, distinct from the benchmark.

The collector requires identical 30 m EPSG:32636 grids and retains STAC records,
acquisition timestamps, unsigned source URLs, extraction windows and local hashes.
Native uint16 DN values remain unaltered. Display previews use a fixed stretch.
Surface reflectance uses DN × 0.0000275 − 0.2 per
[USGS guidance](https://www.usgs.gov/faqs/how-do-i-use-a-scale-factor-landsat-level-2-science-products).
QA filtering follows the
[USGS band definitions](https://www.usgs.gov/landsat-missions/landsat-collection-2-quality-assessment-bands).
Grid equality is not measured subpixel registration accuracy. Same-season images
can differ in crop stage and hydrology. These windows have no independently
annotated change labels and are not training ground truth.

## Reproduce locally

Install `requirements/requirements-imagery-training.txt` in an isolated Python environment.
The dataset requires roughly 4.4 GB for the archive plus extracted originals and
derived files. The downloader checks free space and resumes verified-size chunks.

```text
python scripts/download_landsat_scd.py
python scripts/prepare_landsat_scd.py
python scripts/train_landsat_baseline.py
python scripts/download_delta_landsat.py
python scripts/review_landsat_dataset.py
```

Generated catalogues are `data/Imagery_Data/gold/catalogs/landsat-scd-pairs.jsonl`,
`landsat-scd-quality.json`, `landsat-scd-labels.json` and
`nile-delta-landsat-pairs.json`. Their presence and contents establish actual
completion; this document's source selection alone does not.
The local review page is `output/landsat-dataset-review/index.html`.
Model weights, metrics and examples are in `output/landsat-scd-baseline/`.
The [initial numerical metrics](results/landsat-pixel-forest-v1.json) are retained
as historical evidence; the spatial follow-up's corrected split supersedes this
run for new experiments.

The first model is a Random Forest over the two dates' rendered colors, differences
and visible excess-green features. It gives a measurable starting point; it is
not a spatial neural network. It uses a fixed configuration, balanced sampled
training pixels and uniformly sampled/area-weighted validation pixels. Model,
dataset and code hashes and actual library versions are retained with metrics.
Next work is a spatial CV model, broader vegetation labels, verified spatial
splits and independent Nile Delta annotations before researcher-facing claims.

## Verified local result — 19 November 2026

The original 4,400,617,661-byte archive passed its publisher MD5 check. Its SHA-256
is `4ebbcc5c7bd385db695e0a0d368f8282e8520ffddad21eac0fe9c7daf5f19cfa`.
All 7,155 original image/label PNGs decoded successfully: 2,385 pairs, with
1,212 assigned to training, 567 to validation and 606 to the held-out test group.
There are 333 distinct decoded observation images, reused across date pairs,
not 2,385 independent locations. The 6,083 pre-augmented copies remain in the
archive but are excluded from the experiment. No exact original-pair duplicates
or exact observation-image collisions across splits were found.

The padding heuristic excluded 126,598,567 pixels, including 200,985 pixels with
nonzero reference labels. This is a material limitation of the filtering choice;
raw images and labels were preserved for a future sensitivity comparison.

All eight Delta GeoTIFF windows were downloaded and read back successfully, with
nine uint16 bands and matching grids within each date pair. Their quality filters
retain 93.27%–99.98% of pixels per observation. Passing this filter is not proof
that every remaining pixel is cloud-free. None of these four pairs has independent
reference change labels yet.

The first fitted model used 618,934 sampled training pixels. Validation used
290,304 sampled pixels from all 567 validation pairs, weighted by each pair's
valid area. This is an exploratory estimate, not a full-resolution benchmark or
an independent geographic test. The 606 test pairs were not evaluated.

| Validation measure | Result |
|---|---:|
| Mean intersection-over-union across ten classes | 11.71% |
| Changed-area intersection-over-union | 38.49% |
| Precision for detecting any change | 40.33% |
| Recall for detecting any change | 89.39% |
| Desert → water IoU | 0.20% |
| Water → farmland IoU | 0.19% |
| Water → desert IoU | 1.75% |

The model over-predicts changes and performs poorly on water transitions.
Approximately 60% of its flagged-change pixels are false positives in this
validation sample. It is not ready to generate researcher-facing conclusions.
The results do not by themselves diagnose underfitting: spatial context, label
imbalance, sampling and transfer between regions all require investigation.

The saved experiment actually ran with Python 3.14.6, NumPy 2.5.4 and
scikit-learn 1.9.1 from the existing local environment. The dependency file's
scikit-learn 1.7.2 environment has not been used to reproduce these exact scores.
Delta extraction used Python 3.12, NumPy 2.3.5 and rasterio 1.4.3. Exact model,
index and source-code hashes are saved in `output/landsat-scd-baseline/metrics.json`.

The local review page displays selected validation pairs, reference change masks,
four initial model examples and all four unlabelled Delta comparisons. Examples
are selected to expose transition classes; they are not a random quality estimate.
