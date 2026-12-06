# Pipeline Execution

## 1. Prerequisites

- Python **3.14.8** tested (3.10+ should work; no 3.14-only syntax is required).
- Packages in `PIPELINE/requirements.txt`:
  `pymupdf==2.1`, `beautifulsoup4==4.15.0`, `lxml==6.1.3`.
- The input folder must remain at the path in `PIPELINE/configs/pipeline_config.json`
  (`C:/Users/shahd/Downloads/AI_Data final final`) and be readable.
- ~30 MB free disk for outputs (plus the final archive if created).

Install:

```bash
python -m pip install -r PIPELINE/requirements.txt
```

On Windows, set UTF-8 output to avoid console encoding errors:

```bash
export PYTHONIOENCODING=utf-8
```

## 2. Run order

All commands run from the workspace root. Scripts take no command-line arguments; paths
come from `PIPELINE/configs/pipeline_config.json` and `nvip_common.py`.

```bash
cd "/c/Users/shahd/Downloads/NVIP_DATA_ENGINEERING"

python PIPELINE/scripts/build_bronze.py      # 1. preserve 72 input files + checksums
python PIPELINE/scripts/extract_sources.py   # 2. extract 23 documents -> PROCESSED
python PIPELINE/scripts/inspect_existing.py  # 3. baseline metrics + reconciliation
python PIPELINE/scripts/build_silver.py      # 4. clean/chunk/rights/crosswalk -> SILVER
python PIPELINE/scripts/build_cards.py       # 5. remap card evidence -> SILVER/educational_content
python PIPELINE/scripts/build_gold.py        # 6. six applications + relationships -> GOLD
python PIPELINE/tests/run_checks.py          # 7. re-verify everything -> validation_report.json
```

`run_checks.py` exits with status 1 if any check fails; the expected final line is
`16/16 checks passed`.

## 3. What each step writes

| Script | Main outputs |
|---|---|
| `build_bronze.py` | `BRONZE/original_sources/`, `checksums.csv`, `source_registry.csv`, `file_inventory.csv`, `bronze_manifest.json` |
| `extract_sources.py` | `PROCESSED/extracted_documents/*.json`, `extraction_logs/extraction_log.jsonl` |
| `inspect_existing.py` | `PROCESSED/extraction_logs/quality_analysis.json`, `reconciliation.csv`, `reconciliation_summary.json`, `near_duplicate_pairs.csv`, `passage_issues.csv` |
| `build_silver.py` | `SILVER/documents/`, `passages/`, `provenance/`, `rights/`, `structured_data/`, `simulator/` (parameters/examples copy), `validation/silver_validation.json` |
| `build_cards.py` | `SILVER/educational_content/*`, `SILVER/validation/knowledge_cards_validation.json` |
| `build_gold.py` | all six `GOLD/` application folders, `relationships.csv`, `gold_manifest.json`, `validation/gold_validation.json` |
| `run_checks.py` | `PIPELINE/tests/validation_report.json` |

## 4. Determinism and idempotence

- IDs derive from document ID, raw hash, page and chunk, so re-running on identical
  inputs produces identical IDs.
- Build scripts overwrite their own outputs; they never write to the input folder.
- Timestamps (`built_at`, `generated_at_utc`) change per run; everything else is stable.
- If an archive exists from a previous run, rebuild it after regenerating outputs.

## 5. Verification-only mode

To audit an existing build without regenerating anything:

```bash
python PIPELINE/tests/run_checks.py
```

This is read-only except for rewriting `PIPELINE/tests/validation_report.json`. It
re-hashes the input and Bronze copies, so it also detects any accidental modification of
the original files.

## 6. Expected console signals

- Bronze: `files=72`, `hashes_match=True`.
- Extraction: 23 documents, 2 PDF / 21 HTML.
- Silver: 691 external passages, 669 retrieval-eligible, W3C notice gaps 0, simulator
  `15/15`.
- Cards: 12 cards, 89 evidence links, 0 issues.
- Gold: 669 research passages, 567 retrieval chunks, 151/151 claims, 142 relationships.
- Checks: 16/16 passed.

## 7. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `PermissionError` on Bronze copy | Another process (archive tool/editor) holds a preserved file; close it and rerun |
| Unicode console errors on Windows | `export PYTHONIOENCODING=utf-8` |
| `FileNotFoundError: input root` | Input moved; update `source_dir` in `pipeline_config.json` |
| Validation fails on Bronze hashes | Input or Bronze copy was modified; restore from a known-good copy before rebuilding |
| `ModuleNotFoundError: pymupdf` | Install requirements with the same Python used to run the scripts |
| Retrieval-bundle count differs | Check that `build_silver.py` then `build_gold.py` both ran after the last config change |

## 8. Known environment notes

- No `pytest` is required; checks are a plain Python script.
- The five PNG verification renders are never copied into Gold and must not be
  redistributed; they remain in the input/Bronze for audit only.
- Running the full rebuild overwrites the delivered Gold files. Archive the delivered
  version before experimenting if you need to preserve it.