<p align="center"><img src="frontend/public/favicon.svg" width="76" height="76" alt="NVIP orbital monogram"></p>

![NVIP Saturn banner. Beyond observation. Into discovery.](docs/assets/readme/hero-banner.png)

<h1 align="center">NVIP · NASA Visual Intelligence Platform</h1>
<p align="center"><strong>Beyond observation. Into discovery.</strong></p>
<p align="center">Explore planet candidates, compare Earth observations, follow research back to its sources, and turn scientific data into interactive analyses.</p>

<p align="center"><a href="https://ai-in-space.azurewebsites.net/"><strong>Open the live platform ↗</strong></a></p>

<p align="center">
  <img alt="React and Vite" src="https://img.shields.io/badge/frontend-React%20%2B%20Vite-244566">
  <img alt="Python and ONNX Runtime" src="https://img.shields.io/badge/intelligence-Python%20%2B%20ONNX-59471F">
  <img alt="Azure SQL and App Service" src="https://img.shields.io/badge/platform-Azure%20SQL%20%2B%20App%20Service-23486E">
</p>

<p align="center"><strong>Digital Egypt Pioneers Initiative (DEPI)</strong> · Microsoft Data Engineering · Round 5 · ALX5_AIS5_S1</p>

| Catalog serving release | Photometry preparation | Research retrieval |
| :--- | :--- | :--- |
| **11,457** versioned research-priority records | **17,594** target signals in the Bronze target list | **1,640** indexed windows derived from 567 eligible passages |

[Catalog manifest](AI/models/manifest.json) · [Light-curve inventory](data/lightcurves/README.md) · [Retrieval manifest](AI/models/research-rag-v1/manifest.json)

**Gold light curves.** Download 2,208 processed Kepler and TESS signals with metadata and SHA-256 checksums. [GitHub release](https://github.com/HassanG04/AI_in_Space/releases/tag/lightcurves-gold-2026-12-12) · [Data card](data/lightcurves/gold-release.md) · [Processing code](scripts/build_restored_lightcurves.py) · [Release packager](scripts/package_lightcurve_gold.py)

**Contents** · [I. Discover](#chapter-i--discover-nvip) · [II. Data](#chapter-ii--behind-the-data) · [III. Intelligence](#chapter-iii--behind-the-intelligence) · [IV. Platform](#chapter-iv--behind-the-platform) · [V. Engineering](#chapter-v--engineering-reference)

[Editable project handbook](<docs/NVIP Project Documentation.docx>) · [Project slides](docs/NVIP_Presentation.pptx) · [AI services and evaluations](AI/README.md) · [Account migration](docs/setup/account-management.md) · [Production-readiness results](AI/evaluations/2026-12-07/README.md) · [Cloudflare and Neon pilot](pilot/README.md)

## Chapter I — Discover NVIP

Scientific observations arrive as mission-specific tables, time series, raster imagery and publications. Each uses its own identifiers, units and quality conventions. NVIP brings selected datasets into a common web experience so a user can inspect an observation, understand how it was prepared, and see what an analysis can support. The project has three practical objectives: make evidence traceable, put scientific tools within reach of learners and researchers, and document the limits of every model-driven interpretation.

### Project Overview & Key Metrics

The infographic below summarizes the end-to-end journey of NVIP—from raw astronomical and Earth observation data ingestion through our Medallion pipeline, Azure SQL warehousing, and AI/RAG evaluation benchmarks, down to the user-facing scientific workspaces and DEPI curriculum alignment.

![NVIP Project Overview Infographic: Data sources, Medallion pipeline, Azure SQL architecture, AI evaluation metrics, and platform workspaces](docs/assets/readme/Infographic.png)

| Destination | What you can do |
| --- | --- |
| **Exoplanet Explorer** | Look up Kepler and TESS records and inspect a candidate’s supporting measurements. Upload photometry or try a simulated transit, examine phase and normalized flux, and try tabular or folded-curve image classification. |
| **Earth Observation** | Inspect a documented satellite pair or upload two views of the same footprint. Compare dates, optionally exclude invalid cells with a mask, and review vegetation gain and loss, alignment and usable coverage. Water change is inconclusive. |
| **Research Center** | Ask questions about the supported references, inspect quoted evidence, search curated passages or Crossref records, and use private research rooms with invitations and messages. |
| **Analytics & Insights** | Explore prepared scientific summaries or upload a CSV to build charts. Review profiling results, adjust column interpretations, filter cohorts, and export selected data and charts. |

**Student** presents guided explanations and entry points in the pilot. The migration maps existing Explorer accounts to Student and preserves their IDs and data. **Researcher** brings methods and detailed evidence forward. Sensitive operations require a Researcher session. Private rooms also enforce membership and ownership. The header controls background music, and Accessibility controls motion and master sound.

The public experience uses astronomical observations, a transit story, cinematic motion and an orbital Exploration Hub. **Voices of the Universe** pairs narration with a transcript and captions. **Light Curve Lab** maps observations to sound with synchronized chart position and explicit gaps for unusable observations. Motion and sound can be controlled independently. [Frontend routes](frontend/src/App.jsx) · [Audio system](frontend/AUDIO_SYSTEM.md) · [Light Curve Lab](frontend/LIGHT_CURVE_LAB.md)

<!-- Website showcase: landing-page.webp, exploration-hub.webp, exoplanet-explorer.webp, light-curve-lab.webp, ai-analysis-lab.webp, earth-observation.webp, ask-nvip.webp, dashboard-builder.webp, platform-walkthrough.mp4. See docs/assets/readme/README.md. -->

## Chapter II — Behind the Data

We preserve supplied observations and provenance in **Bronze**, validate and standardize domain-specific products in **Silver**, and build **Gold** products around named consumers. Examples include the versioned candidate release, spatial imagery manifests and the research retrieval bundle. The layers describe how artifacts are prepared and consumed, with different completion points for each domain.

![Domain-specific Bronze and Silver preparation, release products and consumers](docs/assets/readme/data-engineering-pipeline.svg)


| Domain | Source or upstream inventory | Prepared product or serving release |
| --- | --- | --- |
| Kepler and TESS | 9,564 Kepler and 8,148 TESS catalog rows | 7,397 + 6,893 = **14,290** cleaned rows. The **11,457**-row priority release is built from a separate eligibility screen on the original catalogs. |
| Confirmed planets and stellar context | Planet archive exports and mission host-star measurements | **6,425** cleaned planetary records. Mission identifiers and host properties remain part of catalog context. |
| Light curves | **17,594** catalog target signals and **1,231** Bronze manifest star entries | **1,437** Silver signal metadata records. The historical 200 Kepler and six TESS sample files contain **13,064,237** cadence rows. The [expanded Gold build](AI/evaluations/2026-12-07/lightcurves.md) verified 2,182 arrays from 1,995 stars. The scalers exclude six cross-mission conflict signals. |
| Near-Earth objects and solar flares | Ten supplied NeoWs rows and ten supplied DONKI rows | NeoWs expands to **34** close-approach rows. DONKI yields **10** processed flare rows. These are bounded samples. |
| Earth observation | **900** DynamicEarthNet pairs and **2,385** original Landsat-SCD pairs | Spatial split, pair and quality manifests support reproduction. Bulk imagery and intermediate training data have separate acquisition instructions. |
| Research and education | **72** Bronze input files and **23** extracted documents | **727** Silver passages, **669** cited Gold passages, **567** retrieval-eligible passages and **1,640** indexed windows. Student materials, tutor cases and simulator packages are separately curated. |

The main engineering decisions concern units and lineage. Catalog views preserve KIC/TIC identities, expose period in days, duration in hours and depth in parts per million, and keep unresolved joins visible. Profile reports track missing observations and define screening rules. Historical cleaned exports contain imputation and error-column simplifications. Inference and the priority rubric use their own documented source and missingness contracts.

The database uses domain tables, three scientific views, a checksum-keyed serving catalog and separate identity and research schemas. The catalog loader validates file identity and relational keys before a transaction, then re-reads the stored release for an exact match. [Data lineage, metric sources and reproducibility](docs/nvip-data-engineering.md)

![Scientific SQL tables, foreign keys and read views](docs/assets/readme/scientific-database-erd.svg)
![Account and research workspace SQL foreign keys](docs/assets/readme/accounts-research-erd.svg)

## Chapter III — Behind the Intelligence

![Transit, satellite change, research retrieval and priority processing](docs/assets/readme/ai-nlp-architecture.svg)

| Production system | Evaluation population | Measured result |
| --- | --- | --- |
| Tabular RBF SVM | 2,018 catalog signals | 79.8% accuracy · 81.6% balanced accuracy |
| Visual RBF SVM | 40 phase-folded transit plots | 77.5% accuracy · 78.1% balanced accuracy |
| Vegetation change, registered Sentinel-2 ResNet18 | 20 city pairs | 26.72% localization recall · 20 answered |
| Same vegetation model | 24 Rennes tiles | 18.21% directional F1 across all tiles · 3 answered |

Transit scores are uncalibrated decision margins. The small plot test included two TESS positives and zero TESS negatives. The city and Rennes comparisons were used for model selection, so they cannot establish accuracy in new regions. Withheld pairs count as missed changes in all-pairs scoring. Water stays inconclusive. [Transit manifest](AI/models/manifest.json) · [Vegetation selection and limitations](AI/evaluations/2026-12-06/release-selection.md)

**Ask NVIP** combines lexical retrieval with MiniLM semantic representations, a fitted ranker and a cross-encoder. A pinned FLAN-T5 reader drafts an answer and evidence checks select supported text, return a sourced excerpt or abstain. Citations carry passage IDs, locators, excerpts and rights notices. On the recorded 50-question evaluation, normal retrieval and answer selection produced 17 fully correct, 9 partial, 6 wrong and 5 declined responses among 37 answerable questions. The assistant declined all 13 unsupported questions in that set. The result is specific to this evaluation. **Scientific Literature** searches curated evidence and Crossref publication metadata. Full-text availability follows the original publication and access terms. [RAG architecture and limits](AI/models/research-rag-v1/README.md) · [Evaluation](AI/models/research-rag-v1/evaluation.json) · [Literature integration](frontend/SCIENTIFIC_LITERATURE.md)

**Student learning** combines a card and glossary chatbot with a lunar resource simulator. It calculates quantities for the chosen crew, duration and reference profile and lists unresolved inputs. [Student service](AI/studentchatbot)

**Deterministic tools** include the research-priority rubric, transit simulation, sonification and dashboard calculations. Priority uses radius, irradiation, transit depth and host brightness to screen follow-up value, with explicit coverage thresholds. Its score does not measure habitability. Scientific Analytics reads prepared, versioned snapshots. Dashboard Builder profiles and analyzes uploaded CSV and Parquet tables in browser workers and produces local exports. [Priority and model contracts](AI/README.md) · [Analytics snapshot](frontend/ANALYTICS_SNAPSHOT.md) · [Dashboard Builder](frontend/DASHBOARD_BUILDER.md)

## Chapter IV — Behind the Platform

### End-to-End System Architecture

The diagram below illustrates how NVIP integrates multi-source NASA and scientific inputs through the Bronze–Silver–Gold pipeline into a cloud-hosted application on Microsoft Azure. It highlights the interaction between the React (Vite) frontend, the Python REST API service layer, ONNX/RAG inference modules, Azure SQL persistence, external Crossref metadata services, and the automated GitHub Actions CI/CD workflow.

![NVIP End-to-End System Architecture across NASA data sources, Medallion pipeline, Azure App Service, AI models, and CI/CD](docs/assets/readme/NVIP%20End-to-End%20System%20Architecture.png)

![Browser, Python service, SQL, inference, Crossref and Azure deployment architecture](docs/assets/readme/system-architecture.svg)


| Layer | Implemented stack |
| --- | --- |
| Web application | React, React Router, Vite, CSS, Lucide, Plotly, Papa Parse and Web Workers |
| Acquisition and preparation | Python, pandas, NumPy, PyArrow, Jupyter, CSV, Parquet, JSON and JSONL |
| Intelligence | scikit-learn training and exported SVM artifacts, Pillow, paired PyTorch training and ONNX Runtime inference |
| Backend | Python standard-library `ThreadingHTTPServer` and JSON or multipart HTTP |
| Persistence and hosting | Azure SQL, T-SQL, pyodbc and ODBC Driver 18, Azure App Service managed identity |
| Interaction and verification | Web Audio, local accessibility preferences, responsive layouts, ESLint, Node tests, Python unittest, Playwright and axe |
| CI/CD | GitHub Actions for repository checks, packaging, Azure deployment and smoke tests |

The server serves the production React build and routes APIs before SPA fallback. Web sign-in uses a secure, HttpOnly host-only session cookie. SQL procedures enforce session validity and private workspace access. Invitations are expiring and single-use, and message operations enforce membership. The legacy bearer-token API has its own contract. The deployment workflow prepares model assets and verifies the packaged revision through health and scientific smoke requests. A health response establishes endpoint availability. A signed-in workflow, SQL access and a final deployed frontend need their own verification. [SQL and account setup](docs/setup/research-communication.md) · [Deployment workflow](.github/workflows/deploy-exoplanet-demo.yml)

<details>
<summary>What runs in the browser?</summary>

The browser handles CSV profiling and chart exports, transit simulation, audio playback and sonification. The server handles account sessions, private research data and scientific model requests. This boundary lets Dashboard Builder analyze local uploads without sending the CSV to the API.

</details>

**Microsoft Data Engineering in practice.** The project applies source inventory, incremental preparation, data quality checks, relational modeling, transaction boundaries, reproducible serving and managed identities. The [original proposal](<docs/references/NASA Visual Intelligence Platform Proposal.pdf>) and [roadmap](docs/roadmap.md) describe possible extensions involving Data Factory, ADLS, Databricks, Synapse and Power BI. The implementation documented here uses the stack above.

## Chapter V — Engineering Reference

| Directory | Responsibility |
| --- | --- |
| [data/](data/README.md) · [notebooks/](notebooks) | Domain datasets, manifests, notebooks and scientific preparation |
| [scripts/](scripts) · [src/](src) | Acquisition, validation, experiments and reusable data/imagery code |
| [Database/](Database) · [AI/sql/](AI/sql) | Scientific and account schema, views and stored procedures |
| [AI/](AI/README.md) · [models/](models) | HTTP backend and live artifacts under AI/models, plus historical benchmark sources under models |
| [frontend/](frontend/README.md) · [tests/](tests) | React application, browser validation and repository checks |
| [docs/](docs) · [.github/workflows/](.github/workflows) | Evidence, operational guides and automation |

### Run on Windows

Use Python **3.12** for the packaged runtime and Node.js **24** with npm to match deployment CI. Make sure `python --version` reports 3.12 in your shell. From the repository root, start the backend in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r AI/runtime-requirements.txt
.\.venv\Scripts\python.exe -m AI.rag.assets
$env:NVIP_ENABLE_SATELLITE_CHANGE = '1'
.\.venv\Scripts\python.exe -m AI.app
```

In another PowerShell window, start the frontend.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

Vite normally listens on port 5173 and forwards `/api` to port 8000. Use `npm.cmd run build` to create `frontend/dist`. RAG setup downloads pinned ONNX assets and verifies their hashes. Some training inputs require separate acquisition. Real account access needs the Azure SQL-backed environment, or a local preview proxied to the approved Azure App Service. [Setup, API examples and test commands](docs/nvip-engineering-reference.md)

### Validation and limits

Use the repository data validators, model manifests, local frontend tests and fixture browser suites for their respective checks. Automated accessibility tests complement keyboard, contrast and reduced-motion review. They do not establish full WCAG conformance. Final hosted smoke tests, authenticated journeys and release test totals belong to the final documentation pass. Scientific priorities include wider independent model evaluation, completing shared Gold photometry and reviewing evidence selection across a broader research corpus. [Release verification](frontend/RELEASE_VERIFICATION.md) · [Testing](frontend/TESTING.md) · [Visual asset inventory](docs/assets/readme/README.md)

### Team and acknowledgments

| Academic details | |
| --- | --- |
| Project | NASA Visual Intelligence Platform (NVIP) |
| Program | Digital Egypt Pioneers Initiative (DEPI) |
| Track | Microsoft Data Engineering |
| Round | 5 |
| Group | ALX5_AIS5_S1 |
| Instructor | Mohamed Hamed |

**Team** · Zeina Emad · Fares Ahmed · Fares Hesham · Hassan Gebril · Shahd Usama

NVIP is an independent academic project and is not an official NASA product. We acknowledge the mission, archive, dataset and open-source teams whose work supports this project. Rights and credit are recorded per source and asset. [Dataset index](data/README.md) · [Frontend asset credits](frontend/ASSET_ATTRIBUTION.md) · [Research corpus rights](<data/last version chatbot/DOCUMENTATION/RIGHTS_AND_ATTRIBUTION.md>) · [Contribution workflow](CONTRIBUTING.md)
