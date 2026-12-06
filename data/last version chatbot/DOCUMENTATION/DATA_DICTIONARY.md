# Data Dictionary

## 0. Conventions

- **Encoding:** UTF-8 for every text/JSON/CSV file. JSONL = one JSON object per line.
- **IDs:** `{DOCUMENT_ID}:{raw_sha256[:12]}:p{page:03d}:c{chunk:03d}`, e.g.
  `NASA_BVAD_2022:b9eab584c2bc:p072:c001`. HTML uses `p000`. Chunks restart at `c001`
  on each page.
- **Page numbers:** `pdf_page_1based` is the physical PDF page (1-based), not the
  printed page. Printed-table page numbers appear only in `source_locator` strings.
- **Word offsets:** zero-based token indexes over the cleaned document text
  (`word_start`, `word_end`) and over the page-local text
  (`page_word_start`, `page_word_end`). Ends are exclusive.
- **CSV booleans:** the literal strings `True` / `False`. Empty cell = not applicable
  or unknown, never zero.
- **Units:** copied verbatim from the source table/parameter, e.g.
  `kg/(crewmember*day)`, `L/(crewmember*day)`, `MJ/(crewmember*day)`, `kW`,
  `dimensionless`. No conversions are applied anywhere.
- **Nulls:** JSON `null` means the value is not established by the supplied sources.
  A reason is recorded next to unresolved simulator inputs.
- **Timestamps:** ISO-8601 UTC (`...+00:00`).

## 1. Bronze

### `BRONZE/checksums.csv`
| Column | Meaning |
|---|---|
| `relative_path` | Path relative to the input root, forward slashes |
| `sha256` | SHA-256 of the exact input file |
| `size_bytes` | File size |

### `BRONZE/source_registry.csv`
`document_id`, `status` (`prepared` / `excluded`), `http_status`, `title`,
`requested_url`, `final_url`, `institution`, `retrieved_at_utc`, `raw_path`,
`raw_sha256`, `bytes`, `word_count`, `passage_count`, `corpus_role`,
`preexisting_processed_path`, `rights` (human-readable statement), `license_url`,
`copyright_notice`, `publication_date`, `exclusion_reason`.

### `BRONZE/file_inventory.csv`
`relative_path`, `folder`, `extension`, `size_bytes`, `sha256`, `classified_role`
(e.g. `original_external_source`, `preexisting_derived_dataset`,
`preexisting_verification_evidence`).

### `BRONZE/bronze_manifest.json`
Counts, byte total, preservation mode, role/extension histogram, and
`verification.copy_hashes_match_source`.

## 2. Processed

### `PROCESSED/extracted_documents/{DOC_ID}.json`
Document metadata plus `pages[]` / segments with page text, page number and block
positions as produced by PyMuPDF or the HTML main-content extractor.

### `PROCESSED/extraction_logs/extraction_log.jsonl`
One row per document: status, source type, pages/segments, removed HTML characters,
output path and hash, warnings.

### `PROCESSED/extraction_logs/reconciliation.csv`
Compares the pre-existing processed dataset to the new extraction per document:
`preexisting_word_count`, `extracted_word_count`, page/segment counts,
`new_words_found_in_preexisting`, `preexisting_words_found_in_new`,
`extraction_warnings`.

### `PROCESSED/extraction_logs/quality_analysis.json`
Baseline metrics for the pre-existing 675 passages (flag counts/rates, duplicate
counts, chunk-size distribution, per-document passage counts, PDF offset check).

### `PROCESSED/extraction_logs/passage_issues.csv`
Legacy-flagged passages: `passage_id`, `document_id`, `pdf_page_1based`, `word_count`,
`flags`, `preview`.

### `PROCESSED/extraction_logs/near_duplicate_pairs.csv`
Legacy cross-document pairs: `a`, `a_doc`, `b`, `b_doc`, `containment_8gram`,
`a_preview`.

## 3. Silver

### `SILVER/documents/documents.jsonl`
`document_id`, `title`, `extracted_title`, `source_type` (`html`/`pdf`), `source_url`,
`citation_url`, `institution`, `publication_date`, `retrieved_at_utc`, `raw_path`,
`raw_sha256`, `source_version`, `text_source`, `topics`, `features`, `audience`,
`language`, `corpus_role` (`reference_knowledge` / `rights_reference`),
`content_origin`, `word_count`, `page_count`, `segments`, `boilerplate_removed_words`,
`text_sha256`, `rights_tier`, `rights_status`, `rights`, `copyright_notice`,
`license_url`, `attribution`, `retrieval_eligible`, `restrictions`, `review_status`,
`limitations`, `content_hash`.

`SILVER/documents/document_index.csv` is a flat subset:
`document_id`, `title`, `source_type`, `institution`, `publication_date`, `word_count`,
`page_count`, `corpus_role`, `rights_tier`, `rights_status`, `retrieval_eligible`,
`source_url`, `raw_sha256`.

### `SILVER/passages/passages.jsonl` (727 records)
| Field | Meaning |
|---|---|
| `passage_id` | Provenance ID (see conventions) |
| `document_id`, `title`, `source_url`, `citation_url`, `institution`, `publication_date`, `retrieved_at_utc`, `raw_sha256` | Source identity copied from the document record |
| `locator` | Human locator, e.g. `PDF page 72`, `PDF pages 71-72`, `HTML main content` |
| `pdf_page_1based` | Physical page or `null` |
| `section` | Detected section heading when available, else `null` |
| `word_start`, `word_end`, `page_word_start`, `page_word_end`, `word_count` | Offsets and length (see conventions) |
| `text` | Verbatim passage text after cleaning |
| `text_sha256` | SHA-256 of `text` |
| `language` | `en` |
| `content_origin` | `external_reference` for source documents |
| `topics`, `features`, `audience` | Legacy metadata carried forward where valid |
| `rights_tier`, `rights_status`, `rights` | Rights classification |
| `copyright_notice`, `license_url`, `attribution`, `required_notice` | Attribution payload; `required_notice` is self-contained (source URL + license) |
| `retrieval_eligible` | `false` for excluded front matter/TOC and rights-ineligible material |
| `exclusion_reason` | Reason when `retrieval_eligible=false`, else `null` |
| `duplicate_of`, `also_found_in`, `is_canonical` | Duplicate handling |
| `quality_flags` | List: `ends_without_terminal_punctuation`, `starts_mid_sentence_page_break`, `flattened_pdf_table_or_figure_text`, `continued_from_previous_page` |
| `continued_from_page` | Prior PDF page when the passage starts with a stitched tail |
| `numeric_risk`, `verified_tables` | Marks table-heavy pages and links the table IDs |
| `review_status`, `limitations` | Review state and source caveats |
| `collection` | `reference_knowledge` / `rights_reference` |
| `document_corpus_role` | Copy of the document `corpus_role` |

`SILVER/passages/legacy_passages.jsonl` is the pre-existing 675-passage file copied
unchanged for audit, with its original field set.

### `SILVER/provenance/passage_crosswalk.csv`
`old_passage_id`, `document_id`, `pdf_page_1based`, `new_passage_id` (empty when no
retained equivalent), `match_score`, `method`
(`shingle_containment` / `offset_overlap` / `dropped_site_navigation_or_page_chrome`),
`was_referenced_by_preexisting_data`.

### Other provenance files
- `transformations.jsonl`: `step`, `rule`, `affected_documents` (6 steps).
- `dropped_passages.jsonl`: `document_id`, `text`, `reason` (3 drops).
- `duplicate_clusters.csv`: `canonical_passage_id`, `member_count`, `members`.
- `partial_overlap_pairs.csv`: `a`, `b`, `a_doc`, `b_doc`, `containment_8gram`, `action`.
- `repeated_sentences.csv`: `sentence`, `document_count`, `documents`.

### `SILVER/rights/rights_registry.csv`
`document_id`, `status`, `institution`, `title`, `source_url`, `rights_tier`,
`rights_status`, `license_url`, `copyright_notice`, `retrieval_eligible`.
Tiers: `public_use_permitted_attribution` (1), `us_government_work_attribution` (17),
`license_attribution_required_no_modification` (5), `not_applicable_access_failed` (2).

`SILVER/rights/w3c_notice.json`: license name, URL, requirement text, derivative policy.

### `SILVER/structured_data/tables/*.csv`
Every table has `row_number` (1-based) plus its source column headers exactly as
published. Footnote markers stay inside cells.

| Table | Columns |
|---|---|
| `BVAD_T3_31` | `row_number`, `Balance`, `Interface`, `Units`, `Nominal Value` |
| `BVAD_T4_20` | `row_number`, `Parameter`, `Units`, `Devon Island Mars Research Station Study`, `International Space Station`, `Transit Vehicle`, `Early Planetary Base`, `Mature Planetary Base` |
| `BVAD_T4_47` | `row_number`, `Parameter`, `Mass [kg/CM-d]`, `Volume [m3/CM-d]`, `Comments`, `Water Content [%]` |
| `BVAD_T4_48` | `row_number`, `Mission Day`, `Mass [kg]`, `Energy [MJ]`, `Rehydration Water [L]` |
| `OCHMO_WATER_T4` | `row_number`, `Technical Requirement`, `Quantity`, `Temperature Hot`, `Temperature Nominal`, `Temperature Cold` |

`SILVER/structured_data/table_index.csv`: `table_id`, `title`, `source_document_id`,
`source_locator`, `pdf_page_1based`, `verification_render`, `row_count`,
`transcription`, `csv_path`.

### `SILVER/simulator/parameters.jsonl`
`parameter_id`, `label`, `value`, `unit`, `status`, `profile_id`, `source_document_id`,
`source_url`, `raw_sha256`, `source_locator`, `pdf_page_1based`,
`evidence_passage_ids`, `applicability`, `review`, `use_as_flight_requirement`,
`evidence_passage_ids_original`, `unmapped_evidence_ids`, `validation`, `rights_tier`,
`attribution`.

### `SILVER/simulator/worked_examples.jsonl`
`example_id`, `parameter_id`, `crewmembers`, `duration_days`, `calculation`, `result`,
`result_unit`, `profile_id`, `evidence_passage_ids`, `status` (always
`derived_educational_example`), `limitations`, `recomputed_result`, `arithmetic_ok`,
`evidence_passage_ids_original`, `unmapped_evidence_ids`, `rights_tier`, `attribution`.

### `SILVER/simulator/profiles.json`
Keys: `default_scenario`, `calculation_rules`, `non_additive_profile_rules`,
`profiles`, `unresolved_inputs`. Profiles declare `additive: false` and must not be
summed; unresolved inputs carry `value: null` and a `reason`.

### Educational content (Silver)
- `knowledge_cards.jsonl`, `curated_student_passages.jsonl`,
  `project_documentation_passages.jsonl`, `navigation_guides.jsonl`,
  `knowledge_cards_index.csv`.
- Card fields: `card_id`, `lesson_id`, `question`, `answer`, `level`, `language`,
  `content_origin` (`project_authored_source_grounded_summary`), `authoring_rule`,
  `source_document_id`, `evidence_passage_ids`, `evidence_passage_ids_original`,
  `unmapped_evidence_ids`, `deduplicated_evidence_ids`, `evidence_passages`,
  `entry_terms`, `card_vocabulary_not_in_source`, `vocabulary_note`,
  `numeric_claims`, `checks`, `review_status`.

### Validation reports
- `SILVER/validation/silver_validation.json`: counts, flag totals, crosswalk results,
  W3C notice coverage, simulator checks.
- `SILVER/validation/knowledge_cards_validation.json`: card/evidence coverage,
  numeric support, entry-term coverage, issues.

## 4. Gold

### `GOLD/research_assistant/`
- `documents.jsonl`: 23 source documents with citation metadata and rights notice.
- `passages.jsonl`: `gold_id`, `passage_id`, document/citation fields, `text`,
  `text_sha256`, `word_count`, `locator`, `section`, `collection`, `topics`,
  rights fields, `quality_flags`, `verification.text_sha256_matches_silver`,
  `verification.source_raw_sha256` (669 records).
- `retrieval_bundle.jsonl`: `gold_id`, `passage_id`, `retrieval_text`, `metadata`
  (567 records; excludes `flattened_pdf_table_or_figure_text` and internal renders).
- `rights_notices.json`: per-document tier, required notice and license URL.
- `excluded_sources.csv`: `document_id`, `status`, `institution`, `rights_tier`,
  `reason` (2 rows).

### `GOLD/student_learning/`
- `knowledge_cards.jsonl` (12) and `curated_passages.jsonl` (20):
  `passage_id`, `document_id`, `title`, `text`, `text_sha256`, `content_origin`,
  `evidence_passage_ids`, `language`, `level`, `features`, `availability`,
  `review_status`, ... rights fields.
- `glossary.csv`: `term`, `cards`, `source_documents`, `occurrences_in_evidence`
  (57 terms).
- `navigation_guides.jsonl`: `guide_id`, `title`, `language`, `availability`, `steps`,
  `control_evidence`, `repository_revision`, `source_path`, `source_sha256`,
  `evidence_passage_ids`, `content_origin`, `review_status`, ... (8 guides).

### `GOLD/ai_tutor/qa_cases.jsonl`
`case_id`, `question`, `expected_behavior` (`answer_with_citations` /
`state_insufficient_evidence`), `reference_answer`, `evidence_passage_ids`,
`language`, `case_origin` (authored evaluation case), `evidence_passage_ids_original`,
`dropped_evidence_ids`, `deduplicated_evidence_ids`, `evidence_urls`,
`evidence_text_sha256`, `target_application`, `review_status`.
`qa_index.csv`: `case_id`, `expected_behavior`, `evidence_passages`,
`dropped_evidence_ids`, `deduplicated_evidence_ids`, `calculation_ok`.

### `GOLD/scientific_data/`
- `tables/*.csv`: copies of the five verified tables.
- `table_index.csv`: same fields as Silver plus `verification_render` and `csv_path`.
- `numeric_claims.csv`: `claim_id`, `claim_type` (`table_cell` 136 /
  `simulator_parameter` 15), `value_text`, `column`, `row_label`, `unit`, `context`,
  `source_document_id`, `source_locator`, `table_id`.

### `GOLD/simulator/`
Parameters/examples as in Silver plus `parameter_checks.csv`
(`parameter_id`, `method`, `table_id`, `cell`, `expected`, `ok`) and `profiles.json`.
`parameters.jsonl` includes `validation` with the published cell text.

### `GOLD/images/`
- `image_manifest.csv`: `image_id`, `file`, `role`, `related_table_id`,
  `related_document_id`, `pdf_page_1based`, `page_note`, `sha256`, `size_bytes`,
  `usage_restriction`, `included_in_retrieval` (5 renders, all internal).
- `figure_caption_index.csv`: `figure_id`, `caption_excerpt`, `pdf_page_1based`,
  `locator`, `document_id`, `note` (15 captions; text excerpts only, no images).

### `GOLD/relationships.csv`
`relationship_id`, `from_type`, `from_id`, `relation`, `to_type`, `to_id`, `evidence`,
`note` (142 edges). Types: document, verified_table, simulator_parameter,
worked_example, qa_case, application, knowledge_card, curated_passage,
project_passage, navigation_guide, verification_image.

### `GOLD/validation/gold_validation.json`
Application counts, evidence-resolution checks, rights checks, numeric claim totals,
simulator checks, image handling, relationship total.

## 5. Pipeline validation

`PIPELINE/tests/validation_report.json`: `checked_at_utc`, `checks_total`,
`checks_passed`, `checks_failed`, and a `results[]` array of
`{check, ok, detail}`. Current result: 16/16 passed.