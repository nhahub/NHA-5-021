"""End-to-end integrity checks for the NVIP pipeline.

Runs without pytest: `python PIPELINE/tests/run_checks.py`.
Writes PIPELINE/tests/validation_report.json and exits 1 on failure.
"""

import argparse
import csv
import hashlib
import json
import re
from ast import BinOp, Constant, Expression, Mult, parse
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = json.loads((ROOT / "PIPELINE/configs/pipeline_config.json").read_text(encoding="utf-8"))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source", type=Path, default=Path(CONFIG["source_dir"]))
parser.add_argument("--report", type=Path, default=Path(__file__).with_name("validation_report.json"))
args = parser.parse_args()
INPUT = args.source

results = []


def check(name, ok, detail=""):
    results.append({"check": name, "ok": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + ((" - " + str(detail)) if detail else ""))


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def read_csv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# Bronze: preserved copies and input files still match recorded checksums.
checksums = read_csv(ROOT / "BRONZE/checksums.csv")
bad = []
for row in checksums:
    preserved = ROOT / "BRONZE/original_sources/AI_Data" / row["relative_path"]
    source = INPUT / row["relative_path"]
    if not preserved.exists() or sha256(preserved) != row["sha256"]:
        bad.append(row["relative_path"])
    if not source.exists() or sha256(source) != row["sha256"]:
        bad.append("input:" + row["relative_path"])
check("bronze_checksums_match_preserved_and_input", not bad and len(checksums) == 72, f"{len(checksums)} files, mismatches={bad[:5]}")

# Silver: passage IDs, text hashes, and rights references.
passages = read_jsonl(ROOT / "SILVER/passages/passages.jsonl")
ids = [p["passage_id"] for p in passages]
bad_sha = [p["passage_id"] for p in passages if hashlib.sha256(p["text"].encode("utf-8")).hexdigest() != p["text_sha256"]]
check("silver_passage_ids_unique", len(ids) == len(set(ids)), f"{len(ids)} passages")
check("silver_text_hashes_match", not bad_sha, f"mismatches={len(bad_sha)}")

rights = {r["document_id"]: r for r in read_csv(ROOT / "SILVER/rights/rights_registry.csv")}
missing_rights = sorted({p["document_id"] for p in passages if p.get("retrieval_eligible") and not p["document_id"].startswith("NVIP_") and p["document_id"] not in rights})
check("silver_active_documents_have_rights", not missing_rights, missing_rights)

w3c = [p for p in passages if p["document_id"].startswith("W3C_")]
missing_notice = [p["passage_id"] for p in w3c if "\u00a9" not in (p.get("required_notice") or "")]
missing_url = [p["passage_id"] for p in w3c if (p.get("license_url") or "") != "https://www.w3.org/copyright/document-license-2023/" or p["source_url"] not in (p.get("required_notice") or "")]
check("w3c_notice_and_url_present", not missing_notice and not missing_url and len(w3c) == 48, f"{len(w3c)} W3C passages, missing_notice={len(missing_notice)}, missing_url={len(missing_url)}")

# Crosswalk: every mapped ID exists in Silver; unresolved rows are the documented navigation drops.
crosswalk = read_csv(ROOT / "SILVER/provenance/passage_crosswalk.csv")
id_set = set(ids)
broken = [r["new_passage_id"] for r in crosswalk if r["new_passage_id"] and r["new_passage_id"] not in id_set]
unresolved = [r for r in crosswalk if not r["new_passage_id"]]
check("crosswalk_targets_exist", not broken, f"{len(crosswalk)} rows, broken={broken[:5]}")
referenced_drops = [r for r in unresolved if r["was_referenced_by_preexisting_data"] == "True"]
check("crosswalk_unresolved_documented", len(unresolved) == 23 and len(referenced_drops) == 4 and all(r["method"] == "dropped_site_navigation_or_page_chrome" for r in unresolved), f"{len(unresolved)} unresolved ({len(referenced_drops)} referenced)")

# Knowledge cards: every evidence link points at a Silver passage.
cards = read_jsonl(ROOT / "GOLD/student_learning/knowledge_cards.jsonl")
card_bad = [(c["card_id"], e) for c in cards for e in c["evidence_passage_ids"] if e not in id_set]
check("cards_evidence_resolved", not card_bad and len(cards) == 12, f"{len(cards)} cards, bad={card_bad[:3]}")

# Tutor: every retained evidence ID exists in Silver.
qa = read_jsonl(ROOT / "GOLD/ai_tutor/qa_cases.jsonl")
qa_bad = [(q["case_id"], e) for q in qa for e in q["evidence_passage_ids"] if e not in id_set]
check("qa_evidence_resolved", not qa_bad and len(qa) == 28, f"{len(qa)} cases, bad={qa_bad[:3]}")

# Research assistant: passages map to Silver and retrieval bundle excludes flagged table blobs.
ra = read_jsonl(ROOT / "GOLD/research_assistant/passages.jsonl")
bundle = read_jsonl(ROOT / "GOLD/research_assistant/retrieval_bundle.jsonl")
ra_bad = [r["passage_id"] for r in ra if r["passage_id"] not in id_set]
check("research_passages_resolved", not ra_bad and len(ra) == 669, f"{len(ra)} passages, bad={ra_bad[:3]}")
bundle_ids = {b["passage_id"] for b in bundle}
flattened = {p["passage_id"] for p in passages if "flattened_pdf_table_or_figure_text" in p.get("quality_flags", [])}
internal = {p["passage_id"] for p in passages if p.get("rights_tier") == "internal_verification_only"}
check("retrieval_bundle_excludes_flagged_tables", not (bundle_ids & flattened), f"{len(bundle_ids)} bundle passages, overlap={len(bundle_ids & flattened)}")
check("retrieval_bundle_excludes_internal_renders", not (bundle_ids & internal), f"overlap={len(bundle_ids & internal)}")

# Scientific claims: table cells must exist verbatim in the published table CSVs.
claims = read_csv(ROOT / "GOLD/scientific_data/numeric_claims.csv")
tables = {r["table_id"]: read_csv(ROOT / r["csv_path"]) for r in read_csv(ROOT / "GOLD/scientific_data/table_index.csv")}
claim_bad = []
for c in claims:
    if c["claim_type"] != "table_cell":
        continue
    cells = {cell.strip() for row in tables[c["table_id"]] for cell in row.values() if cell}
    if c["value_text"].strip() not in cells:
        claim_bad.append(c["claim_id"])
check("table_claims_match_published_tables", not claim_bad, f"{len(claims)} claims, mismatches={claim_bad[:5]}")


def evaluate_operand(node):
    if isinstance(node, BinOp) and isinstance(node.op, Mult):
        return evaluate_operand(node.left) * evaluate_operand(node.right)
    if isinstance(node, Constant):
        return Decimal(str(node.value))
    raise ValueError(node)


def evaluate(expression):
    tree = parse(expression, mode="eval")
    return evaluate_operand(tree.body)


examples = read_jsonl(ROOT / "GOLD/simulator/worked_examples.jsonl")
arith_bad = [e["example_id"] for e in examples if evaluate(e["calculation"]) != Decimal(str(e["result"]))]
checks = read_csv(ROOT / "GOLD/simulator/parameter_checks.csv")
check("simulator_parameter_cells_verified", len(checks) == 15 and all(c["ok"] == "True" for c in checks), f"{len(checks)} checks")
check("simulator_example_arithmetic", not arith_bad, f"{len(examples)} examples, bad={arith_bad}")

# Image manifest: verification renders stay internal and out of retrieval.
manifest = read_csv(ROOT / "GOLD/images/image_manifest.csv")
external_renders = [r for r in manifest if r["usage_restriction"] != "internal_verification_only_not_for_redistribution_or_retrieval" or r["included_in_retrieval"] == "True"]
check("verification_renders_internal", not external_renders and len(manifest) == 5, f"{len(manifest)} renders")

failed = [r for r in results if not r["ok"]]
report = {
    "checked_at_utc": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(timespec="seconds"),
    "checks_total": len(results),
    "checks_passed": len(results) - len(failed),
    "checks_failed": len(failed),
    "results": results,
}
out = args.report
out.write_text(json.dumps(report, indent=2), encoding="utf-8")
print(f"\n{report['checks_passed']}/{report['checks_total']} checks passed -> {out}")
raise SystemExit(1 if failed else 0)
