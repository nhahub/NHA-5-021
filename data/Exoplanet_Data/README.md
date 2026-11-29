# Exoplanet catalogs

- `Cleaned/Kepler/` and `Cleaned/Tess/`: Fares Ahmed's exploratory cleaned
  tables (7,397 and 6,893 rows), metadata and dropped-column exports. The
  notebooks `notebooks/exoplanet/Kepler.ipynb` and `notebooks/exoplanet/Tess.ipynb` describe their transformations.
  Missing uncertainties were filled with zero; TESS also discards lower-error
  and limit/symmetry fields. These outputs are not accepted scientific/model
  inputs until those choices are reviewed. Original catalog snapshots remain
  intact. See the [integration review](../../docs/research/team-integration-2026-11-20.md).
- `Cleaned/Planets/`: Fares Hesham's cleaned exoplanet table
  (`Planets_Cleaned.csv`, 6,425 rows × 38 columns), retaining 35 core
  planetary, stellar, systemic, and observational columns from the full
  703-column `Planets.csv` catalog alongside 3 binary missingness flags
  (`pl_orbeccen_is_null`, `st_met_is_null`, `st_age_is_null`) generated
  during physics-based imputation. Original catalog snapshots remain intact.
- `Cleaned/NeoWs/`: Fares Hesham's flattened and cleaned near-Earth object
  table (`NeoWs_Cleaned.csv`, 34 rows × 21 columns), parsed from the nested
  JSON feed in `../General_Data/near_earth_objects/NeoWs.csv` covering close approaches from
  `2026-10-01` to `2026-10-07`. Drops the 3 API pagination link rows, expands
  estimated diameters (`min`/`max`/`avg` in meters and kilometers), relative
  velocities (`km/s` and `km/h`), and miss distances (`AU`, `lunar`, `km`),
  and retains duplicate entity IDs (`3014117` and `2660096` for asteroid
  `1998 SL36`) without alteration so downstream deduplication choices remain
  explicit. Original catalog snapshots remain intact.
- `Cleaned/Donki/`: Fares Hesham's cleaned solar flare event table
  (`Donki_cleaned.csv`, 10 rows × 19 columns), parsed from `../General_Data/space_weather/DONKI.csv`
  covering GOES-P EXIS flare observations from `2026-10-04` to `2026-10-10`.
  Converts UTC timestamps to compute event durations (`duration_min`) and peak
  rise times (`rise_time_min`), decomposes `classType` into logarithmic flare
  categories (`flare_class`, `flare_scale`) and physical X-ray flux
  (`peak_flux_wm2`), parses heliographic coordinates (`sourceLocation`) into
  signed `solar_lat` and `solar_lon` degrees, extracts associated coronal mass
  ejections (`linked_cme_id`, `has_cme`) and official alert counts (`alert_count`)
  from nested JSON strings, fills missing analyst notes with `"No analyst notes"`,
  and drops redundant catalog/administrative metadata (`catalog`, `instruments`,
  `linkedEvents`, `sentNotifications`, `submissionTime`, `versionId`, `link`).
  Original catalog snapshots remain intact.
- `catalogs/Kepler.csv` and `catalogs/Tess.csv`: the supplied catalog snapshots
  profiled by Fares Ahmed. Use `python scripts/profiling/profile_koi.py` / `python scripts/profiling/profile_toi.py`
  from the repository root; default profile output is `profiles/` in this folder.
- `catalogs/Planets.rar`: compressed archive containing the raw NASA Exoplanet
  Archive `Planets.csv` snapshot (6,445 rows × 703 columns) used to build
  `Cleaned/Planets/Planets_Cleaned.csv`.
- [General_Data](../General_Data/README.md) holds the canonical raw DONKI and NeoWs
  snapshots used by the corresponding cleaning notebooks.
- `catalogs/objects_of_interest/`: original supplied Kepler/TESS object-of-interest CSVs.
- `catalogs/confirmed_planets/K2_Planets.csv`: original supplied K2 table.

- `profiles/`: historical reports and missingness tables. Their embedded input
  paths describe the original run; the files now live here.

Read [candidate-catalog.md](../../docs/candidate-catalog.md) for known schema/label
limitations and pending source review. Original download timestamps and exact
provenance remain unknown where the supplied files do not record them.
The repository inventory records existing snapshot hashes, not invented retrieval dates.

To rerun the planet notebooks, extract the single `Planets.csv` member from
[`catalogs/Planets.rar`](catalogs/Planets.rar) into `output/exoplanet/` at the
repository root. Run [Understanding_Data](../../notebooks/exoplanet/Understanding_Data.ipynb)
first to produce `output/exoplanet/Planets_pre_cleaned.csv`, then run
[Planets](../../notebooks/exoplanet/Planets.ipynb). The
[DONKI](../../notebooks/exoplanet/Donki.ipynb) and
[NeoWs](../../notebooks/exoplanet/NeoWs.ipynb) notebooks read their CSVs directly
from the domain folders in `../General_Data/`. The cleaning notebooks write to the corresponding `Cleaned/` folders.
Use pandas 2.3.3 from the [data requirements](../../requirements/requirements-data.txt)
to reproduce the supplied tables. With that version, an offline rerun matched all
three cleaned CSVs within numerical rounding. With pandas 3.1.0, the same planet
notebook produced different imputed values in nine columns.

Before preparing combined tables, check units and versions, retain mission-specific
signal/star IDs and distinguish disposition, model confidence and research priority.

**Branch inventory update — 20 November 2026:** 
The two removed supplied Kepler/TESS variants remain recorded under
`retired_assets` in `data/registry.json`, including recoverable Git paths and
checksums. They were not declared equivalent to the canonical catalogues.
