"""Construct auditable search windows exclusively from Shahd's retrieval-eligible Gold list."""
import json
import re
from hashlib import sha256
from pathlib import Path

GOLD = Path(__file__).resolve().parents[2] / "data" / "last version chatbot" / "GOLD"
STOP = set("a an and are as at be by can could did do does for from has have how i in into is it its me of on or our that the their them these they this to us was we were what when which who why will with would you your".split())

def terms(text):
    return {word for word in re.findall(r"[a-z0-9]+", text.lower()) if word not in STOP}

def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]

def sentences(text):
    return [t.strip() for t in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9“\"(])|\n+", text) if t.strip()]

def windows(text):
    groups, group = [], []
    # Keep adjacent sentences together. Bound unusually long unpunctuated PDF lines as well.
    for sentence in sentences(text):
        for segment in re.findall(r"(?:\S+\s*){1,80}", sentence):
            if group and len((" ".join(group) + " " + segment).split()) > 85:
                groups.append(" ".join(group))
                group = []
            group.append(segment.strip())
    if group:
        groups.append(" ".join(group))
    return groups

def collect():
    research = GOLD / "research_assistant"
    bundle = rows(research / "retrieval_bundle.jsonl")
    full = {v["passage_id"]: v for v in rows(research / "passages.jsonl")}
    documents = {v["document_id"]: v for v in rows(research / "documents.jsonl")}
    records, passages, seen = [], [], set()
    tiers = {"public_use_permitted_attribution", "us_government_work_attribution",
             "license_attribution_required_no_modification"}
    for item in bundle:
        pid = item["passage_id"]
        p = full[pid]
        doc = documents[p["document_id"]]
        metadata = item["metadata"]
        if (pid in seen or p["rights_tier"] not in tiers or not p["required_notice"]
                or "flattened_pdf_table_or_figure_text" in p["quality_flags"]
                or sha256(p["text"].encode()).hexdigest() != p["text_sha256"]
                or not item["retrieval_text"].endswith("\n" + p["text"])
                or any(metadata[k] != p[k] for k in ("document_id", "locator", "title", "source_url", "rights_tier", "required_notice"))
                or doc["raw_sha256"] != p["verification"]["source_raw_sha256"]):
            raise ValueError(f"Invalid Gold provenance or eligibility for {pid}")
        seen.add(pid)
        fields = ("passage_id", "document_id", "title", "locator", "source_url", "license_url",
                  "required_notice", "institution", "text_sha256", "rights_tier")
        source = {name: p[name] for name in fields}
        source["text"] = p["text"]
        for excerpt in windows(p["text"]):
            records.append({"passage": len(passages), "text": excerpt})
        passages.append(source)
    if not passages or not records:
        raise ValueError("Empty Gold research bundle")
    return passages, records
