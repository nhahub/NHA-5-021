# ADR 002: physical imagery layers and input contracts

Accepted 20 November 2026 at Hassan's request. This supersedes ADR 001's imagery
folder names; the other domains retain their existing organization.

- `data/Imagery_Data/bronze/raw/`: original downloaded archives, extracted original
  images, native-value source windows and provenance. No normalization in place.
- `data/Imagery_Data/silver/processed/`: derived masks, review tasks and versioned
  prepared tensors. Bulk artifacts remain local and ignored by Git.
- `data/Imagery_Data/gold/catalogs/`: source/pair indexes, quality and readiness
  reports. Gold denotes a curated data product, not an accepted scientific model.

The migration preserves all 15 existing catalogue files byte-for-byte, including
their embedded historical paths. This preserves the hashes pinned in audits,
reference tasks and previous model results. The `resolve_data_path` function in
`src/nvip_imagery/data_paths.py` maps those three historical prefixes to current
physical locations. All current readers use this resolver; new producers write
the new locations. `layout-migration-v1.json` records the aliases and old hashes.
Do not manually replace paths inside signed historical catalogues or snapshots.
The data registry records relocated paths without changing source checksums.

## Numeric and quality contract

| Profile | Stored input | Loader output | Quality limits |
|---|---|---|---|
| Landsat-SCD | HWC uint8 RGB, 416 x 416 | float32 /255; paired model uses A, B, B-A | Padding masks only; missing cloud QA and geographic metadata |
| DynamicEarthNet compressed | HWC uint8 R,G,B,NIR, 1024 x 1024 | float32 /255 | Encoded JPEG values, not calibrated reflectance; cloud QA missing |
| Delta Landsat 8 C2 L2 | CHW uint16, 512 x 512, blue/green/red/NIR/SWIR1/SWIR2 + QA_PIXEL/QA_RADSAT/SR_QA_AEROSOL | Six float32 reflectance bands; invalid pixels NaN and separate bool validity | Conservative QA screening; reference labels and model transfer unaccepted |

Loaders reject incompatible datatypes, missing/extra bands, mismatched grids and
malformed labels/masks. They do not infer physical band identity from arbitrary
uploaded pixels. Website uploads still require trusted band metadata and a
compatible evaluated model. Never feed a six-band physical tensor to a three- or
four-band benchmark model, or turn unreviewed label value 255 into background.

Delta scaling is DN x 0.0000275 - 0.2, with product values 1–65455, following
[USGS Level-2 specifications](https://www.usgs.gov/landsat-missions/landsat-collection-2-level-2-science-products).
Retained physical outliers are counted, not clipped. The strict policy excludes
fill, cloud/cirrus/shadow/snow, confidence
codes >=2, saturation/occlusion, invalid/interpolated/high aerosol and DN fill or
out-of-product range. These are conservative project choices based on
[USGS QA bit definitions](https://www.usgs.gov/landsat-missions/landsat-collection-2-quality-assessment-bands).
They do not prove cloud-free imagery. Aerosol filtering can disproportionately
exclude water; report joint valid coverage with any comparison. Matching raster
grids do not prove subpixel registration.

## Reproduce and interpret

Install `requirements/requirements-imagery-training.txt`, then run:

```text
python scripts/prepare_imagery_inputs.py
python scripts/validate_dynamic_earthnet.py
python scripts/validate_delta_reference.py
```

The first command checks every prepared benchmark input and writes versioned
Delta tensors/joint masks under Silver plus `imagery-input-readiness-v1.json`
under Gold. The second checks all DynamicEarthNet source hashes and recomputes
all derived reference masks. The third reports reference-review completion;
unreviewed tasks are not converted into training labels. Bulk downloads are
required locally; CI tests synthetic contract fixtures and tracked integrity.

Training entry points require `--allow-unverified-quality` before exploratory
benchmark work. This records an explicit limitation, not permission to publish
scientific predictions. Existing weights and metrics remain historical evidence.
No model is trained by the preparation or migration commands.
