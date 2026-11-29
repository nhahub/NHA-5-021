# HG-01 — Nile Delta imagery source investigation

**Status: UNDER REVIEW — three real images and initial pair diagnostics; H1 acceptance pending**

**Owner / branch:** Hassan Gebril / `hassan-gebril`; F3, F4, F5.

**Retrieved and inspected:** 21 October 2026. Code/evidence publication authorized on 23 October; original images remain local.

## Source and scope

NASA Global Imagery Browse Services (GIBS), layer
`MODIS_Terra_CorrectedReflectance_TrueColor`, Terra/MODIS daily true-colour
visualizations. This sample covers Egypt's Nile Delta, Cairo and adjacent coast.
It supports an initial F3 comparison and F5 annotation prototype. It is not a
calibrated reflectance dataset or evidence of physical change for F4.

References checked: [service and date parameters](https://nasa-gibs.github.io/gibs-api-docs/access-basics/),
[visualization products](https://nasa-gibs.github.io/gibs-api-docs/available-visualizations/),
[best-available selection and resampling](https://nasa-gibs.github.io/gibs-api-docs/access-advanced-topics/),
and [data-use guidance](https://nasa-gibs.github.io/gibs-api-docs/).
The public endpoints used required no credentials. Attribute the imagery to
NASA GIBS / ESDIS, with the Terra/MODIS layer, requested date and source link.
The service promotes open sharing; a product-specific license identifier was
not returned by the downloaded metadata and remains unknown.

## Actual retrieval evidence

All requests used WMS **1.1.1**, `EPSG:4326`, bounds **29°E, 29°N, 33°E, 32°N**
(west, south, east, north), and **1200 × 900** PNG pixels. Explicit date
parameters were checked against the downloaded layer's declared daily intervals.
The grid step is 1/300 degree on both axes; this is the requested output grid,
not a measured native sensor resolution.

| Visualization date | Bytes | Visual inspection |
|---|---:|---|
| 2024-06-01 | 1,579,639 | Delta/coast visible; strong brightness/glint differences over water |
| 2024-06-15 | 1,416,710 | Clearer land detail; some cloud offshore in the northeast |
| 2024-07-01 | 1,723,640 | Cloud across northern areas, softer detail/striping, black southeast edge |

Each file passed PNG verification, full decoding, dimensions and nonblank checks.
All have RGBA pixels with no fully transparent pixels. The July black edge is
opaque: transparency is not a reliable missing-data mask for this sample.
Cloud fractions and the physical cause of the black edge have not been measured.

Image bytes total **4,719,989 (4.50 MiB)**. Including capabilities, product-metadata
response, invalid-layer response and alternate WMTS capabilities:
**7 HTTP requests, 12,331,593 bytes (11.76 MiB)**, about **19.56 seconds** of measured
request time. No retries were needed. The WMTS response added 5,322,808 bytes.
Limits: 20 requests, 50 MiB total, 10 MiB per response, 30-second network timeout,
one request at a time. Reruns verified cached hashes and made no new requests.

The [manifest](imagery-manifest.json) contains full URLs, original HTTP metadata,
SHA-256 checksums, UTC retrieval times and source-field mappings. Raw originals,
capabilities, extracted layer XML and response sidecars are stored locally under
`data/Imagery_Data/bronze/raw/hg-01/`, which Git ignores. Source files are never overwritten
by the downloader; a changed cached checksum causes a stop.

## Reproduction

From the owner checkout, with Python 3.12:

```text
python -m venv .venv
# Activate .venv for your shell, then:
python -m pip install -r requirements/requirements-imagery.txt
python scripts/download_hassan_imagery.py --negative-check --wmts-metadata
python scripts/validate_hassan_pairs.py
python -m unittest discover -s tests -v
python scripts/validate_docs.py
```

The tested environment was Python 3.12.14 / Pillow 12.3.0 / NumPy 2.3.5. The download
step needs Pillow; offline pair diagnostics also use NumPy. The downloader supports
`--metadata-only`, `--wmts-metadata` and `--output PATH`. Use a new output folder only for a deliberate
new snapshot; the persistent request ledger enforces each snapshot's budget.
The `best` endpoint can change its underlying version over time, so a future
fresh download is not guaranteed to have the same bytes. Retain this snapshot.

## Dictionary and unresolved metadata

| Manifest field | Meaning and limits |
|---|---|
| `asset_id` / `source_record_id` | Client-composed request identity; not a NASA science-granule ID |
| `visualization_date` | Requested daily visualization label, checked against supported intervals |
| `observation_time_utc` | Null: exact acquisition timestamp not provided; do not invent midnight |
| `spatial_footprint` | Requested bounding box, CRS and explicit longitude/latitude order |
| `pixel_grid_degrees` | Requested output spacing in degrees, not native sensor metres |
| `mission` / `instrument` | Terra / MODIS, identified by the selected NASA layer |
| `content_format`, `byte_size`, `raw_sha256` | Observed output format, received bytes and original-byte checksum |
| `retrieved_at_utc` | Local retrieval time, distinct from observation date |
| `source_metadata_json` | Original layer identifier/time extent, capabilities hash and HTTP evidence |
| `processing_level` | Null: no verified level from the source response |
| `dataset_version` | Captured GIBS best-available visualization; underlying product version unresolved |
| `inspection` | Decoding, dimensions, opacity/black-pixel diagnostics; no scientific cloud mask |

The capabilities document advertised a product `GetMetadata` URL. Its actual
response was **HTTP 200 with a 951-byte HTML directory listing**, not the promised
XML metadata. It was preserved and rejected as product metadata. The helper
does not fill missing acquisition times, quality flags or processing levels
from guesses. No cloud-quality mask or underlying granule metadata was retrieved.

An additional [WMTS capabilities request](https://gibs.earthdata.nasa.gov/wmts/epsg4326/best/1.0.0/WMTSCapabilities.xml)
returned usable **service** metadata. Its exact matching layer declares a `250m`
tile matrix set, JPEG tiles and daily date intervals. This does not establish
250-metre spacing for our requested WMS PNGs. Those remain 1/300 degree per pixel.
The matching layer supplies no granule IDs, acquisition times, science processing
level or product-version field. Its original response and extracted layer are
preserved as `wmts-capabilities.xml` and `wmts-layer.json`. Missing science fields
remain null/unresolved. NASA's [service documentation](https://nasa-gibs.github.io/gibs-api-docs/access-advanced-topics/)
explains that WMS output is assembled from tiles and that best-available layers
abstract underlying versions and latencies.

## Pair suitability and limitations

Proposed first visual pair: **1 June and 15 June 2024**. Both use the same layer,
CRS, extent and pixel grid, giving **100% overlap of the requested rectangles**.
Visual inspection shows common coastline, delta and lake landmarks. This makes
them useful for testing synchronized browsing and image-coordinate annotations.

The [initial registration diagnostic](pair-validation.md) now measures the June
pair's integer translation: [0, 0] output pixels, with four of six sampled patches
meeting explicitly provisional edge-matching thresholds. The two eastern patches
remain weak. This is not subpixel or geolocation accuracy, nor proof of physical
change. The dates show different illumination/glint and atmospheric appearance.
July is retained as a poorer-quality example for warnings/rejection tests. No
change mask, scientific accuracy score or model has been produced. Reference
change labels are absent.

Before full H1/H2 acceptance: resolve product version and time semantics, identify
underlying granules/quality information where needed, review registration limits, and
obtain review of the proposed shared metadata mapping. If GIBS cannot support
the scientific requirement, use its imagery for browsing and assess a separate
calibrated science source for F4.

## Tests and decision

- Live invalid-layer request: HTTP 200 with OGC XML error; rejected as an image.
- Advertised metadata endpoint: HTTP 200 HTML; rejected as ISO product metadata.
- Cached rerun: all original hashes verified; no duplicate downloads.
- Synthetic tests cover corrupt images, wrong MIME type/dimensions, blank images,
  unsupported dates, missing fields, tampered originals and request/byte limits.
- Decoder tests require `requirements/requirements-imagery.txt`; they explicitly skip if Pillow
  is absent. All decoder tests were run locally for this sample.
- Full local unit suite: **57 tests passed**, including known-shift and pair
  rejection fixtures. Documentation links/structure passed.
- Live rate-limit and timeout errors were not provoked. Cloud masks and scientific
  performance were not tested. Integer registration diagnostics are described in
  the [pair report](pair-validation.md).

**Decision:** retain all three original images for local prototype development.
H1 remains under review; no source acceptance or external reviewer approval is
claimed. Next work: review the proposed pair metadata contract and implement
visual comparison within the agreed application stack; select a calibrated
science source with quality information before interpreting F4 change results.
Publication is deferred until the user says the task is finished.
