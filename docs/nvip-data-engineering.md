# NVIP data engineering and evidence

[Project README](../README.md) · [Engineering reference](nvip-engineering-reference.md) · [Data index](../data/README.md)

## Layer contracts and validation

| Layer | Inputs and outputs | Evidence and controls |
| --- | --- | --- |
| Bronze | Mission table snapshots, MAST target/download metadata, supplied NASA event exports, imagery source and pair metadata, copied research inputs | Preserve original bytes and source identifiers. Record mission, footprint or date, checksums, archive location and acquisition outcomes where documented. |
| Silver | Profiled and cleaned tables, signal processing metadata, validated imagery pairs and split inputs, extracted evidence | Preserve units, ambiguity and exclusions. Validate row shapes, unique keys where meaningful, alignment and masks, document and passage lineage, and measured versus imputed values. |
| Gold | Named, versioned products for a consumer | Catalog checksums, documented imagery split and audit indexes, retrieval evidence and student resources, prepared analytics snapshots. The completeness of Gold is evaluated per product. |

## Inventory and source files

| Domain and unit | Before | After or downstream artifact |
| --- | --- | --- |
| Kepler candidate rows | [9,564 original rows](../data/Exoplanet_Data/catalogs/Kepler.csv) | [7,397 cleaned rows](../data/Exoplanet_Data/Cleaned/Kepler/Kepler_cleaned.csv) |
| TESS candidate rows | [8,148 original rows](../data/Exoplanet_Data/catalogs/Tess.csv) | [6,893 cleaned rows](../data/Exoplanet_Data/Cleaned/Tess/Tess_cleaned.csv). The combined cleaned total is 14,290. |
| Candidate serving records | Original catalog measurements screened for confirmed or unresolved candidates | [11,457 priority records](../AI/models/manifest.json), including 111 high, 10,840 low and 506 insufficient evidence |
| Confirmed planetary rows | [Planet archive and companion catalogs](../data/Exoplanet_Data/README.md) | [6,425 cleaned rows](../data/Exoplanet_Data/Cleaned/Planets/Planets_Cleaned.csv). Some contextual values are imputed. |
| Stellar context | Host measurements in Kepler, TESS and planetary tables | [Stars schema and related planet/mission records](../Database/NASA.sql). A host can have several candidate rows. |
| Targets and stars | [17,594 target signals and 1,231 manifest star entries](../data/lightcurves/README.md) | 940 successful planned star downloads reported in the manifest. The manifest records availability and does not establish that all original light-curve files are shipped. |
| Processed signal metadata | Mission and target labels joined to available observation products | [1,437 Silver rows](../data/lightcurves/silver/silver_signals.parquet). Time coverage, epoch refinement and exclusions travel with the processing metadata. |
| Historical photometry cadence rows | [200 Kepler curves with 12,080,728 rows and six TESS curves with 983,509 rows](research/team-integration-2026-11-20.md) | **13,064,237 cadence rows** in these historical samples combined. They support historical checks and are distinct from the latest manifest/Silver counts. |
| NeoWs | [Ten supplied source rows](../data/General_Data/near_earth_objects/NeoWs.csv) | [34 close-approach rows](../data/Exoplanet_Data/Cleaned/NeoWs/NeoWs_cleaned.csv) after expansion. Approach rows and unique objects use different keys. |
| DONKI | [Ten supplied space-weather rows](../data/General_Data/space_weather/DONKI.csv) | [Ten cleaned flare rows](../data/Exoplanet_Data/Cleaned/Donki/Donki_cleaned.csv), with timestamp-derived duration and class processing in the notebook. |
| DynamicEarthNet | 1,800 monthly observations | 900 annual pairs with location partitions. The final benchmark uses 660 train, 120 validation and 120 test pairs. [Readiness](research/hassan-gebril/imagery-data-readiness-2026-11-20.md) · [Benchmark](research/hassan-gebril/water-change-benchmark.md) |
| Landsat-SCD | 2,385 original pairs, with augmented copies excluded | Corrected spatial audit groups 606 training, 567 validation, 606 test and 606 excluded overlaps. [Split and audit](research/hassan-gebril/imagery-data-readiness-2026-11-20.md) |
| Research | 72 Bronze files, 23 extracted documents and 727 Silver passages | [669 Gold research passages and 567 retrieval inputs](<../data/last version chatbot/GOLD/gold_manifest.json>). Index preparation produces [1,640 search windows](../AI/models/research-rag-v1/manifest.json). |
| Educational packages | Source passages, verified tables and curated reading material | Separate Gold products for student cards, tutor references, scientific data and the simulator. [Completion and deliverables](<../data/last version chatbot/DOCUMENTATION/FINAL_COMPLETION_REPORT.md>) |

The CSV inventory counts data records with a CSV parser. [Integration inventory](research/team-integration-assets-2026-11-20.json) preserves structural counts and hashes for historical transfers. [Analytics source snapshot](../frontend/src/pages/analytics/snapshot.json) records the release references, cohort counts and historical model rows used by the frontend. A row in a mission catalog, a unique host star, a signal, and one photometry cadence describe different observations.

## Domain processing

Source families include the NASA Exoplanet Archive for Kepler, TESS and planetary parameters, MAST for mission photometry, NASA NeoWs and DONKI for event samples, and published DynamicEarthNet and Landsat-SCD distributions for paired imagery. The research package preserves the original publication or institution for each eligible excerpt. [Source and unit audit](candidate-catalog.md) · [Data index](../data/README.md)

- **Catalogs and stars.** Profile archive snapshots before filtering. Kepler and TESS notebooks trim unusable columns, check ranges and export cleaned data plus metadata and removed-column records. Preserve mission dispositions, use mission-qualified identities, and distinguish missing measurements, cleaned imputations and evidence used in inference. Some historical exports replace missing uncertainty with zero or simplify asymmetric errors. These transformations require review before uncertainty-aware analysis. The priority package uses eligible original measured fields, keeps evidence coverage and records the release checksum. [Catalog profiles and caveats](candidate-catalog.md) · [Kepler notebook](../notebooks/exoplanet/Kepler.ipynb) · [TESS notebook](../notebooks/exoplanet/Tess.ipynb) · [Planet preparation](../notebooks/exoplanet/Planets.ipynb)
- **Photometry.** Mission/host join keys, catalog ephemerides, time coverage, quality fractions and failure manifests help distinguish unavailable observations from rejected signals. Historical visual training normalizes by quarter or sector and checks folded phase coverage. The browser lab supports mapped columns, normalization and phase folding with compatible inputs. Time system, provenance and new shared Gold files remain release considerations. [Acquisition and evidence](research/zeina-emad/kepler-tess-lightcurves.md) · [Bronze notebook](../notebooks/lightcurves/lightcurvers_bronze.ipynb) · [Pipeline guide](../data/lightcurves/README.md)
- **NEOs and solar activity.** Supplied NeoWs and DONKI samples are stored separately. The NeoWs notebook expands nested close approaches; DONKI normalizes timestamps, derives duration and processes flare classes. Source coverage and wider reproducibility require further validation. These sources do not enter the transit classifiers. [NeoWs notebook](../notebooks/exoplanet/NeoWs.ipynb) · [DONKI notebook](../notebooks/exoplanet/Donki.ipynb)
- **Paired imagery.** Download public releases with the supplied scripts, build earlier/later image and label pairs, record footprint and acquisition dates, validate shape and joint support, and partition by geography before tuning thresholds. Keep the raw distribution, audited split, model input grid and benchmark result separately identifiable. [DynamicEarthNet preparation](research/hassan-gebril/dynamic-earthnet-preparation-2026-11-19.md) · [Imagery data and acquisition](../data/Imagery_Data/README.md)
- **Research and education.** Preserve sources and rights in Bronze, then extract, clean, rechunk and hash text with document locators. Gold excludes inappropriate evidence, including flattened tables and verification renders from the retrieval inputs, and carries citation details into the index. The student, simulator and tutor packages have separate roles. [Transformation rules](<../data/last version chatbot/DOCUMENTATION/TRANSFORMATION_RULES.md>) · [Lineage](<../data/last version chatbot/DOCUMENTATION/DATA_LINEAGE.md>) · [Research build and evaluation](../AI/models/research-rag-v1/README.md)

## SQL Server and release loading

[Scientific DDL](../Database/NASA.sql) models stars and planets, NEOs and their approaches, solar flares, Kepler/TESS and their metadata, and light-curve signals and processing. Examples of domain relationships include planet-to-host, approach-to-asteroid, and processing-to-signal. [Scientific views](../AI/sql/scientific_views.sql) expose `science.Candidates`, `science.LightCurveSignals` and `science.MissionSummary`. They preserve KIC/TIC context and expose candidate linkage, counts and measured values for read-only [science endpoints](../AI/science_api.py).

The [catalog loader](../AI/load_sql_catalog.py) verifies the release SHA-256 against the manifest, then checks uniqueness of mission and candidate ID. Within a transaction it obtains an exclusive application lock, inserts via `OPENJSON` for a new release and compares every stored payload to the pinned artifact. The primary key includes release SHA, mission and candidate ID. An operator loads with interactive identity; App Service reads with managed identity. [SQL read path](../AI/sql_catalog.py)

[Account DDL](../Database/Users.sql) and [workspace migrations](../AI/sql/workspace_accounts.sql) cover user profiles, password credentials, sessions, preferences, room ownership and invitations. [Research migrations](../AI/sql/research_communication.sql) cover rooms, membership and messages. Procedures enforce access, invitation limits and transactional writes. [Provisioning sequence](setup/research-communication.md)

## Evidence still pending

- Shared Gold light curves, original observing-file provenance for all reported downloads, broader temporal and spatial coverage, and validated end-to-end reload of the full scientific database from available artifacts.
- Independent scientific review of imputed planet or stellar fields, more TESS visual test signals, transfer of satellite performance outside tested locations, and broader human review of research answers.
- Final hosted endpoints, deployed revision, authenticated account and research-room journeys, browser evidence and release test totals.

Earlier audit and design material remains available in [the October collection audit](research/team-data-audit-2026-10-25.md), [November integration review](research/team-integration-2026-11-20.md), [pipeline design](pipeline.md) and [repository readiness](setup/repository-readiness.md).
