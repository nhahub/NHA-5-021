# Project data

All shared dataset files live under `data/`, grouped by their purpose. Source
research stays in `docs/research/`, executable code stays in `scripts/` and `src/`,
and generated viewer pages stay in ignored `output/`.

| Folder | Contents | Main consumers |
|---|---|---|
| [AI_Data](AI_Data/README.md) | 23 original NASA/W3C references, 711 knowledge records, student material and simulator assumptions | Shahd, F9–F13 |
| [Exoplanet_Data](Exoplanet_Data/README.md) | Catalog CSV snapshots, supplied archive and historical profiling outputs | Fares Ahmed and Fares Hesham, F1/F2/F6/F8 |
| [lightcurves](lightcurves/README.md) | Bronze targets, download records, Silver signal metadata and 206 shared historical light curves | Zeina, F7 |
| [Imagery_Data](Imagery_Data/README.md) | Original browse sample plus reproducible Landsat-SCD, calibrated Delta and DynamicEarthNet catalogues; bulk imagery stays local | Hassan, F3–F5 |
| [General_Data](General_Data/README.md) | Supplied space-weather and near-Earth-object CSVs | Fares Hesham, F1/F2 |
| [references](references) | Original supplied data-links document | All owners |

## Verify before processing

The [20 November integration review](../docs/research/team-integration-2026-11-20.md)
records the newer cleaned exoplanet exports, TESS files and supplemental Shahd
tables, with separate hashes. The 25 October `registry.json` remains a historical
305-file inventory; its validator does not cover these newer additions. Shahd's
additional `data/catalog/` and root CSV files retain their contributed paths and
are not yet incorporated into the verified `AI_Data` knowledge corpus.

From the repository root, using Python 3.12:

```text
python -m pip install -r requirements/requirements-data.txt -r requirements/requirements-imagery.txt
python scripts/validate_project_data.py
python scripts/validate_shahd_ai_data.py --data data/AI_Data
python scripts/validate_hassan_pairs.py
```

[registry.json](registry.json) inventories the delivered evidence, its SHA-256,
byte size, previous path and source-branch revisions. Moving these files preserved
their committed bytes; the imagery cache was checked against its original manifest.
Hashes establish snapshot integrity, not scientific validity. Historic project
passages and generated profile reports retain their original source revision and
run context. Use this index for current paths.

## Processing rules and next work

Bronze/Silver/Gold describe data-product roles, not completed-model certifications.
Imagery uses `bronze/raw/`, `silver/processed/` and `gold/catalogs/`, with experimental
model outputs in ignored `output/`; see the [imagery layer review](../docs/research/hassan-gebril/imagery-data-readiness-2026-11-20.md).
Zeina's `data/lightcurves/` contains Bronze and Silver tables and the processing
notebooks are under `notebooks/lightcurves/`. Bulk time series from the latest
run require separate transfer. The historical shared sample is in `legacy_sample/`.

1. Review source terms, units, identifiers, quality flags and missing metadata.
   See the [branch collection audit](../docs/research/team-data-audit-2026-10-25.md).
2. Preserve originals. Put derived outputs in a separate `processed/` directory
   within the relevant domain, with parent hashes and transformation versions.
3. Agree the shared source registry and candidate/star joins. Exclude or explicitly
   resolve mixed-label stars before model splits; candidates are not confirmed planets.
4. Build deterministic preparation, profiles and validation before training or
   connecting assistant/UI consumers. No model performance or shared application
   completion follows from the presence of data.

New large downloads, embeddings, private workspaces, local databases and generated
products stay ignored until reviewed. The current bounded sample is intentionally
shared; do not force-add future bulk data. No credentials or assistant handoff
prompts belong in these folders.
