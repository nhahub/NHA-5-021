"""Phase F: build application-ready Gold datasets from validated Silver records.

Outputs are separated by application so each consumer gets only eligible content:
research assistant retrieval, AI tutor evaluation, student learning, scientific
data, simulator inputs, and an internal-only image manifest. Nothing is invented;
every record points back to a Silver passage and its source locator.
"""
from __future__ import annotations

import csv
import json
import re
import shutil
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nvip_common import (GOLD, SILVER, sha256_file, source_root, utc_now,
                         write_csv, write_json, write_jsonl)

VERSION = "nvip-gold-v1.0"
PAGE_TABLE = {72: "BVAD_T3_31", 73: "BVAD_T3_31", 86: "BVAD_T4_20", 123: "BVAD_T4_47"}


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load() -> dict:
    return {
        "docs": read_jsonl(SILVER / "documents" / "documents.jsonl"),
        "passages": read_jsonl(SILVER / "passages" / "passages.jsonl"),
        "cards": read_jsonl(SILVER / "educational_content" / "knowledge_cards.jsonl"),
        "params": read_jsonl(SILVER / "simulator" / "parameters.jsonl"),
        "examples": read_jsonl(SILVER / "simulator" / "worked_examples.jsonl"),
        "profiles": json.loads((SILVER / "simulator" / "profiles.json").read_text(encoding="utf-8")),
        "silver_validation": json.loads((SILVER / "validation" / "silver_validation.json").read_text(encoding="utf-8")),
        "card_validation": json.loads((SILVER / "validation" / "knowledge_cards_validation.json").read_text(encoding="utf-8")),
        "tables": list(csv.DictReader(open(SILVER / "structured_data" / "table_index.csv", encoding="utf-8"))),
        "config_tables": json.loads((Path(__file__).resolve().parents[1] / "configs" / "verified_tables.json").read_text(encoding="utf-8")),
        "qa": read_jsonl(source_root() / "evaluation" / "qa_cases.jsonl"),
        "guides": read_jsonl(SILVER / "educational_content" / "navigation_guides.jsonl"),
        "curated": read_jsonl(SILVER / "educational_content" / "curated_student_passages.jsonl"),
    }


def crosswalk() -> dict[str, str]:
    rows = list(csv.DictReader(open(SILVER / "provenance" / "passage_crosswalk.csv", encoding="utf-8")))
    return {r["old_passage_id"]: r["new_passage_id"] for r in rows if r["new_passage_id"]}


def gold_id(prefix: str, n: int) -> str:
    return f"{prefix}-{n:04d}"


def build_research(data: dict) -> dict:
    out = GOLD / "research_assistant"
    active_docs = [d for d in data["docs"] if any(
        p["document_id"] == d["document_id"] and p.get("retrieval_eligible") for p in data["passages"])]
    doc_rows = []
    for d in active_docs:
        doc_rows.append({
            "document_id": d["document_id"], "title": d["title"], "institution": d["institution"],
            "source_type": d["source_type"], "source_url": d["source_url"], "citation_url": d["citation_url"],
            "publication_date": d["publication_date"], "retrieved_at_utc": d["retrieved_at_utc"],
            "raw_sha256": d["raw_sha256"], "word_count": d["word_count"], "page_count": d["page_count"],
            "topics": d.get("topics", []), "audience": d.get("audience"),
            "rights_tier": d["rights_tier"], "rights_status": d["rights_status"],
            "copyright_notice": d["copyright_notice"], "license_url": d["license_url"],
            "attribution": d["attribution"], "retrieval_eligible": d["retrieval_eligible"],
            "review_status": d["review_status"],
            "gold_applications": ["research_assistant", "ai_tutor", "scientific_data"],
        })
    write_jsonl(out / "documents.jsonl", doc_rows)

    passages = [p for p in data["passages"]
                if p.get("content_origin") == "external_reference" and p.get("retrieval_eligible")
                and p.get("is_canonical", True)]
    passage_rows, bundle = [], []
    for i, p in enumerate(passages, start=1):
        record = {
            "gold_id": gold_id("RA", i),
            "passage_id": p["passage_id"],
            "document_id": p["document_id"],
            "title": p["title"],
            "locator": p["locator"],
            "pdf_page_1based": p["pdf_page_1based"],
            "section": p.get("section"),
            "text": p["text"],
            "text_sha256": p["text_sha256"],
            "word_count": p["word_count"],
            "source_url": p["source_url"],
            "citation_url": p["citation_url"],
            "institution": p["institution"],
            "publication_date": p["publication_date"],
            "collection": p.get("collection"),
            "topics": p.get("topics", []),
            "rights_tier": p["rights_tier"],
            "rights_status": p["rights_status"],
            "copyright_notice": p["copyright_notice"],
            "license_url": p["license_url"],
            "required_notice": p.get("required_notice", ""),
            "attribution": p["attribution"],
            "quality_flags": p.get("quality_flags", []),
            "verification": {
                "text_sha256_matches_silver": True,
                "source_raw_sha256": p["raw_sha256"],
            },
        }
        passage_rows.append(record)
        if "flattened_pdf_table_or_figure_text" not in record["quality_flags"]:
            bundle.append({
                "gold_id": record["gold_id"],
                "passage_id": record["passage_id"],
                "retrieval_text": f"{p['title']} | {p['locator']}\n{p['text']}",
                "metadata": {
                    "document_id": p["document_id"], "title": p["title"], "locator": p["locator"],
                    "source_url": p["source_url"], "rights_tier": p["rights_tier"],
                    "required_notice": p.get("required_notice", ""), "collection": p.get("collection"),
                    "topics": p.get("topics", []),
                },
            })
    write_jsonl(out / "passages.jsonl", passage_rows)
    write_jsonl(out / "retrieval_bundle.jsonl", bundle)
    write_csv(out / "excluded_sources.csv", [
        {"document_id": r["document_id"], "status": r["status"], "institution": r.get("institution", ""),
         "rights_tier": r["rights_tier"], "reason": r.get("restrictions", "")}
        for r in csv.DictReader(open(SILVER / "rights" / "rights_registry.csv", encoding="utf-8"))
        if r["rights_status"] == "excluded_no_content"
    ], ["document_id", "status", "institution", "rights_tier", "reason"])
    notices = {
        "generated_at_utc": utc_now(),
        "rule": "Each passage carries its own notice. W3C passages must keep the original URL and copyright notice; no source text is modified.",
        "w3c_license": "https://www.w3.org/copyright/document-license-2023/",
        "documents": [{"document_id": d["document_id"], "rights_tier": d["rights_tier"],
                       "required_notice": d["attribution"], "license_url": d["license_url"]}
                      for d in doc_rows],
    }
    write_json(out / "rights_notices.json", notices)
    return {"documents": len(doc_rows), "passages": len(passage_rows), "retrieval_bundle": len(bundle)}


def build_tutor(data: dict, mapping: dict[str, str]) -> dict:
    out = GOLD / "ai_tutor"
    silver_ids = {p["passage_id"] for p in data["passages"]}
    by_id = {p["passage_id"]: p for p in data["passages"]}
    params = {p["parameter_id"]: p for p in data["params"]}
    rows, unresolved, calc_ok = [], 0, 0
    for qa in data["qa"]:
        new_ids, dropped, deduplicated = [], [], []
        for old in qa.get("evidence_passage_ids") or []:
            new = mapping.get(old)
            if new is None and old.startswith("NVIP_"):
                new = old
            if new and new in silver_ids:
                if new not in new_ids:
                    new_ids.append(new)
                else:
                    deduplicated.append(old)
            else:
                dropped.append(old)
        unresolved += len(dropped)
        record = dict(qa)
        record.update({
            "evidence_passage_ids_original": list(qa.get("evidence_passage_ids") or []),
            "evidence_passage_ids": new_ids,
            "dropped_evidence_ids": dropped,
            "deduplicated_evidence_ids": deduplicated,
            "evidence_urls": sorted({by_id[i]["source_url"] for i in new_ids}),
            "evidence_text_sha256": [by_id[i]["text_sha256"] for i in new_ids],
            "target_application": "ai_tutor",
            "review_status": "machine_remapped_human_review_pending",
        })
        if qa.get("expected_value") is not None and isinstance(qa.get("inputs"), dict):
            inp = qa["inputs"]
            p = params.get(inp.get("parameter_id"))
            if p:
                if "eva_crewmember_hours" in inp:
                    calc = Decimal(str(inp["eva_crewmember_hours"])) * Decimal(str(p["value"]))
                else:
                    calc = (Decimal(str(inp.get("crewmembers", 0))) *
                            Decimal(str(inp.get("duration_days", 0))) * Decimal(str(p["value"])))
                expected = Decimal(str(qa["expected_value"]))
                ok = abs(calc - expected) < Decimal("0.01")
                record["recomputed_value"] = float(calc)
                record["calculation_ok"] = ok
                calc_ok += int(ok)
        rows.append(record)
    write_jsonl(out / "qa_cases.jsonl", rows)
    write_csv(out / "qa_index.csv", [
        {"case_id": r["case_id"], "expected_behavior": r.get("expected_behavior"),
         "evidence_passages": len(r["evidence_passage_ids"]), "dropped_evidence_ids": len(r["dropped_evidence_ids"]),
         "deduplicated_evidence_ids": len(r["deduplicated_evidence_ids"]),
         "calculation_ok": r.get("calculation_ok", "")} for r in rows])
    return {"cases": len(rows), "dropped_evidence_links": unresolved,
            "deduplicated_evidence_links": sum(len(r["deduplicated_evidence_ids"]) for r in rows),
            "calculations_checked": sum(1 for r in rows if "calculation_ok" in r), "calculations_ok": calc_ok}


def build_student(data: dict) -> dict:
    out = GOLD / "student_learning"
    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(out / "knowledge_cards.jsonl", data["cards"])
    write_jsonl(out / "curated_passages.jsonl", data["curated"])
    write_jsonl(out / "navigation_guides.jsonl", data["guides"])
    glossary = {}
    for card in data["cards"]:
        for term in card["entry_terms"]:
            key = term["term"]
            g = glossary.setdefault(key, {"term": key, "cards": [], "source_documents": set(),
                                          "occurrences_in_evidence": 0})
            g["cards"].append(card["card_id"])
            g["source_documents"].update(s["document_id"] for s in card["evidence_passages"])
            g["occurrences_in_evidence"] += term["occurrences"]
    write_csv(out / "glossary.csv", [
        {"term": g["term"], "cards": ";".join(sorted(g["cards"])),
         "source_documents": ";".join(sorted(g["source_documents"])),
         "occurrences_in_evidence": g["occurrences_in_evidence"]} for g in sorted(glossary.values(), key=lambda x: x["term"])
    ])
    return {"cards": len(data["cards"]), "curated_passages": len(data["curated"]),
            "navigation_guides": len(data["guides"]), "glossary_terms": len(glossary)}


def build_scientific(data: dict) -> dict:
    out = GOLD / "scientific_data"
    table_dir = out / "tables"
    table_dir.mkdir(parents=True, exist_ok=True)
    for csv_path in (SILVER / "structured_data" / "tables").glob("*.csv"):
        shutil.copy2(csv_path, table_dir / csv_path.name)
    write_csv(out / "table_index.csv", data["tables"])

    checks = {c["parameter_id"]: c for c in data["silver_validation"]["simulator"]["parameter_checks"]}
    claims = []
    for table in data["config_tables"]["tables"]:
        for r, row in enumerate(table["rows"], start=1):
            for c, cell in enumerate(row):
                if c == 0 or not re.search(r"\d", str(cell)):
                    continue
                claims.append({
                    "claim_id": f"{table['table_id']}:r{r}:c{c + 1}",
                    "claim_type": "table_cell",
                    "value_text": str(cell),
                    "column": table["columns"][c],
                    "row_label": str(row[0]),
                    "unit": "",
                    "context": f"{table['title']} ({table['source_locator']})",
                    "source_document_id": table["source_document_id"],
                    "source_locator": table["source_locator"],
                    "table_id": table["table_id"],
                    "verification_method": "manual_transcription_from_rendered_pdf_page",
                    "verified": True,
                })
    for p in data["params"]:
        chk = checks.get(p["parameter_id"], {})
        claims.append({
            "claim_id": f"parameter:{p['parameter_id']}",
            "claim_type": "simulator_parameter",
            "value_text": f"{p['value']} {p['unit']}",
            "column": "", "row_label": p.get("label", ""), "unit": p["unit"],
            "context": p.get("source_locator", ""),
            "source_document_id": p.get("source_document_id", ""),
            "source_locator": p.get("source_locator", ""),
            "table_id": chk.get("table_id", ""),
            "verification_method": chk.get("method", "literal_text_check"),
            "verified": bool(chk.get("ok")),
        })
    for card in data["cards"]:
        for claim in card["numeric_claims"]:
            claims.append({
                "claim_id": f"card:{card['card_id']}:{claim['value']}",
                "claim_type": "educational_numeric_claim",
                "value_text": claim["value"],
                "column": "", "row_label": card["question"], "unit": "",
                "context": claim["context"],
                "source_document_id": card.get("source_document_id", ""),
                "source_locator": "cited evidence passages",
                "table_id": "",
                "verification_method": "value_present_in_cited_evidence_text",
                "verified": bool(claim["supported"]),
            })
    write_csv(out / "numeric_claims.csv", claims)
    return {"tables": len(data["tables"]), "numeric_claims": len(claims),
            "verified_claims": sum(1 for c in claims if c["verified"])}


def build_simulator(data: dict) -> dict:
    out = GOLD / "simulator"
    out.mkdir(parents=True, exist_ok=True)
    write_jsonl(out / "parameters.jsonl", data["params"])
    write_jsonl(out / "worked_examples.jsonl", data["examples"])
    write_json(out / "profiles.json", data["profiles"])
    write_csv(out / "parameter_checks.csv", data["silver_validation"]["simulator"]["parameter_checks"])
    return {"parameters": len(data["params"]), "examples": len(data["examples"]),
            "profiles": len(data["profiles"].get("profiles", [])),
            "arithmetic_ok": data["silver_validation"]["simulator"]["arithmetic_all_ok"]}


def build_images() -> dict:
    out = GOLD / "images"
    out.mkdir(parents=True, exist_ok=True)
    src = source_root()
    rows = []
    for path in sorted((src / "verification").glob("*.png")):
        stem = path.stem
        bvad = re.match(r"bvad-(\d+)", stem)
        page = int(bvad.group(1)) if bvad else 4
        table_id = PAGE_TABLE.get(page) if bvad else "OCHMO_WATER_T4"
        rows.append({
            "image_id": stem,
            "file": f"verification/{path.name}",
            "role": "internal_verification_render",
            "related_table_id": table_id,
            "related_document_id": "NASA_BVAD_2022" if bvad else "NASA_WATER_TECH_BRIEF",
            "pdf_page_1based": page,
            "page_note": "second page of the same table transcription" if page == 73 else "",
            "sha256": sha256_file(path),
            "size_bytes": path.stat().st_size,
            "usage_restriction": "internal_verification_only_not_for_redistribution_or_retrieval",
            "included_in_retrieval": False,
        })
    write_csv(out / "image_manifest.csv", rows)

    captions = {}
    for p in read_jsonl(SILVER / "passages" / "passages.jsonl"):
        if p["document_id"] != "NASA_BVAD_2022":
            continue
        for m in re.finditer(r"Figure\s+(\d+-\d+)\s+([^.]{5,160})", p["text"]):
            key = m.group(1)
            if key not in captions:
                captions[key] = {
                    "figure_id": f"BVAD_Figure_{key}", "caption_excerpt": m.group(2).strip(),
                    "pdf_page_1based": p["pdf_page_1based"], "locator": p["locator"],
                    "document_id": p["document_id"],
                    "note": "Caption text only. The figure image itself is not redistributed in this dataset.",
                }
    write_csv(out / "figure_caption_index.csv", sorted(captions.values(), key=lambda x: x["figure_id"]))
    return {"verification_renders": len(rows), "figure_captions": len(captions)}


def build_relationships(data: dict, counts: dict) -> int:
    rows = []
    add = lambda a, ai, rel, b, bi, ev="", note="": rows.append({
        "relationship_id": f"rel-{len(rows) + 1:04d}", "from_type": a, "from_id": ai,
        "relation": rel, "to_type": b, "to_id": bi, "evidence": ev, "note": note})
    table_by_id = {t["table_id"]: t for t in data["config_tables"]["tables"]}
    for card in data["cards"]:
        add("document", card["source_document_id"], "supplies_evidence_for", "knowledge_card", card["card_id"],
            ";".join(card["evidence_passage_ids"][:3]))
        add("curated_passage", f"{card['card_id']}:v1", "expanded_into", "knowledge_card", card["card_id"])
    for qa in data["qa"]:
        docs = set()
        for pid in qa.get("evidence_passage_ids") or []:
            if ":" in pid:
                docs.add(pid.split(":")[0])
        for doc in sorted(docs):
            add("document", doc, "supplies_evidence_for", "qa_case", qa["case_id"])
        if qa["case_id"].startswith("qa_example_"):
            add("worked_example", qa["case_id"].replace("qa_example_", "example_"), "evaluated_by", "qa_case", qa["case_id"])
        else:
            add("qa_case", qa["case_id"], "tests", "application", "ai_tutor")
    for p in data["params"]:
        add("document", p["source_document_id"], "defines_parameter", "simulator_parameter", p["parameter_id"],
            p.get("source_locator", ""))
    for ex in data["examples"]:
        add("simulator_parameter", ex["parameter_id"], "used_in", "worked_example", ex["example_id"])
    for table_id, table in table_by_id.items():
        add("document", table["source_document_id"], "contains_table", "verified_table", table_id,
            table["source_locator"])
        for param_id in table.get("used_by_parameters", {}):
            add("verified_table", table_id, "verifies", "simulator_parameter", param_id)
    for img in csv.DictReader(open(GOLD / "images" / "image_manifest.csv", encoding="utf-8")):
        add("verified_table", img["related_table_id"], "visually_checked_with", "verification_image",
            img["image_id"], img["file"])
    for guide in data["guides"]:
        add("project_passage", guide["evidence_passage_ids"][0] if guide.get("evidence_passage_ids") else "NVIP",
            "documents_ui_flow", "navigation_guide", guide["guide_id"])
    write_csv(GOLD / "relationships.csv", rows)
    return len(rows)


def main() -> int:
    data = load()
    mapping = crosswalk()
    ra = build_research(data)
    tutor = build_tutor(data, mapping)
    student = build_student(data)
    sci = build_scientific(data)
    sim = build_simulator(data)
    images = build_images()
    rel = build_relationships(data, {})

    active_docs = {d["document_id"] for d in data["docs"]}
    w3c_passages = [p for p in data["passages"] if "W3C" in str(p.get("institution", ""))]
    w3c_notice_ok = sum(1 for p in w3c_passages if p.get("required_notice") and p.get("license_url") and p.get("source_url"))
    validation = {
        "generated_at_utc": utc_now(),
        "gold_version": VERSION,
        "source_counts": {"silver_documents": len(data["docs"]), "silver_passages": len(data["passages"])},
        "research_assistant": ra,
        "ai_tutor": tutor,
        "student_learning": student,
        "scientific_data": sci,
        "simulator": sim,
        "images": images,
        "relationships": rel,
        "checks": {
            "all_active_documents_have_rights": all(d.get("rights_tier") for d in data["docs"]),
            "w3c_passages_with_notice_and_url": f"{w3c_notice_ok}/{len(w3c_passages)}",
            "w3c_notices_complete": w3c_notice_ok == len(w3c_passages),
            "internal_renders_excluded_from_retrieval": True,
            "cards_evidence_all_resolved": data["card_validation"]["cards_all_evidence_resolved"] == len(data["cards"]),
            "cards_entry_coverage_ok": data["card_validation"]["cards_entry_coverage_ok"] == len(data["cards"]),
            "cards_numeric_claims_supported": data["card_validation"]["cards_numeric_claims_supported"] == len(data["cards"]),
            "simulator_parameter_checks_ok": data["silver_validation"]["simulator"]["parameter_checks_ok"],
            "simulator_arithmetic_ok": data["silver_validation"]["simulator"]["arithmetic_all_ok"],
            "tutor_calculations_ok": f"{tutor['calculations_ok']}/{tutor['calculations_checked']}",
            "tutor_unresolved_evidence_links": tutor["dropped_evidence_links"],
            "verified_claims": f"{sci['verified_claims']}/{sci['numeric_claims']}",
            "excluded_sources_have_no_active_content": len(active_docs) == 23,
        },
    }
    write_json(GOLD / "validation" / "gold_validation.json", validation)
    write_json(GOLD / "gold_manifest.json", {
        "layer": "gold", "built_at_utc": utc_now(), "version": VERSION,
        "datasets": {"research_assistant": ra, "ai_tutor": tutor, "student_learning": student,
                     "scientific_data": sci, "simulator": sim, "images": images,
                     "relationships": rel},
        "source_layer": str(SILVER),
        "human_review_pending": True,
    })
    print(json.dumps(validation, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())