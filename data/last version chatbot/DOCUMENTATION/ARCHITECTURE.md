# NVIP Data Engineering Pipeline — Architecture

**Version:** 1.0 (built 2026-11-29)
**Input (read-only):** `C:/Users/shahd/Downloads/AI_Data final final`
**Output workspace:** `C:/Users/shahd/Downloads/NVIP_DATA_ENGINEERING`

## 1. Purpose

This project turns a mixed folder of NASA/W3C reading material, a pre-existing
student dataset, an educational simulator, QA cases and verification renders into a
validated, provenance-rich, application-ready knowledge package covering:

- a research assistant corpus with citations,
- student learning materials,
- an AI-tutor evaluation set,
- scientific tables with verified numeric claims,
- simulator parameters and worked examples,
- internal visual-verification evidence,
- explicit cross-dataset relationships.

The original folder is never modified. Every derived value carries a pointer back to
the source document, page or table and, where relevant, to a verification render.

## 2. Layers

```text
INPUT (72 files, untouched)
  |
  v
BRONZE       byte-for-byte preserved copies + checksums + source registry
  |
  v
PROCESSED    extracted text (23 documents), extraction logs, baseline quality analysis
  |
  v
SILVER       cleaned, chunked, rights-tagged, crosswalked knowledge base
             + manually verified tables + simulator + cards
  |
  v
GOLD         six application projections + relationships + validation reports
```

| Layer | Location | Scale |
|---|---|---|
| Bronze | `BRONZE/` | 72 files, 16.15 MB workspace copy; external raw sources 9,551,306 bytes |
| Processed | `PROCESSED/` | 23 document JSON files, 5 log/report files |
| Silver | `SILVER/` | 727 passages (675 reference-knowledge + 16 rights-reference + 36 project/curated), 5 verified tables, 12 cards |
| Gold | `GOLD/` | 669 research passages, 567 retrieval chunks, 23 document records, 28 QA cases, 15 parameters, 6 examples, 5 table CSVs, 151 numeric claims, 142 relationships, 5 internal renders |

Corpus scale: 23 external documents (18 NASA, 5 W3C), 132,779 extracted words,
246 PDF pages. Two candidate NASA lessons were excluded because the actual downloads
returned HTTP 403 / 404 and no substitute was invented (`GOLD/research_assistant/excluded_sources.csv`).

## 3. Directory map

```text
BRONZE/
  original_sources/AI_Data/     exact copy of all 72 input files
  bronze_manifest.json          counts, byte totals, preservation mode
  checksums.csv                 SHA-256 per input file
  file_inventory.csv            role + extension inventory
  source_registry.csv           per-source URL, retrieval time, hash, rights, role

PROCESSED/
  extracted_documents/*.json    block/page text per document
  extraction_logs/              extraction log, baseline quality analysis,
                                reconciliation, near-duplicates, passage issues

SILVER/
  documents/                    document metadata + index
  passages/passages.jsonl       one record per citation-ready passage
  passages/legacy_passages.jsonl  verbatim copy of the pre-existing 675 passages
  provenance/                   crosswalk, transformations, drops, duplicate reports
  rights/                       rights registry + W3C notice template
  structured_data/tables/       5 manually transcribed, visually verified tables
  simulator/                    parameters, examples, profiles
  educational_content/          project-authored cards, curated passages, nav guides
  validation/                   Silver and card validation reports

GOLD/
  research_assistant/           documents, citations, retrieval bundle, rights notices
  student_learning/             cards, curated readings, glossary, navigation guides
  ai_tutor/                     QA cases + index (evidence remapped to Silver)
  scientific_data/              verified tables + numeric claim register
  simulator/                    parameters, examples, profiles, cell checks
  images/                       internal render manifest + figure caption index
  relationships.csv             typed cross-dataset edges
  validation/                   Gold validation report
  gold_manifest.json            file inventory and checksums

PIPELINE/
  scripts/                      reproducible build scripts
  configs/                      pipeline config, verified table transcriptions, card terms
  tests/run_checks.py           standalone end-to-end validator
  tests/validation_report.json  latest 16/16 check result
```

## 4. Identity and provenance model

- **Passage ID:** `{DOCUMENT_ID}:{raw_sha256[:12]}:p{page:03d}:c{chunk:03d}`.
  `p000` is used for non-paginated HTML. Chunk numbers restart per page.
- **Raw hash:** SHA-256 of the exact source file preserved in Bronze. The same prefix
  appears in every derived ID, so any passage can be traced to one byte-identical file.
- **Text hash:** SHA-256 of the UTF-8 passage text, re-checked in
  `PIPELINE/tests/run_checks.py` (727/727 match).
- **Offsets:** `word_start`/`word_end` are zero-based token offsets in the cleaned
  document; `page_word_start`/`page_word_end` are page-local. `pdf_page_1based` is
  1-based for PDFs and `null` for HTML.
- **Crosswalk:** `SILVER/provenance/passage_crosswalk.csv` maps the 675 pre-existing
  passage IDs to new Silver IDs (or documents the 23 rows with no retained equivalent).
- **Gold IDs:** `RA-####` for research passages; table IDs `BVAD_T3_31`, `BVAD_T4_20`,
  `BVAD_T4_47`, `BVAD_T4_48`, `OCHMO_WATER_T4`; relation IDs `REL-####`.

## 5. Design decisions

1. **Immutability first.** Bronze is a byte-for-byte copy. All builds read only from
   input or Bronze. `run_checks.py` re-hashes both the input and the preserved copy.
2. **Cite small, keep exact.** Passages are sentence-boundary chunks (target 240 words,
   min 50, max 320, no overlap). Text is never paraphrased in Silver. Formatting is
   normalised (whitespace, HTML chrome) and changes are logged.
3. **Page integrity over chunk uniformity.** PDF sentences split across pages are
   stitched before chunking (`stitch_page_tails`), and the receiving passage records
   `continued_from_page`. Nine chunks exceed 320 words: eight are unbreakable flattened
   table/figure blocks and one is a 326-word prose paragraph.
4. **No invented mappings.** The crosswalk uses 8-gram containment; when a pre-existing
   ID pointed at site navigation that was intentionally dropped, the new ID is left
   empty and the method records `dropped_site_navigation_or_page_chrome`. There is no
   nearest-chunk fallback.
5. **Rights gate retrieval.** Each document has a rights tier; each passage inherits it
   and carries a `required_notice`. Only eligible passages enter the Gold retrieval
   bundle. W3C passages additionally carry the license URL and copyright notice
   required by the W3C Document License 2023.
6. **Scientific values are transcribed, not inferred.** Simulator parameters come from
   five manually transcribed tables whose cells were checked against page renders.
   Derived examples are labelled `derived_educational_example`, use exact decimal
   arithmetic, and explicitly state non-additivity and missing-mission terms.
7. **Conflicts are surfaced, not merged.** Competing water/food profiles remain
   separate; partial text overlap is retained with a note; duplicate detection only
   removes near-identical text.
8. **Machine validation, human review pending.** All counts in the validation reports
   are measured. Scientific and editorial acceptance is explicitly marked pending.

## 6. Application projections (Gold)

| Application | Files | Notes |
|---|---|---|
| Research assistant | `documents.jsonl`, `passages.jsonl`, `retrieval_bundle.jsonl`, `rights_notices.json` | 669 citation-ready passages; 567 retrieval chunks exclude flattened table blobs |
| Student learning | cards, curated passages, glossary, navigation guides | 12 project-authored cards, 20 curated readings, 57 terms, 8 UI guides |
| AI tutor | `qa_cases.jsonl`, `qa_index.csv` | 28 authored evaluation cases; evidence remapped; 4 links dropped as site chrome |
| Scientific data | 5 table CSVs, `table_index.csv`, `numeric_claims.csv` | 151/151 claims matched to published cells or simulator values |
| Simulator | parameters, examples, profiles, `parameter_checks.csv` | 15/15 cell checks, 6/6 exact-decimal example recomputations |
| Images | `image_manifest.csv`, `figure_caption_index.csv` | 5 internal verification renders (not redistributed), 15 figure captions |

`GOLD/relationships.csv` links documents, passages, cards, tables, parameters,
examples, QA cases, images and navigation guides (142 typed edges).

## 7. Validation

`python PIPELINE/tests/run_checks.py` re-verifies:

- all 72 input and preserved files against recorded SHA-256 values,
- all 727 passage IDs unique and all text hashes matching,
- rights coverage, W3C notice + URL coverage (48/48), and crosswalk integrity,
- card, QA and research-passage evidence resolution,
- retrieval exclusion of table blobs and internal renders,
- 151 table claims against the published table CSVs,
- 15 parameter cell checks and 6 worked-example calculations.

Result: **16/16 checks passed** (`PIPELINE/tests/validation_report.json`).

## 8. Known limitations

- Human scientific/editorial review is still pending; the data are machine-validated.
- 102 passages contain flattened table/figure text flagged for downstream caution and
  excluded from the retrieval bundle.
- 34 active passages start mid-sentence and 78 active external passages end without
  terminal punctuation, mostly PDF page boundaries and bibliography/DOI lists; flags
  are retained in the data rather than hidden.
- W3C text is provided as verbatim portions under the W3C Document License 2023;
  formatting normalisation is disclosed and no W3C text is published as a standard.
- QA cases and cards are project-authored; they are evaluation/teaching material, not
  measured scientific observations.