# NVIP Light Curve Lab

The workspace uses the existing preview and access guard. Open Sign in on the Vite development server, choose Explorer or Researcher, and visit Exoplanet Explorer → Light Curve Lab. Open an Observatory profile and follow its lab link to exercise mission and identifier context. The lab validates link syntax and keeps that context separate from the chart source.

## Available project data

The lab makes no scientific retrieval or classification requests. The existing health and catalog endpoints serve release information and candidate records. The service exposes no observation listing or photometry retrieval endpoint.

- The historical Kepler host-keyed Parquet extracts contain time, flux, flux error, quality and quarter. The documented extraction uses BKJD, which is BJD in TDB minus 2454833 days, and PDCSAP flux in electrons per second. Lightkurve applied its default quality mask. The retained quality values belong to surviving cadences.
- The TESS host-keyed Parquet extracts supply time, flux, flux error, quality and sector. The historical extract documentation flags the time system, flux origin and lineage for verification. BTJD and PDCSAP are expectations in that investigation and are not application defaults.
- The Bronze plan and manifests record star and product retrieval work. KOI/KIC and TOI/TIC metadata can relate catalog signals to hosts where audited. A host may contain multiple signals. Per-signal Silver metadata and notebook processing use catalog ephemerides to normalize and fold photometry, but local per-signal outputs are not an observation service or a verified join from the released catalog to a specific product. Some historical extracts lack original FITS headers and product checksums.
- No project observation is bundled. A redistributable sample would require a specific archive product identifier, verified units and time metadata, source and use terms, and a documented extraction with original values and quality treatment.

See the repository’s [photometry inventory](../data/lightcurves/README.md), [source investigation](../docs/research/zeina-emad/kepler-tess-lightcurves.md), and [canonical renderer](../AI/transit.py).

## CSV handling and calculations

Papa Parse runs in a dedicated worker. Comma-delimited files must have a header with unique nonempty names. Limits are 3 MiB and 25,000 nonblank data records. Time and flux are required. Uncertainty and quality flags are optional. Invalid time or flux and malformed-width records are excluded with counts. Invalid supplied uncertainty is reported and left unavailable while its observation remains valid. Quality is kept as supplied, with no mission-specific quality filter. Duplicate timestamps are retained. CSV exports use input record order and include every valid observation. A chart sorts a copy of the measurements for view and preserves extrema in ordered buckets above 3,000 points. Uploaded measurements use markers so chart lines cannot imply coverage across gaps.

The browser holds files in memory until cleared, replaced, refreshed, or the user leaves the lab. The lab does not send or persist uploaded data. Original and transformed exports identify their representation and include available user-declared units, time metadata, and applied transform parameters. Text quality flags are spreadsheet-escaped when needed. The template and simulator use labeled synthetic data.

- Original flux uses the supplied timestamp and measurement unchanged.
- Median normalization divides flux and available uncertainty by the same finite positive median. The transform is unavailable for magnitude and ppm representations, invalid factors, or nonfinite results.
- Centered phase uses positive modulo of (time − epoch) / period + 0.5, minus 0.5, yielding [−0.5, 0.5). The user supplies a positive period in the timestamp unit and an epoch compatible with the time scale and offset. Phase plots retain the originally supplied flux.
- The simulator computes disk overlap divided by the area of a uniformly bright star. The projected path is central with constant speed. First and last contact delimit the user-selected duration. A fully superimposed planet produces a fractional depth of the squared planet-to-star radius ratio.

The Plotly basic browser bundle loads with the plot component and stays separate from the initial application bundle. Chart sharing controls are absent. Zoom, pan, reset, and local PNG downloads are provided. PNG exports are exploratory chart images.

## Proposed backend adapter

This contract is a proposal and is not implemented. Two read operations would be sufficient.

1. **List linked observations** by exact mission and candidate identifier. Return canonical candidate identity, verified host IDs with namespace, and cursor-paginated observation entries with opaque product IDs, mission, campaign/quarter/sector, source archive URL and product release, time range, optional verified period and epoch with units/time scale/offset and provenance, and association provenance. Distinguish a verified empty list, an unresolved mapping, and temporary unavailability. Host ownership alone is insufficient to label a particular dip as that candidate’s transit.
2. **Retrieve photometry** by opaque observation ID. Return time and flux arrays or row records with explicit units, time scale, reference offset, flux representation, nullable uncertainty and quality, segment metadata, data provenance, release/checksum, and any quality/preprocessing already applied. Validate access and observation IDs on the server. Use bounded cursor pages with stable cadence ordering and explicit continuation. For full-series analysis or export, fetch every page or provide an explicit full-data download. Never disclose internal filesystem paths.

A future renderer operation should take a verified observation ID and a compatible, provenance-bearing period, epoch, and duration. It should call the existing versioned canonical renderer, returning a 96 × 64 grayscale PNG or a structured insufficiency error. The renderer uses finite times and flux with quality equal to zero, positive per-segment median scaling, a ±3-duration phase window, 96 median bins, cadence and transit-bin coverage thresholds, 2nd/98th percentile range scaling, and a sparse black curve on white. Exports from the lab do not satisfy that contract. The Lab performs no AI inference.

Run `npm.cmd test` from `frontend/` to verify deterministic parsing, transformations, simulation, sampling and CSV exports.
