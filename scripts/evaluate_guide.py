"""Replay navigation and the shipped evidence endpoint with fixed bilingual questions."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from AI import guide
from AI.rag.discovery import knowledge


# Functional examples, reviewed with the real route catalog. These are regression tests.
NAVIGATION = [
    ("student", "compare", "Can I upload two satellite images?", "فين أقارن صورتين للأرض؟"),
    ("student", "gallery", "Show me the satellite gallery", "عايز معرض صور الأقمار الصناعية"),
    ("student", "catalog", "Browse planet candidates", "فين فهرس الكواكب المرشحة؟"),
    ("student", "student", "Open the lunar mission simulator", "افتح محاكي المهمات القمرية"),
    ("researcher", "lightcurves", "Where can I plot stellar brightness over time?", "أين أفتح منحنى الضوء للنجم؟"),
    ("researcher", "workspace", "Message my colleague", "عايز أبعت رسالة لزميلي"),
    ("researcher", "priority", "How do I rank a candidate for follow-up?", "كيف أرتب المرشحين حسب الأولوية؟"),
    ("researcher", "papers", "Where can I compare research papers?", "فين أقارن أوراق البحث؟"),
    ("researcher", "analytics", "Open scientific analytics", "اعرض التحليلات العلمية"),
    ("researcher", "builder", "I want to build a dashboard", "عايز أبني لوحة معلومات"),
    ("researcher", "assistant", "Open the assistant for a cited answer", "أريد إجابة بمراجع من المساعد"),
    ("student", "hub", "Go to the home hub", "ارجع للرئيسية"),
    ("student", None, "Can I open private workspaces?", "هل أقدر أفتح مساحة الباحثين؟"),
    ("student", None, "Open the light curve lab", "افتح مختبر منحنيات الضوء"),
]


def navigation():
    by_language = {}
    for language, column in (("en", 2), ("ar", 3)):
        rows = []
        for case in NAVIGATION:
            role, expected = case[:2]
            _, response = guide.answer(role, {"tool": "navigate", "question": case[column], "language": language})
            passed = (response["route_key"] == expected and
                      response["status"] == ("answered" if expected else "unavailable"))
            rows.append(dict(role=role, question=case[column], expected=expected, actual=response["route_key"],
                             status=response["status"], passed=passed))
        by_language[language] = dict(correct=sum(row["passed"] for row in rows), cases=len(rows), rows=rows)
    return by_language


def serving_retrieval():
    cases = json.loads((ROOT / "AI/evaluations/2026-12-07/bilingual-questions.json").read_bytes())
    result = {}
    for lang in ("en", "ar"):
        rows = []
        for case in cases:
            status, found = knowledge({"q": case[lang], "limit": "3"})
            if status != 200:
                raise RuntimeError(f"Knowledge route returned {status}")
            ids = [r["documentId"] for r in found["results"]]
            expected = set(case["expected"])
            rows.append(dict(id=case["id"], answerable=bool(expected), returned=ids,
                             hit=bool(expected.intersection(ids)) if expected else None))
        result[lang] = dict(top3=sum(r["hit"] is True for r in rows),
                            answerable=sum(r["answerable"] for r in rows), rows=rows)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["navigation", "retrieval"])
    parser.add_argument("output", type=Path)
    opts = parser.parse_args()
    measured = navigation() if opts.mode == "navigation" else serving_retrieval()
    opts.output.write_bytes((json.dumps(measured, ensure_ascii=False, indent=2) + "\n").encode())
    print({lang: {k:v for k,v in row.items() if k != "rows"} for lang,row in measured.items()})
