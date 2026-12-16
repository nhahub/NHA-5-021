"""Offline BM25 and reciprocal rank fusion over the existing English Gold windows."""
from collections import Counter
from hashlib import sha256
import json
from math import log
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from AI.rag.corpus import STOP, collect

PANEL = ROOT / "AI/evaluations/2026-12-11/research-retrieval"


def tokens(text):
    return [w for w in re.findall(r"[^\W_]+", text.casefold()) if w not in STOP]


def ranker(text):
    bags = {key: Counter(tokens(value)) for key, value in text.items()}
    n = len(bags)
    avg = sum(sum(b.values()) for b in bags.values()) / n
    df = Counter(w for b in bags.values() for w in b)
    idf = {w: log(1 + (n - count + .5) / (count + .5)) for w, count in df.items()}
    penalty = {k: 1.2 * (.25 + .75 * sum(b.values()) / avg) for k, b in bags.items()}

    def rank(query):
        terms = sorted(set(tokens(query)) & df.keys())
        scores = {k: sum(idf[w] * b[w] * 2.2 / (b[w] + penalty[k]) for w in terms if w in b)
                  for k, b in bags.items()}
        return sorted((k for k in scores if scores[k]), key=lambda k: (-scores[k], k))
    return rank


def top3(keys):
    seen, order = set(), []
    for key in keys:
        if key[0] not in seen:
            seen.add(key[0])
            order.append(key)
            if len(order) == 3:
                break
    return order


def fuse(first, second):
    weights = Counter()
    for ranking in (first, second):
        for i, key in enumerate(ranking, 1):
            weights[key] += 1 / (60 + i)
    return top3(sorted(weights, key=lambda k: -weights[k]))


def main():
    questions = (PANEL / "frozen-questions.json").read_bytes().replace(b"\r\n", b"\n")
    history = json.loads((PANEL / "results.json").read_text(encoding="utf-8"))["frozen"]
    if sha256(questions).hexdigest() != history["questions_sha256"]:
        raise ValueError("Frozen panel changed")
    passages, windows = collect()
    text = {(passages[w["passage"]]["passage_id"], sha256(w["text"].encode()).hexdigest()): w["text"]
            for w in windows}
    rank = ranker(text)
    old = {(r["language"], r["id"]): r for r in history["rows"] if r["arm"] == "legacy_e5"}
    report = dict(questions_sha256=history["questions_sha256"], windows=len(windows), summary={}, rows=[])
    for lang in ("en", "ar"):
        for question in json.loads(questions):
            row = old[lang, question["id"]]
            dense = [(r["passage_id"], r["quote_sha256"]) for r in row["references"]]
            lexical = top3(rank(question[lang]))
            for method, hits in (("e5_replay", dense), ("bm25", lexical), ("rrf", fuse(dense, lexical))):
                match = next((i for i, k in enumerate(hits, 1)
                              if any(k[0] == t["passage_id"] and t["anchor"].casefold() in text[k].casefold()
                                     for t in question["targets"])), None)
                if any(k not in text for k in hits) or method == "e5_replay" and match != row["anchor_rank"]:
                    raise ValueError("Evidence replay mismatch")
                stats = report["summary"].setdefault(lang + "_" + method,
                    dict(answerable=0, hits=0, unsupported=0, controls_with_candidates=0))
                if question["targets"]:
                    stats["answerable"] += 1
                    stats["hits"] += int(bool(match))
                else:
                    stats["unsupported"] += 1
                    stats["controls_with_candidates"] += int(bool(hits))
                report["rows"].append([lang, question["id"], method, match, len(hits)])
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
