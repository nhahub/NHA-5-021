# Scientific data and research APIs

## Where the CSVs relate

The cleaned [Kepler](../../data/Exoplanet_Data/Cleaned/Kepler/Kepler_cleaned.csv) and [TESS](../../data/Exoplanet_Data/Cleaned/Tess/Tess_cleaned.csv) files describe candidates from different missions. A KIC or TIC identifies the observed star. A KOI or TOI identifies a particular candidate around that star. A host can have several signals with different dispositions.

| Source key | Referenced key in NASA_DB | Meaning |
| --- | --- | --- |
| `kepler_metadata.kepname`, `Light_Curve_Signals.kepoi_name` | `Kepler.kepoi_name` | Kepler candidate |
| `tess_metadata.toi`, `Light_Curve_Signals.toi` | `Tess.toi` | TESS candidate. The public display identifier is `toidisplay`, e.g. `TOI-700.02`. |
| `Light_Curve_Processing.signal_id` | `Light_Curve_Signals.signal_id` | Processing measurements for a particular signal |
| `Kepler.kepler_name` | `Planets.pl_name` | Named planet, where recorded |
| `Planets.hostid`, `Tess.hostid` | `Stars.starid` | Internal host record, where available |

Kepler `kepid` is a KIC number. TESS `tid` is a TIC number. Keep the mission alongside each value. Both host IDs and candidate IDs are strings at the API boundary. Null candidate links are retained. Science endpoints expose processing metadata; the underlying brightness time series requires a separately identified observation product.

Apply the [analytical views](../../AI/sql/scientific_views.sql) to NASA_DB in one transaction, splitting batches at `GO`. The application uses managed identity with SELECT on the three views. The [TESS CSV loader](../../scripts/sync_tess_science.py) inserts absent candidates and metadata. It sets a missing TESS signal link only when the source TOI and TIC both match. It resolves host-table references only for unique hostname matches.

## HTTP endpoints

| Method and path | Inputs | Result |
| --- | --- | --- |
| GET `/api/catalog` | Existing `q`, `mission`, `priority`. Optional `limit`, `offset`. | Versioned follow-up ranking catalog. Legacy clients receive their original response. |
| GET `/api/science/candidates` | `mission`, `q`, `star_id`, `disposition`, `limit`, `offset` | Mission catalog records with host, disposition and measurements |
| GET `/api/science/candidates/{mission}/{candidate_id}` | Exact mission and display identifier | Candidate record and verified signal IDs, or 404 |
| GET `/api/science/signals` | `mission`, `q`, `signal_id`, `star_id`, `candidate_id`, `label`, `linked=true/false`, `limit`, `offset` | Signal and processing metadata, including period in days and clean observation count |
| GET `/api/science/summary` | Optional `mission` | Candidate, distinct host, signal and linkage counts, measured-period count, mean orbital period and mean signal baseline in days |
| POST `/api/research/ask` | Existing JSON `{"question":"What is a transit?"}` | Cited answer or insufficient evidence |
| POST `/api/research/conversations` | JSON `{"question":"How does it affect brightness?","history":["What is a transit?"]}` | Cited follow-up. The client carries up to four prior user questions. Short references use the latest topic. The server does not archive transcripts. |
| GET `/api/research/knowledge` | Search with `q`, `limit`, `offset`, or retrieve one passage with `id` | Ranked eligible passages or one source record with attribution, locator and license |
| GET `/api/research/papers` | Search journal articles with `q`, `limit`, `offset`, or retrieve metadata with `id=<DOI>` | Title, authors, date, venue and publisher DOI link from Crossref |

Scientific lists default to 40 rows and allow up to 100. Literature lists allow up to 20. Advance using `next_offset` until it is null. A single-source lookup returns `record`. External provider failures and database outages return an error so consumers can distinguish an outage from an empty search. Full-text access depends on the publisher. [Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)

The versioned ranking catalog and mission catalogs are different releases with different selection criteria. Use the science summary for cleaned mission counts and the original catalog for ranking.
