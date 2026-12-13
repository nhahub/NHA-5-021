# Restored light curves

The December production-readiness build verified **2,182 signals from 1,995 stars**. It includes the training-only TESS supplement, physical-star quarantine, array checksums and training-fitted scalers. [Rebuild and per-mission evidence](../../AI/evaluations/2026-12-07/lightcurves.md)

The 7 December rebuild contains 2,088 signals with verified array checksums. Cross-mission identity checks quarantined six signals. The [current data and classifier report](../../AI/evaluations/2026-12-07/lightcurves.md) includes the full Bronze reconciliation, per-mission class counts, FITS units and cadence, and a separate TESS training acquisition queue.

The archive inventory covers 15,945 mission-specific stars. The standard long-cadence Kepler and two-minute SPOC TESS collections contain 127,902 quarter products and 40,620 sector products respectively. No standard two-minute product matched 1,096 TESS stars in the 110 indexed sectors. A second MAST query found 1,440 full-frame SPOC products for 377 of these stars. QLP supplies 4,559 products for the final 719. All 15,945 Bronze mission-stars have at least one listed light curve across the three TESS sources and Kepler. This is product availability. Verified and accepted counts come from the manifest and Gold builds respectively. The Kepler inventory reports 55.29 GB before local compression. TESS products vary by sector and cadence count. At 2 MB per file its contribution would be about 81 GB, an estimate.

Run from the repository root. Choose private local paths outside the checkout for CACHE and GOLD. The archive uses MAST's public mission indexes and public cloud mirror; an astroquery download is used to verify ambiguous files. Install numpy, pandas, scipy, scikit-learn, pyarrow, requests, astroquery and astropy. The sample route needs no archive account.

    python scripts/restore_lightcurve_archive.py CACHE
    python scripts/snapshot_lightcurve_archive.py CACHE LOCAL_MANIFEST
    python scripts/build_restored_lightcurves.py GOLD --cache CACHE
    python scripts/build_restored_lightcurves.py SAMPLE_GOLD --legacy

Full-frame recovery looks up a TIC only when the higher-priority family lacks any products for that star. The search order is two-minute SPOC, then SPOC full-frame, then MIT Quick-Look Pipeline full-frame. QLP uses unflattened SAP_FLUX so the same masked detrending can be applied. All SPOC and Kepler inputs use PDCSAP_FLUX. Cadence and correction can therefore differ between stars. Gold identifies product_family and array_sha256 for each signal. Different TESS families are never stitched together for one star. The first inventory snapshot predates the supplementary queries. [TESS-SPOC](https://archive.stsci.edu/hlsp/tess-spoc) · [QLP](https://archive.stsci.edu/hlsp/qlp)

An existing complete standard inventory can be extended incrementally. Run these commands once per family in order. The default mode also does both queries.

    python scripts/restore_lightcurve_archive.py CACHE --mode ffi --rate 1
    python scripts/restore_lightcurve_archive.py CACHE --mode qlp --rate 1

Each completed product has a SHA-256 of the original FITS bytes. The compressed local copies can be regenerated. A sector or quarter, mission, stellar identifier, product URL, verification status and error are recorded per product. Single-part object ETags are compared against the retrieved bytes. When an internal FITS checksum fails, an archive-matching object digest or byte-identical independent MAST copy is required. The manifest preserves the internal warning. An interrupted download resumes from SQLite. Rerun fetch to retry failures. An absent product after a complete inventory is recorded separately from a failed transfer.

## Signal representation

Pipeline lc-2026-12-06.1 accepts only complete stars from the archive inventory at build time. Historical sample runs use hashes of extracted Parquet files as provenance. Keep these two outputs in separate local directories. The builder verifies the hashes and mission-specific time origins of raw FITS before reading the selected flux column. It discards flagged or nonfinite cadences, sorts and deduplicates timestamps and normalizes each quarter or sector by its own median. A robust biweight baseline in 0.75-day windows is joined with a shape-preserving spline, independently across long gaps. All catalog transits for a star are masked out to 0.75 durations either side of midtransit during fitting. Positive outliers above seven robust standard deviations are clipped. Negative deviations are retained.

Each signal has five median-binned views over orbital phase. Global covers one full cycle in 2,001 bins. Local, odd, even and phase-0.5 secondary views each span up to three transit durations on either side in 201 bins. The secondary view probes phase 0.5; eccentric secondaries can occur elsewhere. The per-view median and MAD scale are measured on observed bins. Interior gaps are linearly interpolated, endpoints use the nearest measured bin, and an observed mask distinguishes every filled value. An entirely missing optional view has zeros and an all-false mask. Acceptance requires 100 usable cadences, 20% occupancy in both global and local views, and five measured in-transit cadences. Per-signal coverage, drop reasons and source files are recorded.

Catalog period, depth, duration, model SNR where supplied, stellar temperature, radius, gravity and mission-specific magnitude remain separate. Unknown values have explicit masks. The median and interquartile range for each scalar are estimated only on resolved training signals and persisted in scalers.json. Evaluation uses the shipped modelâ€™s fixed mission/star grouping before applying cuts. Kepler CONFIRMED and TESS CP/KP are positive; Kepler FALSE POSITIVE and TESS FP/FA are negative. Other dispositions are withheld from fitting and scoring. A false-positive disposition does not by itself identify the type of astrophysical source.

Products and generated arrays stay local. The reproducible inventory under restoration-manifest is a dated snapshot. A validation.json inside each build reports counts, coverage, versions and leakage checks. A partial archive build represents complete stars available at build time and may be strongly selection-biased.
