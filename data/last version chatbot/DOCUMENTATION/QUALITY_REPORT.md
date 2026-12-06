# Quality Report

All numbers were measured on 2026-11-29 from the delivered files. "Baseline" is the
pre-existing 675-passage dataset as measured by `inspect_existing.py`; "final" is the
rebuilt Silver/Gold output. The validator result is **16/16 checks passed**.

## 1. Before / after (external corpus)

| Metric | Baseline (675 legacy passages) | Final (669 retrieval-eligible external) | Change |
|---|---|---|---|
| Passages ending without terminal punctuation | 453 (67.1%) | 78 (11.7%) | −55.4 pts |
| Prose-only passages ending without terminal punctuation | not isolated | 62 (9.3%) | — |
| Passages starting mid-sentence | 264 (39.1%) | 34 flagged across all 705 active (4.8%); 27/669 external begin lowercase (4.0%) | −34.3 pts |
| Passages containing boilerplate | 20 (3.0%) | 0 | removed |
| Passages under 50 words | 41 (6.1%) | 3 external (0.4%) | −5.7 pts |
| Passages with at least one quality flag | 569 (84.3%) | 239 (35.7%) | −48.6 pts |
| Exact duplicate groups | 0 | 0 | unchanged |
| Near-duplicate clusters ≥ 0.85 | 5 cross-document pairs | 0 clusters (1 partial-overlap pair 0.6–0.85 kept separate) | removed |
| Retrieval-eligible passages | not tracked | 669/691 (96.8%); 22 front-matter/TOC passages excluded with reasons | explicit |
| Mean words per chunk | 228.4 | 192.3 | −36.1 |
| Max words per chunk | 300 | 532 | see note |

Note on chunk size: 9 passages exceed the 320-word ceiling — 8 are unbreakable
flattened table/figure blocks and 1 is a 326-word prose paragraph. Force-cutting them
would corrupt table rows or split a single paragraph; they are flagged and excluded from
the retrieval bundle instead. Three external active passages remain under 50 words;
they are rights/licence fragments retained for legal completeness.

Why the start/end percentages are not zero: BVAD's pagination and bibliography produce
genuine page-boundary fragments (e.g. a page ending with "The"), and flattened tables
have no sentence punctuation. These are now visible flags rather than hidden defects.
The 34 lowercase starts include project/curated passages whose authored text begins
mid-thought intentionally.

## 2. Structural validation

| Check | Result |
|---|---|
| Input files unchanged | 72/72 SHA-256 match |
| Bronze preserved copies | 72/72 SHA-256 match |
| Passage IDs unique | 727/727 |
| Passage text hashes | 727/727 match |
| Documents with rights record | 23/23 prepared (2 excluded recorded) |
| W3C passages with notice + source URL + licence URL | 48/48 |
| Crosswalk targets exist | 652/652 mapped rows valid |
| Crosswalk unresolved rows documented | 23, of which 4 referenced and explicitly dropped |
| Cards with all evidence resolved | 12/12 |
| QA cases with all retained evidence resolved | 28/28 |
| Research passages resolved to Silver | 669/669 |
| Retrieval bundle excludes flattened tables | 567/567 clean |
| Retrieval bundle excludes internal renders | 5/5 excluded |
| Table-cell claims matched to published cells | 136/136 |
| Simulator parameter cell checks | 15/15 |
| Worked-example arithmetic (exact Decimal) | 6/6 |
| Numeric claims verified | 151/151 |
| Verification renders kept internal | 5/5 |

## 3. Application-level counts

| Dataset | Count |
|---|---|
| Research documents | 23 |
| Research passages / retrieval chunks | 669 / 567 |
| Knowledge cards | 12 (89 evidence links; 4 legacy links unmapped; 0 duplicates) |
| Curated student passages | 20 |
| Glossary terms | 57 |
| Navigation guides | 8 |
| QA cases | 28 (12 student, 6 calculation, 10 insufficient-evidence) |
| Verified tables | 5 (61 data rows) |
| Numeric claims | 151 |
| Simulator parameters / examples / profiles | 15 / 6 / 6 |
| Figure captions | 15 |
| Internal renders | 5 |
| Relationships | 142 |

## 4. Scientific integrity

- All 15 simulator parameters trace to a specific verified table cell or verified source
  statement; the cell string is stored in `parameter_checks.csv`.
- No unit conversion, rounding or reverse engineering of table values occurred.
- Non-additive profiles are declared and cross-profile summation is prohibited in
  `profiles.json`.
- Unresolved inputs are `null` with reasons (habitat power, lunar recovery fraction,
  reserve fraction, payload mass, etc.); no defaults were invented.
- Worked examples are labelled derived educational arithmetic and state that they ignore
  hardware, reserves, losses, recycling and activity variation.
- 12 card numeric claims and 6 worked examples were rechecked; all match their evidence
  or verified cells.
- QA cases are authored evaluation cases, not measured observations; none was presented
  as experimental data.

## 5. Editorial integrity

- 12 cards preserve the supplied authored wording verbatim; the pipeline only remaps
  evidence and appends supporting passages.
- Card entry terms were audited against evidence. Twelve extension terms that do not
  occur in the supplied corpus are listed in `card_vocabulary_not_in_source` and are not
  attributed to sources.
- Conflicting profiles/values remain separate; no value was replaced by a "preferred"
  one.
- Discarded material is logged (1 boilerplate, 2 short fragments, 22 front-matter/TOC
  passages, 4 navigation references, 2 excluded sources), not silently dropped.

## 6. Residual issues (known and disclosed)

1. 62 prose passages still end without terminal punctuation, mostly PDF page ends and
   bibliography entries; flags are retained.
2. 102 passages contain flattened table/figure text; they are excluded from retrieval
   and table values should be taken from the verified CSVs.
3. Nine passages exceed 320 words for the reasons above.
4. W3C text was whitespace-normalised during extraction; this formatting change is
   disclosed in every W3C record, and the required notices/URLs are present.
5. Human scientific and editorial acceptance is still pending
   (`machine_validated_scientific_review_pending`).

## 7. Reproduce the report

```bash
python PIPELINE/tests/run_checks.py
```

The command rewrites `PIPELINE/tests/validation_report.json` and exits non-zero on any
failure. The delivered report shows 16 checks, all passing.