# SH-01 — Knowledge, student guidance and lunar resource sources

**Status: UNDER REVIEW — data collected and integrity checked; human content acceptance pending.**

Owner / branch: Shahd Usama / `shahd-usama`. Features: 9-13.
Collection and review date: 25 October 2026.
Downloaded branch snapshot: `ea51517c20ee3a664011cadfb987891839de8e9b`.

## 1. Sources and authority

Twenty-three actual references were downloaded: NASA science/mission/imagery and
life-support material, the 2022 Life Support Baseline Values and Assumptions
Document (BVAD), a 2023 water-consumption technical brief, four W3C accessibility
guides and two rights-reference pages. Twenty-one documents contribute reference
passages; the rights-only references are excluded from the answer corpus.

The full candidate list is [scripts/shahd_ai_sources.json](../../../scripts/shahd_ai_sources.json).
Key authorities include:

- [NASA transit explanation](https://science.nasa.gov/exoplanets/whats-a-transit/),
  [Kepler](https://science.nasa.gov/mission/kepler/), [TESS](https://science.nasa.gov/mission/tess/)
  and the [habitable zone](https://science.nasa.gov/exoplanets/habitable-zone/).
- [NASA satellite-image interpretation](https://science.nasa.gov/earth/earth-observatory/how-to-interpret-a-satellite-image/).
- [NASA Moon facts](https://science.nasa.gov/moon/facts/) and
  [lunar weather/environment](https://science.nasa.gov/moon/weather-on-the-moon/).
- [BVAD NTRS record 20210024855](https://ntrs.nasa.gov/citations/20210024855),
  NASA/TP-2015-218570 Rev 2, February 2022, by Michael K. Ewert, Thomas T. Chen and Camilah D. Powell.
- [Water technical brief](https://www.nasa.gov/wp-content/uploads/2023/12/ochmo-tb-027-water.pdf),
  OCHMO-TB-027 Rev C, 29 November 2023. Historical reference; not a substitute for current requirements.
- [W3C keyboard guidance](https://www.w3.org/WAI/WCAG22/Understanding/keyboard.html),
  [form labels](https://www.w3.org/WAI/tutorials/forms/labels/) and
  [page structure](https://www.w3.org/WAI/tutorials/page-structure/).

NASA attribution, third-party exceptions and the W3C document-license notice are
retained. NTRS lists BVAD as public, with public use permitted. No blanket training,
redistribution, logo-use, endorsement or flight-certification claim is made.

## 2. Actual retrieval evidence

The original local collection is now packaged in the repository's
[AI_Data](../../../data/AI_Data/README.md) directory for continuation on `shahd-usama`.

It contains original HTML/PDF bytes, `source_manifest.json`, response-header
metadata, UTC retrieval times, exact URLs, file sizes and SHA-256 hashes. Raw
reference payload: **9,551,306 bytes**. No credentials or model service were used.
Publication dates and retrieval dates remain separate; unknown publication dates
remain null. Raw snapshot hashes identify changing web content.

| Sample source | Retrieved representation | Actual use |
|---|---|---|
| NASA_TRANSITS | HTML, extracted prose | Beginner transit/light-curve explanation |
| NASA_BVAD_2022 | PDF, 235 pages | Life-support assumptions with exact page/table locations |
| NASA_WATER_TECH_BRIEF | PDF, 11 pages | Water categories and unit/context examples |
| W3C_KEYBOARD | HTML | Keyboard-accessibility knowledge |

Actual failures are retained: the JPL Kepler lesson returned HTTP 403 and a legacy
water-filtration PDF returned HTTP 404. Both candidates are explicitly excluded,
with zero answer passages. No access workaround was attempted. Active sources all
prepared successfully. The downloader bounds requests, bytes and per-request time;
it does not recursively crawl or fetch referenced media.

## 3. Data dictionary and quality

The external corpus contains **675** passage records; local project documentation
adds **16** and source-grounded student/navigation material adds **20**, giving
**711** combined knowledge records. The dictionary is retained as
[AI_Data/DATA_DICTIONARY.md](../../../data/AI_Data/DATA_DICTIONARY.md).

Every external passage has a document ID, source URL, title, retrieval date,
source version/snapshot, raw hash, locator, text checksum and word offsets. PDF
locations use one-based PDF pages, separately from printed page numbers. Authors,
provider, rights, limitations and publication dates are recorded where known.
External 300-word chunks overlap by up to 40 words and never cross PDF pages.

The corpus is English. It includes **12** student explanation cards, **8**
availability-aware navigation guides and **28** authored evaluation cases. Guides
check actual imagery control names against the current template. Shared assistant,
workspace and simulator screens remain labelled planned. Student summaries and
evaluation records are explicitly project-authored, not fabricated NASA records.

PDF equations, rotated text and dense tables can be imperfectly extracted. Raw
documents remain authoritative; the full technical corpus is not claimed to have
received complete manual science review.

## 4. Keys, lineage and interfaces

`document_id` identifies a source; an external `passage_id` also includes raw-hash,
page and chunk components. Student records and parameter entries resolve their
`evidence_passage_ids` into the combined knowledge dataset. Project guidance has
repository revision and path provenance. Refreshing sources changes hash-based
citation IDs and requires rebuilding and validating derived content.

For future assistant answers, retrieve permitted evidence and return source IDs,
locators, dataset snapshot/version, limitations and missing evidence. Platform
questions also require the actual authorized dataset/analysis/candidate outputs;
general NASA text cannot establish a particular user's result or permission.
No assistant endpoint, embeddings, model training or shared UI was built in this task.

## 5. Simulator and learning gate

`data/AI_Data/simulator/assumptions.json` holds **15** source-linked parameters and
**6** derived worked examples. BVAD PDF pages 72, 86 and 123, its explanatory
following page, and water-brief page 4 were rendered and visually reviewed for the
promoted numeric entries. Screenshots remain in the dataset's `verification/` folder.

The registry separates nominal IVA metabolic balance, early-planetary water use,
historical ISS packaged-food ranges, hydration-category references, ISS water
recovery demonstration and a power-technology target. These profiles are not
additive. Dry food is distinct from packaged food; hydration water already
includes its specified food-rehydration category; power capacity is not habitat demand.

The four-person, 30-day setup is a project teaching scenario. Resource calculations
must show inputs, formula, source profile and exclusions. Unknown hardware loads,
complete payload mass, budgets, radiation exposure, reserves and lunar-system
recycling remain null. The output is educational arithmetic, not a real flight
packing list or a NASA-certified mission design.

Features 11-12 receive project guidance and provenance/export requirements, not
invented scientific datasets or claims that shared workspace/report screens exist.
Feature 13 receives W3C references; runtime compliance remains to be audited.

## 6. Suitability, limits and costs

Suitable as a small local retrieval knowledge base, beginner explanations and
auditable simulator reference inputs. Downloaded payload is about 9.6 MB; total
dataset disk use is about 16 MB including extracted text and table-render evidence.
No paid API/cloud resource was used. Model selection, embeddings, answer evaluation,
Arabic content, full mission/system engineering and human scientific/education
acceptance remain outside the completed collection.

## 7. Reproduction and observed checks

From this branch, with Python 3.12:

```text
python -m pip install -r requirements/requirements-knowledge.txt
python scripts/validate_shahd_ai_data.py --data data/AI_Data
```

The published dataset is self-contained; validation does not require network
access. See its README for optional rebuilding and source refresh commands.

**Observed:** 79 integrity checks passed, 0 failed. They check original and project-snapshot hashes and
sizes, exact passage-to-source spans, unique IDs, resolvable evidence, source metadata,
counts, planned UI labels, null engineering inputs and example arithmetic.
These are dataset-integrity checks, not an LLM benchmark. The 28 evaluation cases
have not been run against a model. Documentation validation checks structure/links only.

## 8. Decision and next step

Collection is ready for Shahd's content review and a bounded retrieval prototype.
Next: review the learning level and numeric profiles, embed/index the reviewed
content, run the authored evaluation cases with citation/abstention checks, and
connect the simulator explanation to deterministic calculations with explicit inputs.

The owner authorized publishing the collected data, scripts and updated owner
status to `shahd-usama` on 25 October 2026. No merge to `main`, deployment, model
training or private assistant handoff is part of this publication. Human content
acceptance remains pending.
