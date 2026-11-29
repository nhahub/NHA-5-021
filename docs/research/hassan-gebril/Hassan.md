# Hassan Gebril — Imagery, Comparison, Change Detection and Annotations

**Owner:** Hassan Mohammed Mohammed Gebril  
**Branch:** `hassan-gebril`  
**Features:** F3 — Visual Intelligence Explorer & Image Comparison; F4 — AI Change Detection; F5 — Image Annotations  
**Status:** F3–F5 local prototype prepared for integration. Scientific acceptance, shared authentication and actual teammate-consumer integration remain pending. The owner authorized publication and merging on 23 October 2026.

**Source gate:** 22 October 2026 (hardened prototype; acceptance pending).

This owner plan was reconstructed on 15 October 2026 from the original
[features 3–5](../../references/Nasa%20Features.md), the
[proposal](../../references/NASA%20Visual%20Intelligence%20Platform%20Proposal.pdf)
(pp. 3, 5–7, 10–11), and [pipeline.md](../../pipeline.md). It does not replace an
approved issue or claim that proposed infrastructure already exists.

## Active imagery work — 19 November 2026

The [28 November water-change experiment](water-change-benchmark.md) evaluates
the water false alarms reported in the website and documents the three-model selector.

**25 November 2026 model update.** The [paired model comparison](paired-model-comparison.md)
documents the three candidates and site-facing evaluation. The [model and integration guide](../../../models/paired-land-cover-v1/README.md)
provide the released weights, a CPU backend adapter, and the frontend overlay contract.

**Layer/status update — 20 November 2026:** source collection and Silver preparation
support ongoing training; curated pairs/masks and measured baselines are
experimental Gold outputs under the project contract. Saved model weights exist
locally, but quality acceptance, independent Delta labels and website prediction
integration remain pending. See [imagery data readiness](imagery-data-readiness-2026-11-20.md).

The owner clarified the required model behavior: compare one area across years,
highlight water/vegetation gains and losses, and generate descriptions from those
changes. Three browse images did not complete the training-data requirement.
The [new source and preparation report](imagery-training-data-2026-11-19.md)
documents the full Landsat-SCD collection, original/augmented separation, label
semantics, provisional tile-group splits, initial pixel-model experiment and
separate calibrated 2018/2026 Nile Delta windows. Actual completion and results
are recorded in the generated catalogues and experiment metrics described there.
Code, catalogues and experiment evidence are published on `hassan-gebril`.
Bulk training imagery and intermediate checkpoints stay local. The release linked above
contains the selected model for website integration and its measured benchmark accuracy.

Completed locally: verified 4.4 GB source archive, 2,385 original labelled pairs
(333 distinct observation patches), 6,083 augmented copies excluded, and four
2018/2026 Nile Delta pairs with calibrated source bands and quality flags.
An initial Random Forest was fitted on 1,212 pairs and evaluated on sampled pixels
from 567 validation pairs. Change precision is 40.33%, change IoU is 38.49%, and
mean IoU across ten transition classes is 11.71%. These weak results do not meet
scientific acceptance. The 606-pair test split remains unevaluated.
The [follow-up spatial experiment](imagery-spatial-experiment-2026-11-19.md)
supersedes the original split: feature matching found 137-pixel overlaps between
training and reserved test tiles. The v2 index excludes groups 20–22, leaving
606 training, 567 validation, 606 reserved test and 606 excluded pairs. Original
files and experiment results remain preserved. The historical model cannot be
scored on the test set as an unseen evaluation.

The matched forest comparison gives 73.21% change precision, 43.70% recall and
13.54% mean class IoU with neighbourhood features, a modest gain over its pixel
control. A 1,440-update small U-Net run is now complete on the corrected split:
16.57% mean class IoU on matching sampled pixels, and 16.68% across all valid
validation pixels. Full-validation change precision/recall are 61.55%/61.72%.
Water-transition IoUs remain below 1%; this checkpoint is not ready for research
conclusions. The reserved test set remains unscored.
The Delta reference packet contains 64 paired review tiles and 128 blank,
georeferenced label templates; zero independently reviewed reference tasks are
available yet. Reliable researcher-facing claims remain pending.
The initial Delta GeoTIFF writer's uint8 truncation defect was also corrected:
all eight windows were recollected as uint16 and verified against native source
arrays. Faulty files are quarantined; the reference packet uses corrected sources.

The [additional dataset investigation](imagery-dataset-shortlist-2026-11-19.md)
recommends DynamicEarthNet for broader geographic coverage and infrared input,
with SECOND as a complementary labelled benchmark. Verified archive metadata
and a pinned TERRA-CD inventory are recorded in the candidate catalogue. Three
TERRA-CD pairs and their labels were inspected locally; the sampled images are
uint8 RGB without geographic coordinates, and the published split shares city
groups. These samples have not been accepted for training. No new complete
dataset download or new model result is claimed by this investigation.

The subsequent [DynamicEarthNet preparation](dynamic-earthnet-preparation-2026-11-19.md)
has collected the 7.09 GB compressed source release, verified every archive
member and prepared 1,800 monthly observations into 900 annual pairs. Complete
source locations define the 660/120/120 train/validation/test pairs. All derived
masks were recomputed against the source labels, and the sampled image audit
found no confirmed cross-split overlap. Registration was supported for 168 of
225 sampled pairs; 57 remain unverified by feature matching. These results
support a benchmark experiment, not researcher-facing scientific acceptance.
The first four-band baseline completed 480 updates and scored 11.98% mean IoU
across vegetation/water gain and loss on fixed validation crops. Water-gain
precision is 4.34%, so this model is not suitable for researcher conclusions.
The 120 test pairs remain unscored. Retrieval, preparation, audits, numerical
results and the source-attributed review preview are published on `hassan-gebril`;
bulk imagery, model weights and assistant instructions remain local.

## Historical progress — 23 October 2026

**Data organization update — 25 October 2026:** the three original browse images
and their source responses are now shared in
[data/Imagery_Data](../../../data/Imagery_Data/README.md), with original hashes preserved.
Download, validation, viewer and local-database paths follow that layout.
Next: scientific source acceptance/calibrated data and shared consumer contracts;
the exploratory prototype's existing limits remain. See the
[team collection audit](../team-data-audit-2026-10-25.md).

Work on `hassan-gebril` under [HG-01](../../issues/HG-01-imagery-sources.md).
The [current integration report](progress-2026-10-23.md)
records the current evidence and remaining work. The [22 October audit](progress-2026-10-22.md)
is retained as a historical snapshot; several of its implementation defects have since been fixed.

1. **Three Independent Persistence Workflows Verified (`check_workflows.cjs` - 3 of 3 PASS)**:
   - **Empty Server Authoritative Sync**: `checkBackendSync()` correctly distinguishes an empty database (`annotations: []`) from network failure, authoritatively replacing stale local client records.
   - **Batch Import Transaction & Rejection Handling**: `handleImportFile()` validates schema, envelopes, and duplicates atomically, awaiting backend write verification before updating local state. Rejections leave durable and client state untouched.
   - **Create Retry Idempotency**: `saveModalAnnotation()` operates on draft shallow copies without destructively mutating `_isNew` or incrementing version on failed attempts, preserving create identity across retries.

2. **Durable Persistence & Role-Based Access Control (`persistence.py`, `service.py`)**:
   - Atomic optimistic concurrency via SQLite conditional update (`UPDATE ... WHERE annotation_id = ? AND version = ? AND is_deleted = 0`), eliminating multi-client write races.
   - Implemented review comments (`add_comment`, `get_comments`, `POST/GET /api/v1/annotations/{id}/comments`) and audit history endpoints (`GET /api/v1/annotations/{id}/history`).
   - Implemented atomic batch transaction endpoint (`POST /api/v1/annotations/batch`) committing all annotations in a single SQLite transaction or rolling back completely.
   - Local session endpoint (`GET /api/v1/auth/session`) exposes demo actor roles and permissions. Caller-supplied headers select the actor; this is not verified user authentication or per-image authorization. Requests without an actor default to read-only `guest`.
   - Preserved truthful reference sample authorship (`prototype-seed` / `seed_example`) without requiring user impersonation.

3. **F4 Exploratory Difference Baseline & Saved Analysis Artifacts**:
   - Persistent 8-bit difference score maps and binary exclusion masks are saved to disk (`output/hassan-imagery/review/analysis/`) as PNGs with stable analysis identity JSON records, SHA-256 checksums, and parameters.
   - Candidate promotion in `viewer.js` preserves parent candidate IDs and analysis method provenance in `evidence_links`.
   - Implemented official calibrated surface reflectance module (`nvip_imagery.calibration`) with Landsat Collection 2 & HLS v2.0 physical scaling formulas, Fmask & QA_PIXEL bit decoders, and calibrated NDVI/NDWI spectral indices.

4. **Multi-Owner Integration & Consumer Adapter (`adapter.py`)**:
   - Implemented bidirectional adapter (`to_workspace_item`, `from_workspace_item`) tested against a local proposed payload. Shahd's running application has not accepted or consumed it.

**Verification & Local Test Suite**:
- 107 non-browser tests and five Edge browser checks passed on the reviewed tree. Browser execution requires Edge and a generated review page; missing prerequisites are reported as skips.
- The browser checks exercise the generated viewer in file mode, not a complete browser-to-HTTP-to-database workflow.
- Two JavaScript regression tests cover atomic batch submission and preservation of server versions during imports.
- Documentation integrity validated (`scripts/validate_docs.py` PASS).
- Clean whitespace patch verification (`git diff --check` PASS).

**External Dependencies (Pending External Authority)**:
- Live retrieval of Level-2 calibrated HLS/Landsat granules requires external NASA Earthdata / USGS M2M user account credentials.
- Multi-owner contract sign-off with teammates (Shahd, Fares Hesham).
- Publication and merging are authorized; scientific and production-readiness acceptance remain separate.

## Mission and dependencies

Deliver a traceable image journey: select real observations of the same area or
target at different capture times, establish compatibility, compare them,
highlight possible changes, and save annotations without modifying source bytes.
Fares Hesham supplies shared metadata/profile conventions; Shahd consumes image,
comparison and annotation outputs in the accessible workspace and assistant.

## H1 — Source feasibility and bounded retrieval

Select an official NASA image source and test at least three representative
records, including a pair of the same footprint or astronomical target at
different observation times. A landing page or two visually similar images is
not proof of a usable pair.

Record source IDs, working URLs, capture and retrieval times, mission, instrument,
target/footprint, CRS where relevant, processing level, format, dimensions, byte
size, checksum, access terms and original metadata. Mark unavailable values as
unknown. Test failed access, corrupt downloads and missing fields. Bound requests
and storage before downloading. Preserve source headers and immutable originals.

Output: `docs/research/hassan-gebril/imagery-source.md`, based on the
[source investigation template](../../templates/source-investigation.md), with
retrieval instructions, a data dictionary and explicit suitability decision.

## H2 — Metadata, quality and pair validation

Map verified records to the shared source asset schema without silently renaming
fields. Validate body/target, spatial overlap, capture dates, projection,
resolution, processing compatibility and registration feasibility. Document
illumination, clouds, seasons and instrument differences as possible confounders.
Reject incompatible pairs with reasons; preserve every transformation and parent
asset ID. Freeze proposed payloads with Fares Hesham and Shahd through review.

## H3 — Visual comparison (F3)

Use the established application stack when it exists. Provide searchable image
metadata, zoom/pan, synchronized side-by-side, swipe and opacity overlay modes.
Show original observation times, source links, scale and registration status.
Warn when comparison is unavailable or images are unregistered. Do not build a
new stack simply to demonstrate this feature.

## H4 — Change baseline (F4)

Start with a reproducible, versioned CV baseline on validated image pairs;
OpenCV/SSIM is a candidate implementation, not an approved trained AI model.
Record alignment diagnostics, change mask/regions, method parameters and failure
conditions. Inspect a review set and report appropriate region/pixel metrics
only when reference evidence exists. Label results as possible changes requiring
review; distinguish physical change from registration or acquisition artifacts.

## H5 — Persistent annotations (F5)

Store rectangle/polygon geometry in a declared image coordinate frame with
image/pair ID, label, note, author/session identifier, timestamps, version and
evidence links. Provide create/read/update/delete and reload. Verify annotations
stay aligned under zoom/pan and resizing. Define access rules before sharing;
collaborative sharing is deferred until real authentication and authorization are implemented.
Comments and history currently have local API/store support; a shared comments UI remains pending.

## H6 — Integration, demonstration and review

Connect accepted outputs to the shared API/storage contract and Shahd's consumer
flows. Supply a reproducible demo, actual source identifiers, transformation
versions, test results and [handoff](../README.md). No source, infrastructure, model
performance or deployed UI may be described as complete without evidence.

## Acceptance criteria and tests

| Milestone | Verified local evidence | Remaining acceptance work | Status |
|---|---|---|---|
| H1 — Source feasibility | Three real browse images, provenance manifest and unchanged original hashes | Live Level-2 calibrated download requires Earthdata credentials | Browse prototype evidence verified; calibrated proposal specified |
| H2 — Metadata and pairing | Grid checks and registration diagnostics; June pair has four supported patches out of six | Enforce quality/registration decisions and obtain shared-schema acceptance | Diagnostics implemented; acceptance pending |
| H3 / F3 — Comparison | Four comparison modes, pan/zoom, coordinate keyboard input, metadata search, responsive narrow-screen fit | End-to-end user evaluation with peer reviewers | Complete locally; review pending |
| H4 / F4 — Change baseline | Exploratory difference metrics, saved score maps/masks, calibration formulas/bitmask decoders | Actual calibrated pair, reference labels and measured performance | Exploratory prototype; science pending |
| H5 / F5 — Annotations | Durable SQLite store, optimistic concurrency, comments/history API and atomic import | Real authentication, per-image access, comments UI and peer acceptance | Local prototype |
| H6 — Integration | Callable REST service and local bidirectional adapter tests | Actual teammate-consumer integration and complete HTTP browser journey | Integration pending |

- [x] Three original browse-image checksums verified locally.
- [x] Local source and pair diagnostic evidence retained with limitations.
- [x] Non-browser tests (107) and local Edge browser checks (5) verified; see current report for execution conditions.
- [x] Three persistence defects resolved and verified via independent `check_workflows.cjs`.
- [x] Saved analysis artifacts (score maps, exclusion masks, metadata JSON) generated and verified.
- [x] Reusable consumer adapter (`adapter.py`) implemented and tested against a proposed workspace payload.
- [x] Calibrated source formulas and bitmask decoders (`calibration.py`) implemented and tested.
- [ ] Scientific metadata, quality handling and source suitability accepted by peer team.
- [ ] Actual consumers accept the interfaces and integration.
- [x] Implementation publication and merge authorized by the user/owner on 23 October 2026.

The five browser tests require a local generated review page and Microsoft Edge.
Linux CI reports them as skipped. Test counts do not establish scientific accuracy.
Documentation validation checks structure and links only.

Use [github.md](../../github.md) for repository policy and current protection limitations.

## 20 November 2026: imagery input preparation

Moved imagery to `data/Imagery_Data/bronze/raw/`, `silver/processed/`, and
`gold/catalogs/`. See [ADR 002](../../adr/002-imagery-medallion-layout.md) for
strict RGB/RGB-NIR/reflectance profiles, QA handling and immutable catalogue
lineage. Further benchmark training requires `--allow-unverified-quality`.
Application-domain reference labels and model acceptance remain pending.
No new training or website model release was performed in this update.
