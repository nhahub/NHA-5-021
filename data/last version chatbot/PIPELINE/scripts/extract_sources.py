"""Phase B: extract raw HTML/PDF into normalized intermediate documents."""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nvip_common import (PROCESSED, read_existing_documents_meta, sha256_file,
                         source_root, utc_now, write_csv, write_json, write_jsonl)

from bs4 import BeautifulSoup
import pymupdf

EXTRACTION_VERSION = "nvip-extract-v1.0"
WORD_RE = re.compile(r"[a-z0-9]+")


def clean_text(text: str) -> str:
    lines = [re.sub(r"[ \t\u00a0]+", " ", line).strip() for line in text.splitlines()]
    out, blank = [], False
    for line in lines:
        if line:
            out.append(line)
            blank = False
        elif not blank:
            out.append("")
            blank = True
    return "\n".join(out).strip()


def html_segments(path: Path) -> tuple[str, list[dict], list[list[list[str]]]]:
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="replace"), "lxml")
    title = soup.title.get_text(strip=True) if soup.title else path.stem
    container = soup.select_one("main") or soup.select_one("article") or soup.body or soup
    # Drop script/style/nav/footer noise even when nested in main.
    for tag in container.select("script, style, noscript, nav, footer, form"):
        tag.decompose()
    text = clean_text(container.get_text("\n"))
    tables = []
    for table in container.find_all("table"):
        rows = []
        for tr in table.find_all("tr"):
            cells = [clean_text(c.get_text(" ", strip=True)) for c in tr.find_all(["th", "td"])]
            if any(cells):
                rows.append(cells)
        if rows:
            tables.append(rows)
    return title, [{"locator": "HTML main content", "pdf_page_1based": None, "text": text}], tables


def pdf_segments(path: Path) -> tuple[str, list[dict], list[str]]:
    doc = pymupdf.open(str(path))
    segments, warnings = [], []
    for number, page in enumerate(doc, start=1):
        text = clean_text(page.get_text("text") or "")
        if not text:
            warnings.append(f"page {number}: no extractable text")
        segments.append({"locator": f"PDF page {number}", "pdf_page_1based": number, "text": text})
    title = (doc.metadata or {}).get("title") or path.stem
    doc.close()
    return str(title), segments, warnings


def word_count(segments: list[dict]) -> int:
    return sum(len(s["text"].split()) for s in segments)


def token_bag(text: str) -> Counter:
    return Counter(WORD_RE.findall(text.lower()))


def containment(needle: Counter, hay: Counter) -> float:
    total = sum(needle.values())
    if not total:
        return 1.0
    return sum(min(c, hay[w]) for w, c in needle.items()) / total


def main() -> int:
    src = source_root()
    out_dir = PROCESSED / "extracted_documents"
    table_dir = PROCESSED / "extracted_tables"
    log_dir = PROCESSED / "extraction_logs"
    for folder in (out_dir, table_dir, log_dir):
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*"):
            if old.is_file():
                old.unlink()

    meta = read_existing_documents_meta()
    manifest = json.loads((src / "source_manifest.json").read_text(encoding="utf-8"))
    prepared = [r for r in manifest["records"] if r["status"] == "prepared"]

    extraction_log = []
    comparisons = []
    for rec in prepared:
        doc_id = rec["document_id"]
        raw_path = src / rec["raw_path"]
        raw_hash = sha256_file(raw_path)
        warnings: list[str] = []
        tables: list[list[list[str]]] = []
        if raw_path.suffix.lower() == ".pdf":
            title, segments, warnings = pdf_segments(raw_path)
            method = "pymupdf_text_per_page"
        else:
            title, segments, tables = html_segments(raw_path)
            method = "beautifulsoup_main_content"
        if raw_hash != rec.get("raw_sha256"):
            warnings.append("raw SHA-256 differs from source manifest")

        digits = ""
        for seg in segments:
            n = seg["pdf_page_1based"]
            if n is None:
                digits = ""
                break
        doc = {
            "document_id": doc_id,
            "title": title,
            "source_url": rec.get("final_url") or rec.get("requested_url"),
            "raw_path": rec["raw_path"],
            "raw_sha256": raw_hash,
            "extraction_method": method,
            "extraction_version": EXTRACTION_VERSION,
            "extracted_at_utc": utc_now(),
            "page_count": len(segments) if raw_path.suffix.lower() == ".pdf" else None,
            "word_count": word_count(segments),
            "segments": segments,
        }
        write_json(out_dir / f"{doc_id}.json", doc)

        for index, rows in enumerate(tables, start=1):
            with open(table_dir / f"{doc_id}__table{index}.csv", "w", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerows(rows)

        for warning in warnings:
            extraction_log.append({"document_id": doc_id, "level": "warning", "message": warning})
        extraction_log.append({
            "document_id": doc_id,
            "level": "info",
            "message": f"{method}: {len(segments)} segment(s), {doc['word_count']} words, {len(tables)} HTML table(s)",
        })

        old = meta.get(doc_id, {})
        old_text = " ".join(s.get("text", "") for s in old.get("segments", []))
        new_text = " ".join(s["text"] for s in segments)
        new_bag, old_bag = token_bag(new_text), token_bag(old_text)
        comparisons.append({
            "document_id": doc_id,
            "extension": raw_path.suffix.lower(),
            "preexisting_word_count": old.get("word_count", 0),
            "extracted_word_count": doc["word_count"],
            "preexisting_page_count": old.get("page_count", ""),
            "extracted_page_count": doc["page_count"] if doc["page_count"] is not None else "",
            "preexisting_segments": len(old.get("segments", [])),
            "extracted_segments": len(segments),
            "new_words_found_in_preexisting": round(containment(new_bag, old_bag), 4),
            "preexisting_words_found_in_new": round(containment(old_bag, new_bag), 4),
            "extraction_warnings": len(warnings),
        })

    write_jsonl(log_dir / "extraction_log.jsonl", extraction_log)
    write_csv(log_dir / "reconciliation.csv", comparisons)
    summary = {
        "generated_at_utc": utc_now(),
        "documents_extracted": len(prepared),
        "documents_with_warnings": len({e["document_id"] for e in extraction_log if e["level"] == "warning"}),
        "total_extracted_words": sum(c["extracted_word_count"] for c in comparisons),
        "total_preexisting_words": sum(c["preexisting_word_count"] for c in comparisons),
        "mean_new_to_preexisting_containment": round(
            sum(c["new_words_found_in_preexisting"] for c in comparisons) / len(comparisons), 4),
        "mean_preexisting_to_new_containment": round(
            sum(c["preexisting_words_found_in_new"] for c in comparisons) / len(comparisons), 4),
        "note": "Text extraction changes whitespace and layout. Containment below 1.0 shows where the "
                "pre-existing reader kept content our main-content extractor dropped (or vice versa). "
                "Pre-existing passage text is retained in Silver for chunk-level provenance.",
    }
    write_json(log_dir / "reconciliation_summary.json", summary)
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
