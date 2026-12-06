"""Phase C input: quantify problems in the pre-existing datasets.

This is read-only against the original workspace. It writes the evidence used by
the reconciliation report and by the Silver cleaning rules (it does not fix data).
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nvip_common import PROCESSED, read_jsonl, sha256_text, source_root, utc_now, write_csv, write_json

BOILER = re.compile(
    r"keep exploring|discover more topics|more to explore|back to top|"
    r"explore earth science|follow us|sign up|view all errata|"
    r"e-mailfork & edit|fork & edit on github|download\s+(pdf|image)|"
    r"share\s+details\s+last updated",
    re.I,
)
TERMINAL = ".!?;:)]}\u201d\"'"
WORD_RE = re.compile(r"[a-z0-9]+")


def shingles(text: str, n: int = 8) -> set[tuple]:
    words = WORD_RE.findall(text.lower())
    if len(words) < n:
        return set()
    return {tuple(words[i:i + n]) for i in range(len(words) - n + 1)}


def containment(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def analyse_passages(src: Path) -> dict:
    passages = read_jsonl(src / "processed" / "passages.jsonl")
    knowledge = read_jsonl(src / "processed" / "knowledge.jsonl")
    issues = []
    by_doc = Counter()
    lengths = []
    for p in passages:
        text = p["text"].strip()
        by_doc[p["document_id"]] += 1
        lengths.append(len(text.split()))
        flags = []
        if text[:1].islower():
            flags.append("starts_mid_sentence")
        if text[-1:] not in TERMINAL:
            flags.append("ends_without_terminal_punctuation")
        if BOILER.search(text):
            flags.append("contains_boilerplate")
        if len(text.split()) < 40:
            flags.append("short_chunk")
        if flags:
            issues.append({
                "passage_id": p["passage_id"],
                "document_id": p["document_id"],
                "pdf_page_1based": p.get("pdf_page_1based") or "",
                "word_count": len(text.split()),
                "flags": ";".join(flags),
                "preview": text[:120].replace("\n", " "),
            })

    exact = Counter(p["text"] for p in passages)
    exact_dups = [{"text_preview": t[:120], "count": c} for t, c in exact.items() if c > 1]

    shingle_sets = [(p, shingles(p["text"])) for p in passages]
    near_pairs = []
    for i in range(len(shingle_sets)):
        pi, si = shingle_sets[i]
        if not si:
            continue
        for j in range(i + 1, len(shingle_sets)):
            pj, sj = shingle_sets[j]
            if pi["document_id"] == pj["document_id"] or not sj:
                continue
            score = containment(si, sj)
            if score >= 0.6:
                near_pairs.append({
                    "a": pi["passage_id"], "a_doc": pi["document_id"],
                    "b": pj["passage_id"], "b_doc": pj["document_id"],
                    "containment_8gram": round(score, 3),
                    "a_preview": pi["text"][:90],
                })
    near_pairs.sort(key=lambda r: -r["containment_8gram"])

    # PDF word offsets: are they document-global or page-local?
    pdf_offsets = {}
    for p in passages:
        if p.get("pdf_page_1based"):
            pdf_offsets.setdefault(p["document_id"], []).append((p["pdf_page_1based"], p["word_start"], p["word_end"]))
    offset_note = {}
    for doc, rows in pdf_offsets.items():
        offset_note[doc] = {
            "max_word_end": max(r[2] for r in rows),
            "max_page": max(r[0] for r in rows),
            "looks_page_local": max(r[2] for r in rows) < 2000,
        }

    ids = {p["passage_id"] for p in passages}
    k_ids = {p["passage_id"] for p in knowledge}
    return {
        "external_passages": len(passages),
        "knowledge_records": len(knowledge),
        "knowledge_equals_passages_plus_project_plus_curated": len(knowledge) == len(passages) + 16 + 20,
        "passages_with_quality_flags": len(issues),
        "flag_counts": dict(Counter(f for row in issues for f in row["flags"].split(";"))),
        "flag_rate_vs_total": {k: round(v / len(passages), 3) for k, v in Counter(
            f for row in issues for f in row["flags"].split(";")).items()},
        "exact_duplicate_text_groups": len(exact_dups),
        "cross_document_near_duplicate_pairs_ge_0_5": len(near_pairs),
        "cross_document_near_duplicate_pairs_ge_0_85": sum(1 for r in near_pairs if r["containment_8gram"] >= 0.85),
        "chunk_words": {
            "min": min(lengths), "max": max(lengths),
            "mean": round(sum(lengths) / len(lengths), 1),
        },
        "passages_per_document": dict(sorted(by_doc.items())),
        "pdf_offset_check": offset_note,
        "sample_flagged": issues[:25],
        "near_duplicate_examples": near_pairs[:15],
        "issues": issues,
        "near_pairs": near_pairs,
    }


def analyse_documents(src: Path) -> dict:
    rows = []
    doc_dir = src / "processed" / "documents"
    for path in sorted(doc_dir.glob("*.json")):
        d = json.loads(path.read_text(encoding="utf-8"))
        rows.append({
            "document_id": d["document_id"],
            "word_count": d.get("word_count"),
            "page_count": d.get("page_count"),
            "publication_date": d.get("publication_date") or "",
            "has_license_url": bool(d.get("license_url")),
            "has_copyright_notice": bool(d.get("copyright_notice")),
            "rights_tier_guess": "w3c" if str(d.get("institution", "")).upper() == "W3C" else "nasa",
            "segments": len(d.get("segments", [])),
        })
    missing_pubdate = [r["document_id"] for r in rows if not r["publication_date"]]
    missing_license = [r["document_id"] for r in rows if not r["has_license_url"]]
    return {
        "documents": len(rows),
        "documents_missing_publication_date": missing_pubdate,
        "documents_missing_license_url": missing_license,
        "rows": rows,
    }


def analyse_refs(src: Path, knowledge: list[dict]) -> dict:
    ids = {p["passage_id"] for p in knowledge}
    files = [
        "processed/curated_passages.jsonl",
        "student/learning_cards.jsonl",
        "student/navigation_guides.jsonl",
        "evaluation/qa_cases.jsonl",
    ]
    unresolved = []
    counts = {}
    for rel in files:
        rows = read_jsonl(src / rel)
        counts[rel] = len(rows)
        for row in rows:
            for eid in row.get("evidence_passage_ids") or []:
                if eid not in ids:
                    unresolved.append({"file": rel, "record": row.get("lesson_id") or row.get("guide_id") or row.get("case_id") or row.get("passage_id"), "missing": eid})
    sim = json.loads((src / "simulator" / "assumptions.json").read_text(encoding="utf-8"))
    examples = json.loads((src / "simulator" / "worked_examples.json").read_text(encoding="utf-8"))["examples"]
    sim_rows = sim["parameters"] + examples + ([sim["default_scenario"]] if sim.get("default_scenario") else [])
    for row in sim_rows:
        for eid in row.get("evidence_passage_ids") or []:
            if eid not in ids:
                unresolved.append({"file": "simulator", "record": row.get("parameter_id") or row.get("example_id") or "default_scenario", "missing": eid})
    return {"record_counts": counts, "unresolved_total": len(unresolved), "unresolved": unresolved}


def analyse_simulator(src: Path) -> dict:
    sim = json.loads((src / "simulator" / "assumptions.json").read_text(encoding="utf-8"))
    examples = json.loads((src / "simulator" / "worked_examples.json").read_text(encoding="utf-8"))["examples"]
    docs = {}
    for path in (src / "processed" / "documents").glob("*.json"):
        d = json.loads(path.read_text(encoding="utf-8"))
        docs[d["document_id"]] = " ".join(s.get("text", "") for s in d.get("segments", []))
    checks = []
    for ex in examples:
        calc = ex["calculation"]
        # the authored calculations only use integers/decimals, whitespace and '*'
        value = Decimal(1)
        for token in calc.replace(" ", "").split("*"):
            value *= Decimal(token)
        ok = (value - Decimal(str(ex["result"]))).copy_abs() < Decimal("0.000001")
        checks.append({
            "example_id": ex["example_id"], "parameter_id": ex["parameter_id"],
            "calculation": calc, "recorded_result": ex["result"],
            "recomputed_result": str(value), "arithmetic_ok": ok,
            "unit": ex["result_unit"],
        })
    params = []
    for p in sim["parameters"]:
        text = docs.get(p["source_document_id"], "")
        needle = str(p["value"]) if not isinstance(p["value"], dict) else ""
        present = needle in text if needle else None
        params.append({
            "parameter_id": p["parameter_id"], "value": p["value"], "unit": p["unit"],
            "source_document_id": p["source_document_id"],
            "source_locator": p["source_locator"], "pdf_page_1based": p.get("pdf_page_1based"),
            "literal_value_in_extracted_text": present,
        })
    pngs = {}
    for name in ["bvad-072.png", "bvad-073.png", "bvad-086.png", "bvad-123.png", "water-04.png"]:
        path = src / "verification" / name
        pngs[name] = {"exists": path.exists(), "bytes": path.stat().st_size if path.exists() else 0}
    return {
        "parameters": len(sim["parameters"]),
        "worked_examples": len(examples),
        "unresolved_inputs": len(sim["unresolved_inputs"]),
        "arithmetic_checks": checks,
        "arithmetic_all_ok": all(c["arithmetic_ok"] for c in checks),
        "parameter_checks": params,
        "verification_renders": pngs,
    }


def main() -> int:
    src = source_root()
    log_dir = PROCESSED / "extraction_logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    passages = analyse_passages(src)
    knowledge = read_jsonl(src / "processed" / "knowledge.jsonl")
    result = {
        "generated_at_utc": utc_now(),
        "input_root": str(src),
        "passages": {k: v for k, v in passages.items() if k not in ("issues", "near_pairs")},
        "documents": analyse_documents(src),
        "references": analyse_refs(src, knowledge),
        "simulator": analyse_simulator(src),
        "counts": json.loads((src / "coverage.json").read_text(encoding="utf-8")),
    }
    write_json(log_dir / "quality_analysis.json", result)
    write_csv(log_dir / "passage_issues.csv", passages["issues"])
    write_csv(log_dir / "near_duplicate_pairs.csv", passages["near_pairs"])
    print(json.dumps({k: result[k] for k in ("passages", "documents", "references")}, indent=1)[:4000])
    print("simulator arithmetic_ok:", result["simulator"]["arithmetic_all_ok"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())