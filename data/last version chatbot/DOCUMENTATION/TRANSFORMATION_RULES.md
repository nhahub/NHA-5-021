# Transformation Rules

Every rule below is implemented in `PIPELINE/scripts/` and was executed on
2026-11-29. Counts are measured outputs, not estimates.

## 1. Preservation (Bronze)

| Rule | Implementation | Result |
|---|---|---|
| Copy, never move or edit input | `build_bronze.py` copies all 72 files to `BRONZE/original_sources/AI_Data/`, preserving relative paths | 72/72 files, hashes equal |
| Record identity before processing | SHA-256 + size in `BRONZE/checksums.csv`; URL/retrieval metadata in `source_registry.csv` | Re-verified in `run_checks.py` against both input and copy |
| Classify every input file | `file_inventory.csv` assigns one role per file | 14 role categories; 23 external sources, 27 derived datasets, 2 educational, 2 simulator, 1 evaluation, 6 verification renders, plus docs/config |

No original file was renamed, deleted or rewritten.

## 2. Extraction (Processed)

- PDFs (2): page-by-page text extraction with PyMuPDF 2.1; page number and block
  coordinates are recorded per page.
- HTML (21): main-content extraction with BeautifulSoup/lxml 6.1; navigation, script,
  style and header/footer chrome removed; the removed character count is logged per
  document.
- Each extraction writes `PROCESSED/extracted_documents/{DOC_ID}.json` plus one row in
  `extraction_log.jsonl` with status, page/segment counts and output hash.
- Result: 23 documents, 132,779 cleaned words, 246 PDF pages.

## 3. Baseline measurement (before any cleaning)

`inspect_existing.py` measures the pre-existing 675-passage dataset without changing it:
453 end mid-sentence (67.1%), 264 start mid-sentence (39.1%), 20 contain boilerplate,
41 are short, 569 carry at least one flag, 0 exact duplicates, 5 cross-document
near-duplicate pairs ≥ 0.85. This is the comparison baseline for `QUALITY_REPORT.md`.

## 4. Cleaning and chunking (Silver)

| Rule | Detail | Rationale |
|---|---|---|
| HTML chrome tail cut | Drop known site chrome appearing after 55% of a page's text | Removes repeated navigation/promos that polluted legacy chunks; applied to 18 documents |
| PDF header/footer removal | Remove repeated first/last lines per page, page numbers, month-year stamps and Roman folios | Prevents page furniture from entering citations |
| Page-tail stitching | If a page ends without terminal punctuation and the tail (≤40 words) starts uppercase/digit, move the tail to the next page before chunking; record `continued_from_page` | Repairs sentences split by PDF pagination; 90 passages (72 active) now carry a continuation marker |
| Sentence-boundary chunking | Target 240 words, min 50, max 320, overlap 0; abbreviations, decimals and initials protected; HTML chrome tail excluded | Keeps citations self-contained and avoids mid-sentence cuts where possible |
| Unbreakable oversize blocks | Tables/figures or a single 326-word prose paragraph may exceed 320; they are flagged, not force-cut | Cutting flattened tables mid-row would corrupt numbers |
| Boilerplate/short drops | 1 boilerplate and 2 too-short fragments dropped and logged in `dropped_passages.jsonl` | No citation value |
| Low-value exclusion | 22 passages marked `retrieval_eligible=false`: BVAD front matter/cover/TOC/figure pages (pp. 1–14) and dot-leader index/TOC text in any document | Kept in Silver for completeness; excluded from retrieval |
| Duplicate detection | 8-gram shingle containment, threshold 0.85, across documents; canonical record kept, duplicate marked `duplicate_of` | 0 clusters found; 1 partial-overlap pair (0.6–0.85) retained separately with note |
| Repeated sentences | Sentences appearing in ≥2 documents listed in `repeated_sentences.csv` | 2 groups, retained because context differs |

Result: 691 external passages (669 retrieval-eligible) plus 16 project-documentation
passages and 20 curated student reading passages (727 total records). Mean external
chunk length 192.0 words; min 29 (a rights-reference fragment); 9 chunks >320 words
(8 flattened table/figure blocks, 1 prose paragraph).

## 5. Quality flags (retained, not hidden)

Each passage may carry zero or more flags:

- `ends_without_terminal_punctuation` — 79 external (78 retrieval-eligible); 62 are
  prose-only after excluding tables/figure text.
- `starts_mid_sentence_page_break` — lowercase first character on a page > 1; 27
  external (34 across all active passages).
- `flattened_pdf_table_or_figure_text` — 102 passages containing `Table N`/`Figure N`
  or table-like runs; excluded from the retrieval bundle but kept for audit.
- `continued_from_previous_page` — stitched tail from the prior page; 90 external.

No flagged text was silently discarded. Gold consumers can filter on these flags.

## 6. Crosswalk (old IDs → new IDs)

- For each of the 675 legacy passages, candidate chunks are restricted to the same
  document and, for PDFs, the same PDF page.
- Score = maximum of 8-gram containment and page-local word-offset overlap.
- Score ≥ 0.30: map to the best chunk (follow `duplicate_of` if the target is a marked
  duplicate). Score < 0.30: do **not** guess. Write an empty `new_passage_id` with
  method `dropped_site_navigation_or_page_chrome`.
- Result: 675 rows; 652 mapped; 23 empty, of which 4 were referenced by pre-existing
  QA/simulator/curated content (KEPLER/EXOPLANET_METHODS/SATELLITE navigation chrome).
  Those 4 references are explicitly dropped downstream, never pointed at unrelated text.

## 7. Rights assignment

- Tier is assigned per document from the registry and copied to every passage.
- Tiers: `public_use_permitted_attribution` (BVAD), `us_government_work_attribution`
  (NASA HTML), `license_attribution_required_no_modification` (W3C),
  `internal_verification_only` (renders), `not_applicable_access_failed` (2 exclusions).
- Every passage receives `attribution` and `required_notice`; W3C passages must include
  the source URL and W3C license URL in the notice (48/48 verified).
- Retrieval eligibility is a property of the tier; Gold filters on it.

## 8. Tables (manual transcription)

- Five tables (BVAD Tables 3-31, 4-20, 4-47, 4-48; NASA-STD-3001 Vol 2 Table 4) were
  transcribed by hand from page renders (`verification/*.png`).
- Cell text is preserved exactly, including footnote markers such as `0.895 (1)(3)`;
  units stay in their own columns; no unit conversion was performed.
- Every cell used by the simulator is re-checked against the transcription
  (`parameter_checks.csv`, 15/15). All 136 table-cell claims in `numeric_claims.csv`
  are re-verified against the table CSVs by `run_checks.py`.

## 9. Simulator

- 15 parameters, each tied to a table cell or a verified source statement; unresolved
  inputs (habitat power, lunar recovery fraction, reserve fraction, payload mass) are
  stored as `null` with a reason rather than assumed.
- 6 worked examples use exact `Decimal` multiplication of
  `crewmembers × duration_days × rate`; results are recomputed at build time (6/6).
- Profiles are explicitly non-additive; notes prohibit summing across profiles and warn
  that gross consumption is not launch mass. No reserve margin is asserted.

## 10. Educational content and QA remapping

- 12 knowledge cards are project-authored and preserved verbatim; only evidence IDs are
  remapped through the crosswalk, then augmented with up to 3 relevant Silver passages
  from the same source document when the legacy evidence was too narrow.
- Entry terms are source-grounded; 12 extension terms not present in the supplied corpus
  are listed separately in `PIPELINE/configs/new_cards.json` and not attributed to sources.
- 28 QA cases are authored evaluation cases, not measured observations. Evidence IDs are
  remapped; 4 unresolvable IDs are recorded in `dropped_evidence_ids`; 2 duplicate
  evidence IDs are recorded in `deduplicated_evidence_ids`.
- Numeric examples inside cards/QA are checked against evidence or verified tables;
  151/151 claims in `GOLD/scientific_data/numeric_claims.csv` verify.

## 11. Gold projection

- Research passages: active external passages with citations (669). Retrieval bundle
  (567) removes the 102 flattened table/figure passages.
- Student: cards, 20 curated passages, 57 glossary terms, 8 navigation guides.
- Scientific: 5 tables, 151 claims, no unit conversion.
- Images: 5 verification renders are catalogued but marked
  `internal_verification_only_not_for_redistribution_or_retrieval` and excluded from
  retrieval; 15 figure captions are text excerpts only.
- Relationships: 142 typed edges generated only where the link is explicit in the data.

## 12. Exclusions and non-actions

- Excluded two sources because the actual downloads returned HTTP 403/404; no substitute
  content was created (`excluded_sources.csv`).
- No scientific value, unit, formula, page number, author, license or permission was
  invented. Where evidence was missing, the value is `null` and the reason is stated.
- No conflicting values were merged or replaced; competing profiles remain separate.
- Original input files were not edited, renamed or deleted.