# Imagery datasets

**Physical layers — 20 November 2026:** originals are in `bronze/raw/`,
derived data in `silver/processed/`, and curated indexes/reports in `gold/catalogs/`.
The [layout and input contract](../../docs/adr/002-imagery-medallion-layout.md)
describes normalization, quality masks, historical-path compatibility and checks.
These are experimental Gold products; no model is accepted for the website.

The image workflow compares the same area across time and describes the direction
of land-cover changes. The original three GIBS images below are a viewer sample.
The [19 November training collection](../../docs/research/hassan-gebril/imagery-training-data-2026-11-19.md)
adds the full Landsat-SCD benchmark and a separate calibrated Nile Delta review
collection. Use its verification outputs to establish what has completed locally.

| Collection | Purpose | Local location |
|---|---|---|
| Landsat-SCD version 1 | Supervised farmland/water/building/desert change experiments | `bronze/raw/landsat-scd/` |
| Nile Delta Landsat 8, 2018/2026 | Unlabelled application-domain review with infrared and quality bands | `bronze/raw/landsat-c2-delta/` |
| GIBS Terra/MODIS, 2024 | Original viewer, comparison and annotation sample | `bronze/raw/hg-01/` |
| DynamicEarthNet compressed release, 2018/2019 | 1,800 monthly observations; 900 annual RGB/infrared land-cover comparisons | `bronze/raw/dynamic-earthnet/` |
| TERRA-CD exploratory sample | Three training pairs with supplied labels for format/suitability inspection only | `bronze/raw/terra-cd-sample/` |

Bulk archives, source windows, derived masks, galleries and model weights stay
local and ignored by Git. Catalogues and retrieval code make the collection
reproducible. These additions are not part of the historical 25 October
`data/registry.json` snapshot.

The [additional dataset review](../../docs/research/hassan-gebril/imagery-dataset-shortlist-2026-11-19.md)
recommends DynamicEarthNet and considers SECOND, TERRA-CD and Sen1Floods11.
Their source and access checks are in `gold/catalogs/imagery-candidates-2026-11-19.json`.
Only the small TERRA-CD sample was collected during that initial review.
The subsequent [DynamicEarthNet collection](../../docs/research/hassan-gebril/dynamic-earthnet-preparation-2026-11-19.md)
is now downloaded and prepared; SECOND and the full TERRA-CD release remain
uncollected. The TERRA-CD sample has not been approved for training.

## DynamicEarthNet

The full compressed archive is local, with CRC verification of 109,576 files.
Preparation extracts 24 labelled monthly dates per location and retains the
unlabelled daily imagery in the source ZIP. The 900 annual pairs use 55 training,
10 validation and 10 test locations (660/120/120 pairs). Image-only overlap and
sampled registration findings are recorded separately from data integrity.

```text
python scripts/download_dynamic_earthnet.py
python scripts/prepare_dynamic_earthnet.py
python scripts/audit_dynamic_earthnet.py
python scripts/validate_dynamic_earthnet.py
python scripts/review_dynamic_earthnet.py
python scripts/train_dynamic_earthnet_baseline.py
```

Use the spatial requirements for OpenCV/PyTorch, or the base imagery requirements
for collection/preparation only. `gold/catalogs/dynamic-earthnet-*.json*` link source
hashes, monthly observations, annual pairs, class definitions and audits.
Derived masks live in `silver/processed/dynamic-earthnet-v1/`. The local gallery is
`output/dynamic-earthnet-review/index.html` at repository root.

JPEG RGB/infrared values are compressed features, not calibrated reflectance.
Exact acquisition times, geographic transforms and original quality masks are
unavailable in this distribution. Source data and derived reference previews
retain CC BY-SA 4.0 attribution; code licensing does not replace data terms.

## Training and review

The [spatial follow-up](../../docs/research/hassan-gebril/imagery-spatial-experiment-2026-11-19.md)
found overlapping strips in the original training/test split. Use the **v2**
catalogue for new experiments: 606 train, 567 validation, 606 reserved test and
606 excluded pairs. The original catalogue is historical and must not be reused
as an independent train/test split. Install `requirements/requirements-imagery-spatial.txt`
and the documented GPU build in an isolated environment for neural training.

```text
python scripts/download_landsat_scd.py
python scripts/prepare_landsat_scd.py
python scripts/audit_landsat_spatial_split.py
python scripts/prepare_landsat_spatial_split.py
python scripts/train_landsat_context_control.py
python scripts/train_landsat_spatial.py
python scripts/download_delta_landsat.py
python scripts/prepare_delta_reference.py
python scripts/validate_delta_reference.py
python scripts/review_landsat_dataset.py
```

Read `gold/catalogs/landsat-scd-quality-v2.json` and `gold/catalogs/landsat-scd-pairs-v2.jsonl`
after preparation. Each pair links earlier/later images, supplied transition
labels, a derived padding-exclusion mask, original hashes and a provisional split.
The gallery is `output/landsat-dataset-review/index.html` at the repository root.

Landsat-SCD's farmland class does not cover all vegetation. Its unchanged class
does not identify underlying land cover. Water-area change is not water volume.
The original benchmark is one region in China, so a result on it does not establish
accuracy in Egypt. The separate Delta pairs have no reference change labels.
`silver/processed/delta-reference-v1/` holds 64 paired review tasks with blank label
templates; preparing these files does not count as collecting ground truth.

## Original browse sample

`bronze/raw/hg-01/` contains the original three 1200 × 900 NASA GIBS Terra/MODIS browse
images for the Nile Delta, dated 1 June, 15 June and 1 July 2024, plus original
service responses, source manifest, safe response headers and retrieval ledger.
The copied image bytes were verified against the manifest before inclusion.

These are rendered browse images. Exact acquisition times and calibrated physical
reflectance are unavailable. July contains cloud/black-edge artifacts; differences
are exploratory and do not demonstrate physical change.

```text
python scripts/download_hassan_imagery.py
python scripts/validate_hassan_pairs.py
python scripts/serve_hassan_imagery.py --port 8000
```

The downloader verifies its existing cache. The validator generates review pages
and exploratory maps in ignored `output/hassan-imagery/review/`. The local annotation
database is in ignored `data/Imagery_Data/local/`. No personal annotation database
is published. See [source notes](../../docs/research/hassan-gebril/imagery-source.md)
and [remaining scientific work](../../docs/research/hassan-gebril/progress-2026-10-23.md).
