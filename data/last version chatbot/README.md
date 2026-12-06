# NVIP Data Engineering Package

Validated, provenance-rich knowledge package built from 23 NASA/W3C sources plus the
supplied educational, simulator and evaluation assets.

- **Input (read-only):** `C:/Users/shahd/Downloads/AI_Data final final` — 72 files, unmodified.
- **Status:** machine validation 16/16;
- **Built:** 2026-11-29.

## Start here

| Document | Contents |
|---|---|
| `DOCUMENTATION/FINAL_COMPLETION_REPORT.md` | Deliverable checklist, counts, decisions, limitations |
| `DOCUMENTATION/ARCHITECTURE.md` | Layers, folder map, identity model, design decisions |
| `DOCUMENTATION/DATA_DICTIONARY.md` | Field-level schema for every dataset |
| `DOCUMENTATION/DATA_LINEAGE.md` | End-to-end trace from input bytes to Gold records |
| `DOCUMENTATION/TRANSFORMATION_RULES.md` | Every cleaning/chunking/rights rule and its count |
| `DOCUMENTATION/RIGHTS_AND_ATTRIBUTION.md` | Rights tiers, notices, redistribution rules |
| `DOCUMENTATION/EXTERNAL_RESEARCH_SOURCES.md` | External pages consulted and what they confirmed |
| `DOCUMENTATION/QUALITY_REPORT.md` | Measured before/after quality metrics |
| `DOCUMENTATION/PIPELINE_EXECUTION.md` | Reproduce the build and run checks |

## Layers

| Layer | Path | What it is |
|---|---|---|
| Bronze | `BRONZE/` | Byte-for-byte copy of all 72 inputs + checksums + registry |
| Processed | `PROCESSED/` | Extracted document text and baseline/reconciliation logs |
| Silver | `SILVER/` | 727 passages, rights, crosswalk, 5 verified tables, simulator, cards |
| Gold | `GOLD/` | Research assistant, student learning, AI tutor, scientific data, simulator, images, relationships |

## Verify

```bash
python PIPELINE/tests/run_checks.py
```

Expected: `16/16 checks passed`. The script re-hashes the input and Bronze copy and
re-verifies passage hashes, rights notices, evidence links, tables, simulator arithmetic
and numeric claims.

## Rebuild

```bash
python -m pip install -r PIPELINE/requirements.txt
python PIPELINE/scripts/build_bronze.py
python PIPELINE/scripts/extract_sources.py
python PIPELINE/scripts/inspect_existing.py
python PIPELINE/scripts/build_silver.py
python PIPELINE/scripts/build_cards.py
python PIPELINE/scripts/build_gold.py
python PIPELINE/tests/run_checks.py
```

## Rights

NASA text is used with attribution; BVAD is public-use-permitted (NTRS 20210024855);
W3C passages carry the required copyright notice, source URL and license URL. The five
PNG page renders are internal verification evidence only — do not redistribute them.
See `DOCUMENTATION/RIGHTS_AND_ATTRIBUTION.md`.