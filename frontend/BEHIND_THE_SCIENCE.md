# Behind the Science

The exhibition lives on the existing public `/methodology` route. Its overview leads to five named sections with focusable fragment targets. The existing shared navigation and workspace guards determine access to linked scientific tools. A Researcher preview exposes extra implementation references and reproduction commands. Both preview roles and public visitors receive the same status and scientific counts.

## Architecture evidence

| Area | Repository evidence | What the workspace asserts |
| --- | --- | --- |
| Repository analytics | `frontend/scripts/generate-analytics-snapshot.mjs`, `frontend/ANALYTICS_SNAPSHOT.md`, schema-2 snapshot | Reviewed catalogs and metadata become offline aggregates that the browser reads. |
| Scientific requests | `AI/app.py`, `AI/inference.py`, `AI/transit.py`, the exoplanet and satellite manifest files | Python catalog, metadata, classification and rubric routes exist. Satellite uploads require enabled serving and loaded models. Live hosting was outside the verification. |
| Local user analytics | Builder worker, [Builder contract](DASHBOARD_BUILDER.md), Playwright privacy coverage | User CSV processing and exports stay in the browser in the exercised flow. |
| Access and deployment | `AuthProvider.jsx`, `RequireAccess.jsx`, the demo deployment and Azure connection workflows | Preview roles are in memory. Azure demo deployment is configured. Persistent identity, managed database connectivity and pipeline execution are unverified. |
| Research corpus and interfaces | `data/AI_Data/source_manifest.json`, `data/AI_Data/processed/knowledge.jsonl`, the assistant and literature boundaries | The 711-record corpus and evidence UI exist. Current interfaces have no verified retrieval or answer service. |

Status labels record evidence levels. **Repository verified** identifies inspected artifacts or frontend behavior. **Implemented · live unverified** identifies service code or deployment configuration. **Conditional or unavailable** identifies a gated runtime or missing service connection. **Planned or incomplete** identifies an unfinished serving product or a roadmap capability. A deployment configuration or health probe in source does not establish hosted operation.

## Pipeline and catalog contracts

The architecture node and flow descriptions and the domain stage inventories are in `src/pages/exploration/methodology/systems.js`. The three arrow sequences describe supported repository, application service, and browser-local paths. Secondary nodes explain deployment, access, storage, and research boundaries outside those sequences. Ordered lists and a full text disclosure convey the diagram without its arrows.

Each pipeline stage is a tuple of name, evidence status, output title, and description. Give each domain only stages supported by its artifacts. The imagery medallion contract is documented in `docs/adr/002-imagery-medallion-layout.md`. For light curves, the Task 09 PyArrow spot check reconfirmed 17,594 source target signals, 1,000 planned stars, 1,231 readable acquisitions, 1,437 Silver records, 87 failures, 27 later readable outcomes and 60 `no_data` outcomes. The local Gold directory contained zero files and no Gold product was tracked. The counts describe separate entities. Metadata reconciliation does not establish photometric validity or a retrieval service.

`evidence.js` derives inventory counts, provenance and field labels directly from the schema-2 snapshot. The curated corpus count is independently checked against the local JSONL in the unit suite. Only repository-relative references and approved public metadata are rendered. Raw scientific sources, the corpus text, model weights and backend deployment configuration are outside the workspace bundle. The credited `wasp-39b-transits.webp` asset is the existing Webb graphic for an observational illustration, with its original ESA/Webb credit linked.

## Methodology and scientific integrity

`MethodologyMethods.jsx` reads the same benchmark and priority fields as Scientific Analytics. Historical and current releases have distinct rows. The page summarizes model inputs, decision scores, rubric coverage, and preprocessing limits. The scientific integrity panels cover source and generation dates, screening versus invalidity, cohorts, correlation, predictive limits and local processing. The [snapshot reference](ANALYTICS_SNAPSHOT.md) supplies the detailed evidence contract.

## Maintenance and reuse

When a team release changes, review the actual source files and independently establish any new deployment or inference status. Regenerate the analytics snapshot for scientific evidence changes. Update the corresponding node, relationship or pipeline stage with its supporting repository reference. Keep the three data paths separate. Update browser tests and axe states when interactions or status semantics change.

Curated Azure SQL analytical views are the proposed light-curve Gold serving layer. Their implementation and frontend connectivity remain unverified. See the [release integration guide](RELEASE_VERIFICATION.md).

The flow lists, evidence legend, stage descriptions, and source inventory are reusable in the final README and presentation. The graphic adds no animation or dependency. It uses native controls, named detail regions, and text alternatives. Remaining manual checks include screen reader announcement behavior and zoom. No live Azure, database, NLP, Power BI, or photometry verification is represented by this workspace.

From `frontend/`, run `npm.cmd run test:e2e -- methodology.spec.js` for focused behavior coverage or `npm.cmd run test:a11y` for the baseline.
