<p align="center"><img src="frontend/public/favicon.svg" width="76" height="76" alt="NVIP orbital monogram"></p>

![NVIP Saturn banner. Beyond observation. Into discovery.](docs/assets/readme/hero-banner.png)

<h1 align="center">NVIP · NASA Visual Intelligence Platform</h1>
<p align="center"><strong>Beyond observation. Into discovery.</strong></p>
<p align="center">Explore planet candidates, compare Earth observations, follow research back to its sources, and turn scientific data into interactive analyses.</p>

<p align="center"><a href="https://ai-in-space.azurewebsites.net/"><strong>Open the live platform ↗</strong></a></p>

<p align="center">
  <img alt="React and Vite" src="https://img.shields.io/badge/frontend-React%20%2B%20Vite-244566">
  <img alt="Python and ONNX Runtime" src="https://img.shields.io/badge/intelligence-Python%20%2B%20ONNX-59471F">
  <img alt="n8n on GitHub Actions" src="https://img.shields.io/badge/automation-n8n%20%2B%20GitHub%20Actions-574282">
  <img alt="Databricks SQL catalog exploration" src="https://img.shields.io/badge/exploration-Databricks%20SQL-8D3D2E">
  <img alt="Azure SQL and App Service" src="https://img.shields.io/badge/platform-Azure%20SQL%20%2B%20App%20Service-23486E">
</p>

<p align="center"><strong>Digital Egypt Pioneers Initiative (DEPI)</strong> · Microsoft Data Engineering · Round 5 · ALX5_AIS5_S1</p>

| Catalog serving release | Photometry preparation | Research retrieval |
| :--- | :--- | :--- |
| **11,457** versioned research-priority records | **2,208** Gold signals from **2,021** mission/star IDs | **1,640** indexed windows derived from 567 eligible passages |

[Catalog manifest](AI/models/manifest.json) · [Light-curve inventory](data/lightcurves/README.md) · [Retrieval manifest](AI/models/research-rag-v1/manifest.json)

**Gold light curves.** Download 2,208 processed Kepler and TESS signals with metadata and SHA-256 checksums. [GitHub release](https://github.com/HassanG04/AI_in_Space/releases/tag/lightcurves-gold-2026-12-12) · [Data card](data/lightcurves/gold-release.md) · [Processing code](scripts/build_restored_lightcurves.py) · [Release packager](scripts/package_lightcurve_gold.py)

**Contents** · [I. Discover](#chapter-i--discover-nvip) · [II. Data](#chapter-ii--behind-the-data) · [III. Intelligence](#chapter-iii--behind-the-intelligence) · [IV. Platform](#chapter-iv--behind-the-platform) · [V. Engineering](#chapter-v--engineering-reference)

[Editable project handbook](<docs/NVIP Project Documentation.docx>) · [Project slides](docs/NVIP_Presentation.pptx) · [AI services and evaluations](AI/README.md) · [Account migration](docs/setup/account-management.md) · [AI experiments](#model-experiments) · [n8n automation](#scheduled-collection-with-n8n) · [Security](docs/security-rollout.md)

## Chapter I — Discover NVIP

NVIP helps students and researchers inspect a transit, compare two satellite observations and follow a scientific answer back to its source. **Azure App Service** hosts the website and Python API. **Azure SQL** stores the catalog, accounts and private workspaces. The team uses **Databricks SQL** to explore Kepler and TESS data and **n8n** to run scheduled research and photometry jobs on GitHub Actions.

![NVIP overview with Azure hosting, Databricks SQL catalog analysis, n8n workflows, security, AI evaluations and the DEPI team](docs/assets/readme/Infographic.png)

The infographic includes optional features and experimental results. See [account security](#account-security) for the current rollout and [model experiments](#model-experiments) for the latest comparisons.

| Destination | What you can do |
| --- | --- |
| **Exoplanet Explorer** | Look up Kepler and TESS records and inspect a candidate’s supporting measurements. Upload photometry or try a simulated transit, examine phase and normalized flux, and try tabular or folded-curve image classification. |
| **Earth Observation** | Inspect a documented satellite pair or upload two views of the same footprint. Compare dates, optionally exclude invalid cells with a mask, and review vegetation gain and loss, alignment and usable coverage. Water change is inconclusive. |
| **Research Center** | Ask questions about the supported references, inspect quoted evidence, search curated passages or Crossref records, and use private research rooms with invitations and messages. |
| **Analytics & Insights** | Explore prepared scientific summaries or upload a CSV or Parquet file to build charts. Review profiling results, adjust column interpretations, filter cohorts, and export selected data and charts. |

**Students** can explore the catalog, classify transit measurements, compare satellite images and use learning cards and the lunar simulator. The stored role key is `explorer`. **Researchers** also get the Light Curve Lab, full AI Analysis, literature search, analytics and private workspaces. Only room members can read and send private messages. [Role guide](frontend/src/components/common/roleFeatures.js)

The public experience uses astronomical observations, a transit story, cinematic motion and an orbital Exploration Hub. **Voices of the Universe** pairs narration with a transcript and captions. **Light Curve Lab** maps observations to sound with synchronized chart position and explicit gaps for unusable observations. Motion and sound can be controlled independently. [Frontend routes](frontend/src/App.jsx) · [Audio system](frontend/AUDIO_SYSTEM.md) · [Light Curve Lab](frontend/LIGHT_CURVE_LAB.md)

## Chapter II — Behind the Data

We preserve supplied observations and provenance in **Bronze**, validate and standardize domain-specific products in **Silver**, and build **Gold** products around named consumers. Examples include the versioned candidate release, spatial imagery manifests and the research retrieval bundle. The layers describe how artifacts are prepared and consumed, with different completion points for each domain.

![Bronze, Silver and Gold across catalogs, light curves, imagery and papers, with separate Databricks SQL exploration and n8n schedules](docs/assets/readme/data-engineering-pipeline.svg)

| Domain | Source or upstream inventory | Prepared product or serving release |
| --- | --- | --- |
| Kepler and TESS | 9,564 Kepler and 8,148 TESS catalog rows | 7,397 + 6,893 = **14,290** cleaned rows. The **11,457**-row priority release is built from a separate eligibility screen on the original catalogs. |
| Confirmed planets and stellar context | Planet archive exports and mission host-star measurements | **6,425** cleaned planetary records. Mission identifiers and host properties remain part of catalog context. |
| Light curves | **17,594** target signals. The original manifest covers **1,231** stars and Silver lists **1,437** signals. | The [rebuilt Gold release](data/lightcurves/gold-release.md) accepted **1,441 Kepler** and **767 TESS** signals. Of 2,221 processed, 13 failed coverage checks. Six accepted signals are quarantined for split conflicts. [Original sampling audit](data/lightcurves/restoration-audit.md) |
| Near-Earth objects and solar flares | Ten supplied NeoWs rows and ten supplied DONKI rows | NeoWs expands to **34** close-approach rows. DONKI yields **10** processed flare rows. These are bounded samples. |
| Earth observation | **900** DynamicEarthNet pairs and **2,385** original Landsat-SCD pairs | Spatial split, pair and quality manifests support reproduction. Bulk imagery and intermediate training data have separate acquisition instructions. |
| Research and education | **72** Bronze input files and **23** extracted documents | **727** Silver passages, **669** cited Gold passages, **567** retrieval-eligible passages and **1,640** indexed windows. Student materials, tutor cases and simulator packages are separately curated. |

### Scheduled collection with n8n

GitHub Actions starts a temporary runner for each job. The schedules use Cairo time. Actual start times and successful publication depend on the runner and upstream sources.

| Workflow | Scheduled time | What it produces |
| --- | --- | --- |
| [Research papers](.github/workflows/cloud-papers.yml) · [Run history](https://github.com/HassanG04/AI_in_Space/actions/workflows/cloud-papers.yml) | Daily at 02:27 and 14:27 | The [cloud job](automation/cloud-run.sh) restores a private PostgreSQL checkpoint from Azure, runs [n8n collection](automation/workflows/resume.json) for arXiv, NASA NTRS and Crossref, then saves progress. The [job environment](automation/compose.cloud.yaml) includes pgvector. |
| [Kepler and TESS](.github/workflows/cloud-lightcurves.yml) · [Run history](https://github.com/HassanG04/AI_in_Space/actions/workflows/cloud-lightcurves.yml) | Tuesday and Friday at 05:43 | The [workflow](automation/lightcurves/README.md) verifies MAST FITS products, filters and normalizes observations, folds five views, then evaluates a candidate classifier on separate stars. [Batch archives](https://github.com/HassanG04/AI_in_Space/releases/tag/lightcurve-gold-batches) hold processed data, checksums and results separately from the original Gold release. |

**What reaches the site?** The paper job publishes an authenticated [snapshot](AI/rag/paper_snapshot.py) of up to 400 papers. Ask NVIP can use eligible excerpts alongside its curated collection. Snapshots expire after 48 hours. Check `paper_snapshot.current` in [public health](https://ai-in-space.azurewebsites.net/api/health) for freshness. The jobs do not retrain the language model or automatically replace a production classifier.

### Catalog and account data

Catalog views preserve KIC/TIC identities, expose period in days, duration in hours and depth in parts per million, and keep unresolved joins visible. Profile reports track missing observations and define screening rules. Historical cleaned exports contain imputation and error-column simplifications. Inference and the priority rubric use their own documented source and missingness contracts.

The database uses domain tables, three scientific views, a checksum-keyed serving catalog and separate identity and research schemas. The catalog loader validates file identity and relational keys before a transaction, then re-reads the stored release for an exact match. [Data lineage, metric sources and reproducibility](docs/nvip-data-engineering.md)

![Scientific SQL tables, foreign keys and read views](docs/assets/readme/scientific-database-erd.svg)
![Account and workspace relationships with optional MFA and email challenge tables highlighted separately](docs/assets/readme/accounts-research-erd.svg)

## Chapter III — Behind the Intelligence

![Production SVMs, vegetation detection, n8n evidence and RAG, bilingual guidance, priority scoring and development models](docs/assets/readme/ai-nlp-architecture.svg)

| Production system | Evaluation population | Measured result |
| --- | --- | --- |
| Tabular RBF SVM | 2,018 catalog signals | 79.8% accuracy · 81.6% balanced accuracy |
| Visual RBF SVM | 40 phase-folded transit plots | 77.5% accuracy · 78.1% balanced accuracy |
| Vegetation change, registered Sentinel-2 ResNet18 | 20 city pairs | 26.72% localization recall · 20 answered |
| Same vegetation model | 24 Rennes tiles | 18.21% directional F1 across all tiles · 3 answered |

Transit scores are uncalibrated decision margins. The small plot test included two TESS positives and zero TESS negatives. The city and Rennes comparisons were used for model selection, so they cannot establish accuracy in new regions. Withheld pairs count as missed changes in all-pairs scoring. Water stays inconclusive. [Transit manifest](AI/models/manifest.json) · [Vegetation selection and limitations](AI/evaluations/2026-12-06/release-selection.md)

**Ask NVIP** combines lexical retrieval with MiniLM semantic representations, a fitted ranker and a cross-encoder. A pinned FLAN-T5 reader drafts an answer and evidence checks select supported text, return a sourced excerpt or abstain. Citations carry passage IDs, locators, excerpts and rights notices. On the recorded 50-question evaluation, normal retrieval and answer selection produced 17 fully correct, 9 partial, 6 wrong and 5 declined responses among 37 answerable questions. The assistant declined all 13 unsupported questions in that set. The result is specific to this evaluation. **Scientific Literature** searches curated evidence and Crossref publication metadata. Full-text availability follows the original publication and access terms. [RAG architecture and limits](AI/models/research-rag-v1/README.md) · [Evaluation](AI/models/research-rag-v1/evaluation.json) · [Literature integration](frontend/SCIENTIFIC_LITERATURE.md)

**Student learning** combines a card and glossary chatbot with a lunar resource simulator. It calculates quantities for the chosen crew, duration and reference profile and lists unresolved inputs. [Student service](AI/studentchatbot)

### Model experiments

These comparisons use development data. The production table above reports different evaluation sets.

| Question | Measured result | Release decision |
| --- | --- | --- |
| [Can we locate vegetation boundaries better?](AI/evaluations/2026-12-15/vegetation-boundaries.md) | On ten reused cities, the boundary ensemble raised directional F1 from **18.72% to 47.42%** and reduced false flags on stable pixels from **8.90% to 5.88%**. | Keep the registered model until independent regions and serving costs are checked. |
| [Can we detect construction and demolition?](AI/evaluations/2026-12-15/building-full.md) | On screened LEVIR-CD and S2Looking data, the full 512-pixel run found **33.02%** of demolition pixels versus **27.03%** in the pilot. Stable false flags rose from **0.84% to 1.52%**. | Building change remains experimental. |
| [Which transit features help?](AI/evaluations/2026-12-15/development-science.md) | Across star-grouped training folds, shape boosting reached **84.09%** balanced accuracy for Kepler and **83.97%** for TESS. The refitted SVM reached **82.23%** and **75.09%** respectively. The benchmark also tested CNNs and a residual network. | Both missions lost positive recall with boosting. Keep the SVMs pending independent evaluation. |
| [Does Arabic search find better evidence?](AI/evaluations/2026-12-15/diagnosis.md) | Query normalization and nearby text increased supporting excerpts from **7/14 to 11/14** on Arabic development questions. All six unsupported prompts still returned candidates. | The multilingual E5 experiment measures retrieval only. It stays off by default. |

**Deterministic tools** include the research-priority rubric, transit simulation, sonification and dashboard calculations. Priority uses radius, irradiation, transit depth and host brightness to screen follow-up value, with explicit coverage thresholds. Its score does not measure habitability. Scientific Analytics reads prepared, versioned snapshots. Dashboard Builder profiles and analyzes uploaded CSV and Parquet tables in browser workers and produces local exports. [Priority and model contracts](AI/README.md) · [Analytics snapshot](frontend/ANALYTICS_SNAPSHOT.md) · [Dashboard Builder](frontend/DASHBOARD_BUILDER.md)

## Chapter IV — Behind the Platform

### Website and scheduled jobs

The React application and Python API share one Azure App Service origin. Requests for private data pass through session and access checks. The website can answer requests between scheduled n8n runs.

![Website requests through the Python API, n8n paper updates and separate Gold processing, with Databricks SQL used for exploration](docs/assets/readme/NVIP%20End-to-End%20System%20Architecture.png)

### Account security

- **Browser and API.** [Request controls](AI/security.py) restrict scripts, deny framing, check the origin of writes and rate-limit sensitive requests. The browser uses a secure, HttpOnly session cookie.
- **Accounts and rooms.** SQL procedures validate sessions and workspace membership. Invitations expire after one use or their time limit. [Account deletion](AI/sql/delete_account.sql) requires reauthentication. [Workspace setup](docs/setup/research-communication.md)
- **Rollout status, 18 December 2026.** [Email verification, password recovery and TOTP MFA](docs/security-rollout.md) have an [optional SQL migration](AI/sql/account_security.sql). These features are disabled on the public site. New Researcher sign-ups are paused. Existing accounts can sign in. [Current capabilities](https://ai-in-space.azurewebsites.net/api/pilot/capabilities)

<details>
<summary>View the application services and security controls</summary>

![Browser, Python service, Azure SQL, security controls, AI services, n8n and Databricks SQL catalog analysis](docs/assets/readme/system-architecture.svg)

</details>

| Layer | Implemented stack |
| --- | --- |
| Web application | React, React Router, Vite, CSS, Lucide, Plotly, Papa Parse and Web Workers |
| Acquisition and preparation | Python, pandas, NumPy, PyArrow, Jupyter, CSV, Parquet, JSON and JSONL |
| Catalog exploration | Databricks SQL for the team’s Kepler and TESS analysis outside the web API |
| Scheduled automation | n8n on GitHub Actions, PostgreSQL with pgvector for paper processing, GitHub Releases for Gold batches |
| Intelligence | scikit-learn, NumPy SVM inference, PyTorch experiments, ONNX Runtime, MiniLM, cross-encoder reranking and FLAN-T5 |
| Security | Content Security Policy, origin checks, rate limits, password hashing, session cookies and SQL access controls |
| Backend | Python standard-library `ThreadingHTTPServer` and JSON or multipart HTTP |
| Persistence and hosting | Azure SQL, T-SQL, pyodbc and ODBC Driver 18, Azure App Service managed identity |
| Interaction and verification | Web Audio, local accessibility preferences, responsive layouts, ESLint, Node tests, Python unittest, Playwright and axe |
| CI/CD | GitHub Actions for repository checks, packaging, Azure deployment and smoke tests |

The [deployment workflow](.github/workflows/deploy-exoplanet-demo.yml) packages the app and model assets, deploys to Azure and checks the published revision. Public health, a database read and an authenticated journey test different parts of the system.

<details>
<summary>What runs in the browser?</summary>

The browser handles CSV profiling and chart exports, transit simulation, audio playback and sonification. The server handles account sessions, private research data and scientific model requests. This boundary lets Dashboard Builder analyze local uploads without sending the CSV to the API.

</details>

## Chapter V — Engineering Reference

| Directory | Responsibility |
| --- | --- |
| [data/](data/README.md) · [notebooks/](notebooks) | Domain datasets, manifests, notebooks and scientific preparation |
| [scripts/](scripts) · [src/](src) | Acquisition, validation, experiments and reusable data/imagery code |
| [Database/](Database) · [AI/sql/](AI/sql) | Scientific and account schema, views and stored procedures |
| [AI/](AI/README.md) · [models/](models) | HTTP backend and live artifacts under AI/models, plus historical benchmark sources under models |
| [automation/](automation/README.md) · [n8n graphs](automation/workflows) | Research feed, local setup and [photometry workflow](automation/lightcurves/workflow.json) |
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

Use the repository data validators, model manifests, local frontend tests and fixture browser suites for their respective checks. Automated accessibility tests complement keyboard, contrast and reduced-motion review. They do not establish full WCAG conformance. Independent geographic tests, new stars and broader bilingual evidence reviews remain open. [Release verification](frontend/RELEASE_VERIFICATION.md) · [Testing](frontend/TESTING.md) · [Visual asset inventory](docs/assets/readme/README.md)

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
