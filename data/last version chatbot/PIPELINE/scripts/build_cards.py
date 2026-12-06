"""Phase E: build validated student knowledge cards.

The 12 project-authored cards keep their wording. This phase adds source citations,
remapped evidence IDs, entry terminology and verified numeric claims, then checks
that every retained evidence passage is a real Silver passage with matching text.

Usage: python PIPELINE/scripts/build_cards.py
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nvip_common import SILVER, source_root, sha256_text, utc_now, write_csv, write_json, write_jsonl

NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?%?")
STOP = set("the a an of to and or in on for with is are be as by from that this it its at not no "
           "can could should would may might have has do does how what why when where which who".split())


def load_cards() -> list[dict]:
    return [json.loads(line) for line in
            (source_root() / "student" / "learning_cards.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()]


def load_crosswalk() -> dict[str, str]:
    rows = list(csv.DictReader(open(SILVER / "provenance" / "passage_crosswalk.csv", encoding="utf-8")))
    return {r["old_passage_id"]: r["new_passage_id"] for r in rows if r["new_passage_id"]}


def load_silver() -> tuple[dict[str, dict], dict[str, dict]]:
    docs = {d["document_id"]: d for d in
            (json.loads(line) for line in (SILVER / "documents" / "documents.jsonl").read_text(encoding="utf-8").splitlines() if line.strip())}
    passages = {p["passage_id"]: p for p in
                (json.loads(line) for line in (SILVER / "passages" / "passages.jsonl").read_text(encoding="utf-8").splitlines() if line.strip())}
    return docs, passages


def normalize_number(value: str) -> str:
    return value.replace(",", "").rstrip("%")


def numeric_claims(answer: str, evidence_texts: list[tuple[str, str]]) -> list[dict]:
    claims = []
    for match in NUMBER_RE.finditer(answer):
        raw = match.group(0)
        norm = normalize_number(raw)
        supporting = [pid for pid, text in evidence_texts if norm in text.replace(",", "")]
        context = answer[max(0, match.start() - 45): match.end() + 45].strip()
        claims.append({"value": raw, "context": context,
                       "supported": bool(supporting), "source_passage_ids": supporting})
    return claims


def token_set(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z][a-z\-]{3,}", text.lower()) if w not in STOP}


def relevance_score(query: set[str], passage_text: str) -> int:
    text = passage_text.lower().replace("-", " ")
    return sum(1 for term in query if term.replace("-", " ") in text)


def pick_supporting(doc_id: str, query: set[str], by_doc: dict[str, list[dict]],
                    already: list[str], limit: int = 3) -> list[str]:
    ranked = sorted(by_doc.get(doc_id, []),
                    key=lambda p: (-relevance_score(query, p["text"]), abs(p["word_count"] - 120)))
    picked = []
    for p in ranked:
        if p["passage_id"] in already or p["passage_id"] in picked:
            continue
        if relevance_score(query, p["text"]) == 0:
            break
        picked.append(p["passage_id"])
        if len(picked) >= limit:
            break
    return picked


def main() -> int:
    cfg = json.loads((Path(__file__).resolve().parents[1] / "configs" / "new_cards.json").read_text(encoding="utf-8"))
    cards = load_cards()
    docs, passages = load_silver()
    mapping = load_crosswalk()
    by_doc: dict[str, list[dict]] = {}
    for p in passages.values():
        if p.get("is_canonical", True) and p.get("retrieval_eligible"):
            by_doc.setdefault(p["document_id"], []).append(p)

    out, index, issues = [], [], []
    for card in cards:
        lesson = card["lesson_id"]
        entry_terms = cfg["cards"][lesson]["entry_terms"]
        extension_terms = cfg["cards"][lesson].get("card_vocabulary_not_in_source", [])
        old_ids = list(card.get("evidence_passage_ids") or [])
        new_ids, unmapped, deduplicated = [], [], []
        for old in old_ids:
            new = mapping.get(old)
            if new and new in passages:
                if new not in new_ids:
                    new_ids.append(new)
                else:
                    deduplicated.append(old)
            else:
                unmapped.append(old)

        query = token_set(" ".join([card["question"], card["student_explanation"]] + entry_terms + extension_terms))
        added = pick_supporting(card.get("source_document_id", ""), query, by_doc, new_ids)
        new_ids.extend(added)

        evidence_texts = [(pid, passages[pid]["text"]) for pid in new_ids]
        combined = " ".join(t for _, t in evidence_texts).lower().replace("-", " ")
        terms = []
        for term in entry_terms:
            count = combined.count(term.lower().replace("-", " "))
            terms.append({"term": term, "found_in_evidence": count > 0, "occurrences": count})

        claims = numeric_claims(card["student_explanation"], evidence_texts)
        sources = []
        for pid in new_ids:
            p = passages[pid]
            if any(s["passage_id"] == pid for s in sources):
                continue
            sources.append({
                "passage_id": pid,
                "document_id": p["document_id"],
                "title": p["title"],
                "locator": p["locator"],
                "source_url": p["source_url"],
                "citation_url": p["citation_url"],
                "text_sha256": p["text_sha256"],
                "rights_tier": p["rights_tier"],
                "required_notice": p.get("required_notice", ""),
            })

        sha_ok = all(sha256_text(passages[pid]["text"]) == passages[pid]["text_sha256"] for pid in new_ids)
        coverage = round(sum(t["found_in_evidence"] for t in terms) / len(terms), 3) if terms else 1.0
        checks = {
            "evidence_ids_resolved": bool(new_ids) and all(pid in passages for pid in new_ids),
            "legacy_ids_dropped_as_site_navigation": len(unmapped),
            "evidence_text_sha_match": sha_ok,
            "numeric_claims_supported": all(c["supported"] for c in claims),
            "entry_term_coverage": coverage,
            "entry_term_coverage_ok": coverage >= 0.9,
        }
        if not checks["evidence_ids_resolved"]:
            issues.append({"card_id": lesson, "issue": "no_resolved_evidence"})
        if not checks["numeric_claims_supported"]:
            issues.append({"card_id": lesson, "issue": "unsupported_numeric_claim",
                           "detail": [c for c in claims if not c["supported"]]})
        if not checks["entry_term_coverage_ok"]:
            issues.append({"card_id": lesson, "issue": "entry_terms_missing",
                           "detail": [t["term"] for t in terms if not t["found_in_evidence"]]})

        record = {
            "card_id": lesson,
            "lesson_id": lesson,
            "question": card["question"],
            "answer": card["student_explanation"],
            "level": card.get("level", "introductory"),
            "language": card.get("language", "en"),
            "content_origin": card.get("content_origin", "project_authored_source_grounded_summary"),
            "authoring_rule": "Project-authored paraphrase; source passages are embedded verbatim in Silver and are not rewritten.",
            "source_document_id": card.get("source_document_id"),
            "evidence_passage_ids": new_ids,
            "evidence_passage_ids_original": old_ids,
            "unmapped_evidence_ids": unmapped,
            "deduplicated_evidence_ids": deduplicated,
            "evidence_passages": sources,
            "entry_terms": terms,
            "card_vocabulary_not_in_source": extension_terms,
            "vocabulary_note": ("Card wording is retained. Extension terms are learner-facing paraphrase vocabulary that "
                                "does not occur in the cited source text; they are not presented as source terminology.") if extension_terms else "",
            "numeric_claims": claims,
            "checks": checks,
            "review_status": "machine_validated_scientific_review_pending",
        }
        out.append(record)
        index.append({"card_id": lesson, "question": card["question"], "source_document_id": record["source_document_id"],
                      "evidence_passages": len(new_ids), "unmapped_evidence_ids": len(unmapped),
                      "entry_term_coverage": coverage, "numeric_claims": len(claims),
                      "numeric_claims_supported": sum(c["supported"] for c in claims),
                      "evidence_text_sha_match": sha_ok})

    out_dir = SILVER / "educational_content"
    write_jsonl(out_dir / "knowledge_cards.jsonl", out)
    write_csv(out_dir / "knowledge_cards_index.csv", index)
    summary = {
        "generated_at_utc": utc_now(),
        "cards": len(out),
        "evidence_links": sum(len(c["evidence_passage_ids"]) for c in out),
        "unmapped_evidence_links": sum(len(c["unmapped_evidence_ids"]) for c in out),
        "deduplicated_evidence_links": sum(len(c["deduplicated_evidence_ids"]) for c in out),
        "cards_all_evidence_resolved": sum(c["checks"]["evidence_ids_resolved"] for c in out),
        "cards_numeric_claims_supported": sum(c["checks"]["numeric_claims_supported"] for c in out),
        "cards_entry_coverage_ok": sum(c["checks"]["entry_term_coverage_ok"] for c in out),
        "mean_entry_term_coverage": round(sum(c["checks"]["entry_term_coverage"] for c in out) / len(out), 3),
        "extension_terms_not_in_source": sum(len(c["card_vocabulary_not_in_source"]) for c in out),
        "issues": issues,
    }
    write_json(SILVER / "validation" / "knowledge_cards_validation.json", summary)
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())