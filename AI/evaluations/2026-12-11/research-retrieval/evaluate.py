"""Replay the native research retrieval and score a frozen bilingual panel offline."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import platform
from statistics import median
import sys
from time import perf_counter
from unittest.mock import patch

import numpy as np
import onnxruntime as ort

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from AI import guide
from AI.rag.corpus import GOLD, collect, rows as read_jsonl
from AI.rag.multilingual import ASSETS, INDEX, MODEL, REV, get_index, sha

DEVELOPMENT = ROOT / "AI/evaluations/2026-12-07/bilingual-questions.json"
FROZEN = Path(__file__).with_name("frozen-questions.json")
FROZEN_SHA256 = "302d6a30b673620f92acc7dc829b536982df4fdd5c0d47b6e3f839dcf7ab1ddc"
HANDBOOK = "NASA_BVAD_2022"
CITATION_FIELDS = ("document_id", "title", "source_url", "locator", "required_notice")


def question_set_hash(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def measure(call, *args):
    start = perf_counter()
    result = call(*args)
    return result, round((perf_counter() - start) * 1000, 2)


def unique_windows(scores, groups):
    order = np.argsort(-scores, kind="stable")
    best = {int(group[np.argmax(scores[group])]) for group in groups}
    return [i for i in order if i in best]


def development_ablations(index, question):
    raw_query = index.encoder.encode(["query: " + question])[0]
    ranker = index.arabic_ranker
    raw = unique_windows(index.vectors @ raw_query, ranker.window_groups)
    centered = unique_windows(ranker.window_vectors @ raw_query, ranker.window_groups)
    return {
        "distinct_e5": (index.from_ranking(raw, 3), None),
        "centered_distinct_e5": (index.from_ranking(centered, 3), None),
        "ranker_without_normalization": (index.from_ranking(ranker.rank(raw_query), 3), None),
    }


def cite(citation, gold, *, needs_license, needs_institution):
    passage_id = citation["passage_id"]
    source = gold[passage_id]
    fields = CITATION_FIELDS
    if needs_license:
        fields += ("license_url",)
    if needs_institution:
        fields += ("institution",)
    quote = citation["quote"]
    if not quote or quote not in source["text"] or any(citation[k] != source[k] for k in fields):
        raise ValueError(f"Citation differs from Gold for {passage_id}")
    return {
        "document_id": source["document_id"],
        "passage_id": passage_id,
        "quote_sha256": hashlib.sha256(quote.encode()).hexdigest(),
    }


def audit_index(index, gold):
    passages, windows = collect()
    if index.passages != passages or index.windows != windows:
        raise ValueError("Index differs from the verified Gold passages or windows")
    for window in index.windows:
        passage = index.passages[window["passage"]]
        cite({**passage, "quote": window["text"]}, gold, needs_license=True, needs_institution=True)


def anchor_matches(citation, targets):
    return any(
        citation["passage_id"] == t["passage_id"] and t["anchor"].casefold() in citation["quote"].casefold()
        for t in targets
    )


def evaluate_case(case, language, index, gold, development):
    question = case[language]
    targets = case.get("targets")
    expected = case["expected"] if development else sorted({gold[t["passage_id"]]["document_id"] for t in targets})
    results = {
        "legacy_e5": measure(index.evidence, question),
        "native": measure(guide.evidence, {"question": question, "language": language}),
    }
    if language == "ar":
        with patch.dict(os.environ, NVIP_ARABIC_RETRIEVAL_PILOT="1"):
            results["arabic_pilot"] = measure(guide.evidence, {"question": question, "language": language})
        if results["legacy_e5"][0] != [
            {key: value for key, value in ref.items() if key not in ("license_url", "institution")}
            for ref in results["native"][0]
        ]:
            raise ValueError("Default Arabic endpoint differs from the legacy ranking or original citation fields")
        if development:
            results.update(development_ablations(index, question))

    rows = []
    for arm, (citations, elapsed) in results.items():
        serving = arm in ("native", "arabic_pilot")
        references = [cite(c, gold, needs_license=serving, needs_institution=serving and language == "ar") for c in citations]
        docs = [ref["document_id"] for ref in references]
        if arm == "arabic_pilot" and (len(docs) > 3 or len(docs) != len(set(docs))):
            raise ValueError("Arabic pilot evidence must use at most three distinct documents")
        document_rank = next((rank for rank, doc in enumerate(docs, 1) if doc in expected), None)
        anchor_rank = (
            next((rank for rank, c in enumerate(citations, 1) if anchor_matches(c, targets)), None)
            if targets else None
        )
        rows.append(dict(id=case["id"], language=language, arm=arm, expected=expected,
                         document_rank=document_rank, anchor_rank=anchor_rank, ms=elapsed, references=references))
    return rows


def summarize(rows, development):
    summaries = []
    for language, arm in dict.fromkeys((row["language"], row["arm"]) for row in rows):
        selected = [r for r in rows if (r["language"], r["arm"]) == (language, arm)]
        supported = [r for r in selected if r["expected"]]
        unsupported = [r for r in selected if not r["expected"]]
        measurements = [r["ms"] for r in supported if r["ms"] is not None]
        item = dict(language=language, arm=arm, answerable=len(supported), unsupported=len(unsupported),
                    doc_top1=sum(r["document_rank"] == 1 for r in supported),
                    doc_top3=sum(r["document_rank"] is not None for r in supported),
                    handbook_in_top3=sum(any(c["document_id"] == HANDBOOK for c in r["references"]) for r in supported),
                    repeated_document=sum(len({c["document_id"] for c in r["references"]}) < len(r["references"]) for r in supported),
                    unsupported_with_candidates=sum(bool(r["references"]) for r in unsupported),
                    citation_count=sum(len(r["references"]) for r in selected))
        if not development:
            item.update(anchor_top1=sum(r["anchor_rank"] == 1 for r in supported),
                        anchor_top3=sum(r["anchor_rank"] is not None for r in supported))
        if measurements:
            item["median_ms"] = round(median(measurements), 2)
        summaries.append(item)
    return summaries


def evaluate_panel(path, index, gold, *, development):
    cases = json.loads(path.read_bytes())
    if not development:
        windows_by_passage = {}
        for window in index.windows:
            pid = index.passages[window["passage"]]["passage_id"]
            windows_by_passage.setdefault(pid, []).append(window)
        for case in cases:
            for target in case["targets"]:
                if not any(
                    target["anchor"].casefold() in window["text"].casefold()
                    for window in windows_by_passage[target["passage_id"]]
                ):
                    raise ValueError(f"Expected anchor is missing from indexed windows for {case['id']}")
    rows = [
        row for language in ("en", "ar") for case in cases
        for row in evaluate_case(case, language, index, gold, development)
    ]
    return dict(questions_sha256=question_set_hash(path), summary=summarize(rows, development), rows=rows)


def evaluate(cache):
    ort.disable_telemetry_events()
    if question_set_hash(FROZEN) != FROZEN_SHA256:
        raise ValueError("Frozen question panel checksum mismatch")
    directory = str(cache.resolve())
    os.environ["NVIP_MULTILINGUAL_INDEX"] = directory
    os.environ["NVIP_ARABIC_RETRIEVAL_PILOT"] = "0"
    index = get_index(directory)
    gold = {p["passage_id"]: p for p in read_jsonl(GOLD / "research_assistant/passages.jsonl")}
    audit_index(index, gold)
    index.evidence("Kepler telescope")
    with patch.dict(os.environ, NVIP_ARABIC_RETRIEVAL_PILOT="1"):
        guide.evidence({"question": "كيف يعمل التلسكوب؟", "language": "ar"})
    guide.evidence({"question": "كيف يعمل التلسكوب؟", "language": "ar"})
    guide.evidence({"question": "How does a telescope work?", "language": "en"})
    counts = Counter(index.passages[w["passage"]]["document_id"] for w in index.windows)

    return {
        "corpus_sha256": sha(INDEX),
        "vectors_sha256": sha(cache / "nvip-research-vectors.npy"),
        "gold_files_sha256": {
            name: sha(GOLD / "research_assistant" / name)
            for name in ("documents.jsonl", "passages.jsonl", "retrieval_bundle.jsonl")
        },
        "english_model_manifest_sha256": sha(INDEX.with_name("manifest.json")),
        "evaluator_sha256": sha(Path(__file__)),
        "retrieval_code_sha256": sha(ROOT / "AI/rag/multilingual.py"),
        "guide_sha256": sha(ROOT / "AI/guide.py"),
        "model": MODEL,
        "revision": REV,
        "model_files": ASSETS,
        "runtime": {"python": platform.python_version(), "onnxruntime": ort.__version__, "numpy": np.__version__},
        "documents": len(counts),
        "passages": len(index.passages),
        "audited_windows": len(index.windows),
        "handbook_windows": counts[HANDBOOK],
        "development": evaluate_panel(DEVELOPMENT, index, gold, development=True),
        "frozen": evaluate_panel(FROZEN, index, gold, development=False),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="Existing checksum-verified E5 cache")
    parser.add_argument("report", type=Path, help="Path for the machine-readable results")
    args = parser.parse_args()
    report = evaluate(args.cache)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    for panel in ("development", "frozen"):
        print(panel, json.dumps(report[panel]["summary"], ensure_ascii=False), flush=True)

