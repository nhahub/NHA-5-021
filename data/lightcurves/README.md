# Kepler and TESS light-curve classification data

## Current Bronze and Silver work (27 November 2026)

- `bronze/targets.parquet` contains 17,594 catalog signals.
- `bronze/download_plan.parquet` contains 1,000 planned stars. The manifest
  records 1,231 unique stars, including 940 successful planned downloads and
  291 additional stars. See `bronze/download_notes.txt`.
- `silver/silver_signals.parquet` contains 1,437 unique processed signal metadata
  records, including 653 planet, 485 not_planet and 299 to_score.

The latest per-star files under `bronze/kepler/`, `bronze/tess/` and per-signal
files under `silver/signals/` are local outputs excluded from Git. Obtain those
files from Zeina for complete reproduction. The metadata alone cannot be used
as the full classification time-series input. The team can run
the [Bronze notebook](../../notebooks/lightcurves/lightcurvers_bronze.ipynb)
and [Silver notebook](../../notebooks/lightcurves/lightcurves_silver.ipynb).
The Bronze notebook retains its processing cells. Generated inline plots were
removed from the current file to reduce checkout size and can be regenerated
when the light curves are available.

## Shared historical sample

Delivered by Zeina's branch: 200 Kepler Parquet files, 255,210,821 bytes, plus
three catalog tables and three metadata/label tables. The 20 November integration
also includes six TESS Parquet files: 983,509 rows and 16,450,790 bytes.

- `legacy_sample/kepler/Kepler_<KIC>.parquet`: extracted time, flux, flux error, quality and quarter.
- `legacy_sample/tess/TESS_<TIC>.parquet`: extracted time, flux, flux error, quality and sector.
- `catalogs/{koi,tce,toi}.parquet`: retrieved source catalog representations.
- `metadata/koi_signals.parquet`: signal-level labels, keyed by KOI and KIC.
- `metadata/labels.parquet`: mission/catalog label rows; star IDs can repeat.
- `metadata/lightcurves_raw_manifest.parquet`: 200-star coverage and ambiguity flags.

The [source investigation](../../docs/research/zeina-emad/kepler-tess-lightcurves.md)
documents BKJD/TDB, PDCSAP electrons/second and Lightkurve's default quality mask.
These are extracted representations, with some flagged cadences already removed;
original MAST FITS headers/checksums are not supplied. All six TESS files decoded
and matched mission-specific IDs in the label table; no duplicate sector/time
rows were found. Their 103,538 missing flux/error rows are preserved, not imputed.
TESS units, original headers and source lineage still need acceptance.
See the [integration review](../../docs/research/team-integration-2026-11-20.md)
and its asset checksums. The existing 200-star coverage manifest covers Kepler only.

The former extraction notebook remains available in Git history. The current
Bronze notebook collects data from MAST when the download cells are run.
Repository verification operates offline.

KIC 3832474, 5897826 and 10662202 have mixed signal labels. Do not train against a
single star-level label for them. Kepler candidates counted as positives differ
from the TESS PC exclusion convention; resolve that policy before modelling.
Join-key review, source acknowledgements, TESS metadata and leakage-safe evaluation
remain pending. There is no trained candidate-confidence model in this dataset.
