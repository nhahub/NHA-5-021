# NASA Visual Intelligence Platform (NVIP)

> **From Raw NASA Data to Research Intelligence**  
> A proposed cloud-native, reproducible research platform for exploring NASA imagery, investigating exoplanet candidates, and learning from scientific datasets.

![Status](https://img.shields.io/badge/status-planning%20%26%20source%20validation-2563eb) ![Project](https://img.shields.io/badge/project-academic%20MVP-64748b) ![Features](https://img.shields.io/badge/features-13-0f766e) ![Data](https://img.shields.io/badge/data-NASA%20%2F%20MAST-475569)

**Project status (25 October 2026):** initial samples collected across the team and
organized under [data/](data/README.md). Read the [collection audit](docs/research/team-data-audit-2026-10-25.md)
for verified files and remaining source/science gaps. Hassan's
imagery comparison, exploratory difference and annotation prototype has executable
code and tests; see the [integration review](docs/research/hassan-gebril/progress-2026-10-23.md).
Scientific performance, actual shared-consumer integration and Azure deployment remain
unverified. The proposed architecture and timelines below are design targets.

The imagery team's [model and website integration guide](models/rgb-change-v2/README.md)
documents three selectable CPU models for aligned RGB dates. The
[comparison report](docs/research/hassan-gebril/water-change-benchmark.md) measures
vegetation change, water-change precision and recall, and false alarms on dry ground.

**Repository:** [HassanG04/AI_in_Space](https://github.com/HassanG04/AI_in_Space).
The repository has six branches, documentation checks and automatic owner-branch
synchronization. See [current repository status](docs/setup/branch-sync.md) and
the [original setup audit](docs/setup/repository-readiness.md).
The [data index](data/README.md) links `AI_Data`, `Exoplanet_Data`,
`lightcurves`, `Imagery_Data`, `General_Data` and supplied references.
Catalog variants are preserved separately. Actual files establish initial
collection; they do not establish source acceptance, model quality or deployment.

## Why NVIP?

NASA science data is spread across imagery archives, mission catalogs, and telescope observations, with different identifiers, formats, metadata and processing needs. NVIP aims to make selected data discoverable, comparable, traceable, and explainable in one workflow. It has **two main research experiences** supported by a **shared lakehouse and ML infrastructure**.

| Visual Intelligence Explorer | Exoplanet Candidate Explorer |
|---|---|
| Browse NASA observations by mission, instrument, location and date. | Explore Kepler/TESS planet candidates and host-star metadata. |
| Zoom, pan, compare images across time, and annotate regions. | Visualize light curves and evaluate planet-like transit signals. |
| Use computer vision to flag *possible* changes for review. | Show **candidate confidence** separately from **research priority**, with evidence and limitations. |

For learners and research teams, the concept also includes dataset preparation, a source-grounded assistant, guided education, collaborative workspaces, exports, accessibility, and a lunar mission simulation.

## System at a glance

```mermaid
flowchart LR
    A[Selected NASA / MAST sources] --> B[Azure Data Factory ingestion]
    B --> C[(ADLS Gen2 Bronze: raw + provenance)]
    C --> D[Databricks / PySpark validation & preparation]
    D --> E[(ADLS Gen2 Silver: standardized)]
    E --> F[Feature engineering + metadata catalog]
    F --> G[(ADLS Gen2 Gold / Delta: analysis-ready)]
    G --> H[MLflow-tracked CV / exoplanet models]
    G --> I[SQL / Synapse analytical serving]
    H --> I
    I --> J[Unified NVIP web app / API]
    I --> K[Power BI dashboards]
    J --> L[Visual Explorer]
    J --> M[Candidate Explorer]
    J --> N[Student & research tools]
```

This is the **target** Azure architecture described in the proposal, not a claim that infrastructure has been provisioned. See [pipeline.md](docs/pipeline.md) for the local-first validation path, contracts and testing gates.

## The 13 features and owners

The **13 feature IDs** below come from the team's detailed feature notes. The proposal uses a different, higher-level numbering system for its two primary modules; these IDs are the canonical IDs for implementation planning.

| # | Feature | Owner | MVP treatment |
|---|---|---|---|
| 1 | Data Discovery & Profiling | **Fares Hesham** | Core |
| 2 | Automatic Data Preparation & Visualization | **Fares Hesham** | Core, controlled datasets |
| 3 | Visual Intelligence Explorer & Image Comparison | **Hassan Gebril** | Core |
| 4 | AI Change Detection | **Hassan Gebril** | Baseline + review disclaimer |
| 5 | Image Annotations | **Hassan Gebril** | Core |
| 6 | Exoplanet Candidate Explorer | **Fares Ahmed** | Core |
| 7 | Light Curve Analysis & Candidate Confidence | **Zeina Emad** | Core, measured baseline |
| 8 | Research Priority Scoring | **Fares Ahmed** | Core, transparent prototype |
| 9 | AI Research Assistant | **Shahd Usama** | Limited, grounded prototype |
| 10 | Student Experience + Lunar Mission Simulator | **Shahd Usama** | Guided learning first; simulator stretch |
| 11 | Research Workspace | **Shahd Usama** | Basic save/reopen first |
| 12 | Reports & Export | **Shahd Usama** | Basic CSV/JSON/PDF design; advanced later |
| 13 | Accessibility | **Shahd Usama** | Baseline requirement from day one |

**Owner instructions:** [FaresAhmed.md](docs/research/fares-ahmed/FaresAhmed.md) · [Fareshesham.md](docs/research/fares-hesham/Fareshesham.md) · [Hassan.md](docs/research/hassan-gebril/Hassan.md) · [Zeina.md](docs/research/zeina-emad/Zeina.md) · [Shahd.md](docs/research/shahd-usama/Shahd.md)

## Team and branch ownership

| Engineer | Git branch | Focus |
|---|---|---|
| Fares Ahmed | `fares-ahmed` | Exoplanet candidate metadata, ranking |
| Fares Hesham | `fares-hesham` | General NASA datasets, profiling, preparation |
| Hassan Gebril | `hassan-gebril` | Imagery sources, comparison, changes, annotations |
| Shahd Usama | `shahd-usama` | AI knowledge, student UX, workspace, exports, accessibility |
| Zeina Emad | `zeina-emad` | Kepler/TESS light curves, labels, confidence model |

There are **five engineer branches plus `main`** (six branches total). Engineers
work on their assigned branches and open pull requests. Main updates require the
repository administrator's authorization. **No branch is protected as of
21 October 2026:** GitHub reports that this private repository needs a supported
plan to enable protection. See [the audit and sync behavior](docs/setup/branch-sync.md)
and [the intended access policy](docs/github.md).

## MVP demonstration paths

**Visual path:** choose a trusted NASA image source → load two images of the *same area* at different dates → validate and align → compare → highlight possible changes → annotate and save with source/model provenance.

**Exoplanet path:** ingest a small Kepler/TESS sample and catalog labels → standardize light curves → train/evaluate an honest baseline → show candidate confidence (only as a probability if calibrated) → compute a **separate** explainable research-priority score → display limitations and next steps.

Both paths must reuse the core source registry, provenance model, Bronze/Silver/Gold conventions, quality checks, and serving interface. **A candidate is not a confirmed planet; a priority score is not proof of habitability.**

## Getting started (engineers)

**Organized layout (20 November 2026):** project plans live in `docs/`, owner
plans and research in `docs/research/<branch>/`, notebooks in `notebooks/`,
dependency files in `requirements/`, and profiling commands in
`scripts/profiling/`. Data remains grouped by domain under `data/`.
Populated notebooks locate the repository when started from a nested notebook
folder or the checkout root; collection notebooks still make live requests.
The empty light-curve silver/gold notebooks are placeholders.

For the current imagery layer mapping and model gates, read
[imagery data readiness](docs/research/hassan-gebril/imagery-data-readiness-2026-11-20.md).
Validated benchmark inputs and experimental gold outputs exist; baseline
weights are local and are not an accepted website prediction service.

1. Read [the proposal](docs/references/NASA%20Visual%20Intelligence%20Platform%20Proposal.pdf) and [the detailed feature notes](docs/references/Nasa%20Features.md), then your assigned `.md` file.
2. Read [roadmap.md](docs/roadmap.md), [pipeline.md](docs/pipeline.md), and [github.md](docs/github.md).
3. Confirm your assigned branch and repository access with the administrator;
   review the protection limitation above.
4. Clone the initialized repository, then check out your assigned branch:

   ```bash
   git clone https://github.com/HassanG04/AI_in_Space.git
   cd AI_in_Space
   git fetch origin
   git switch --track origin/<YOUR_ASSIGNED_BRANCH>
   ```

5. Create a source investigation record from [the research template](docs/templates/source-investigation.md) and put it under `docs/research/<your-branch>/`. Validate real sample downloads and metadata rather than relying on a landing-page link.
6. Commit evidence, tests and documentation to your own branch; open a **draft pull request** to `main` when ready for technical feedback.

Verify the shared data first with Python 3.12:

```text
python -m pip install -r requirements/requirements-data.txt -r requirements/requirements-imagery.txt
python scripts/validate_project_data.py
python scripts/validate_shahd_ai_data.py --data data/AI_Data
```

The local imagery prototype can then be reproduced:

```text
python -m pip install -r requirements/requirements-imagery.txt
python scripts/download_hassan_imagery.py
python scripts/validate_hassan_pairs.py
python scripts/serve_hassan_imagery.py --port 8000
```

Open `http://127.0.0.1:8000/`. The bounded downloader retrieves three NASA browse
images and source metadata; the validator checks immutable originals and generates
the viewer and exploratory maps. See the [source investigation](docs/research/hassan-gebril/imagery-source.md)
for limits and the [pair report](docs/research/hassan-gebril/pair-validation.md) for interpretation.
The loopback server uses caller-supplied demo identities and is intended for local use.
Scientific validation and shared authentication remain pending.

Run `python -m unittest discover -s tests -v`, `node --test tests/test_imagery_client.cjs`
and `python scripts/validate_docs.py` for the available checks. Five Edge checks require
Microsoft Edge and the generated viewer; other environments report those checks as skipped.

## Proposed delivery checkpoints

| Checkpoint | Proposed deadline | Evidence |
|---|---|---|
| All members review proposal and 13 features | **16 Oct 2026** | Questions, understanding and agreed split |
| Source and schema feasibility gate | **22 Oct 2026** | Tested sample + metadata + source investigation for every lane |
| End-to-end controlled-data MVP | **3 Dec 2026** | Reproducible visual + candidate demos |
| Demo, documentation, review and freeze | **24 Dec 2026** | Admin-accepted PRs, provenance, tests and presentation |

Dates are **planning proposals** beginning 16 Oct 2026; the admin should confirm the team's availability, data access and Azure budget before freezing dates. The full week-by-week plan is in [roadmap.md](docs/roadmap.md).

## Collaboration with Codex and Antigravity

Assistants work within the human's authorized scope. Keep work on the assigned
branch, serialize writes to a checkout, and record changes, evidence, tests and
open decisions in a [handoff](docs/research/README.md). Repository documents describe
project plans; they do not grant account permissions. See [github.md](docs/github.md).

## Docs index

- [pipeline.md](docs/pipeline.md) — ingestion, lakehouse, metadata, ML, QA, contracts, dependencies.
- [roadmap.md](docs/roadmap.md) — phases, milestone dates, critical dependencies, release criteria.
- [github.md](docs/github.md) — repo setup, five branches, security, PR and admin-only merge policy.
- [research template](docs/templates/source-investigation.md) — mandatory dataset suitability report.
- [source references](docs/references) — user-provided academic proposal and 13-feature specification.
- [repository setup report](docs/setup/repository-readiness.md) — verified Git state, bootstrap scope and admin handoff.
- [first research issue drafts](docs/issues/README.md) — five owner-scoped source-feasibility tasks, not yet published.
- [branch synchronization and protection status](docs/setup/branch-sync.md) — automatic updates from main, conflict handling and verified protection limits.
- [Hassan's starting point](docs/research/hassan-gebril/imagery-source.md) — HG-01 preparation, retrieval limits and evidence still needed.

## Scientific integrity and project scope

- Preserve observation date, coordinates/target, mission, instrument, licensing/access constraints, source URL, processing level and derived-data lineage wherever available.
- Disclose missing metadata, class imbalance, model uncertainty, image registration limitations and simulator assumptions.
- Do not present an ML score as a physical fact or claim NASA endorsement, real-time access or validated performance without evidence.
- No credentials, raw multi-GB assets or proprietary/restricted datasets in Git; reference them by manifest and reproducible download instructions instead.

**Source basis:** *NASA Visual Intelligence Platform Proposal*, especially pp. 2–11 (architecture, MVP, milestones and risks), and *Nasa Features.md* (features 1–13 and sample UX). This README is a delivery plan derived from those documents; branch names, weekly dates and agent roles are **implementation recommendations**.
