# NVIP figures

[Project README](../../../README.md) · Reviewed 18 December 2026

| Figure | What to check when updating it |
| --- | --- |
| [Hero](hero-banner.png) | Project name, tagline and orbital artwork |
| [Overview](Infographic.png) | Catalog, Gold, imagery and retrieval counts. Databricks SQL is for Kepler and TESS exploration. Azure SQL serves the site. |
| [Data pipeline](data-engineering-pipeline.svg) | Bronze, Silver and Gold products. Keep the [published Gold snapshot](../../../data/lightcurves/gold-release.md) distinct from [later batches](../../../automation/lightcurves/README.md). |
| [Scientific schema](scientific-database-erd.svg) | Mission, host, observation and view relationships in [Database](../../../Database) |
| [Accounts and workspaces](accounts-research-erd.svg) | [SQL definitions](../../../AI/sql) and [security rollout](../../security-rollout.md). Green rows are optional migration tables. |
| [AI and retrieval](ai-nlp-architecture.svg) | [Serving models](../../../AI/README.md), retrieval and voice. Keep [experiments](../../../AI/evaluations/2026-12-15) separate from production results. |
| [System overview](NVIP%20End-to-End%20System%20Architecture.png) | Online requests, [n8n research collection](../../../.github/workflows/cloud-papers.yml) and [light-curve processing](../../../.github/workflows/cloud-lightcurves.yml) |
| [Application details](system-architecture.svg) | Browser, [API](../../../AI/app.py), [security controls](../../../AI/security.py), Azure SQL, model inference and Databricks SQL catalog exploration |

[Earlier overview](project-infographic.webp) is retained for historical reference. The root README uses the two high-resolution PNGs above and the SVG details. Check text at GitHub reading width and keep credit and status labels visible.
