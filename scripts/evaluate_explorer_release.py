"""Score independent document retrieval and save real generated answers for evidence review."""
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from AI.rag.assistant import get_assistant

def evaluate():
    model = get_assistant()
    cases = json.loads((ROOT / "AI/rag/release_questions.json").read_text())
    source = {p["passage_id"]: p for p in model.search.passages}
    references = json.loads((ROOT / "AI/rag/release_expected_passages.json").read_text(encoding="utf8"))
    results = []
    for expected, questions in cases.items():
        for question in questions:
            top = []
            if expected != "unsupported":
                for idx, *_ in model.rank(question):
                    pid = model.search.passages[model.search.windows[idx]["passage"]]["passage_id"]
                    if pid not in top:
                        top.append(pid)
                    if len(top) == 3:
                        break
            response = model.answer(question)
            grounded = all(c["passage_id"] in source and c["quote"] in source[c["passage_id"]]["text"]
                           and c["source_url"] == source[c["passage_id"]]["source_url"] for c in response["citations"])
            reference = references[question] if expected != "unsupported" else []
            passage_rank = next((n for n, pid in enumerate(top, 1) if pid in reference), None)
            results.append(dict(passage_rank=passage_rank, reference=reference, question=question, expected=expected, top3=top,
                                hit=any(source[pid]["document_id"] == expected for pid in top),
                                citation_verified=grounded, answer=response))
    return results

if __name__ == "__main__":
    results = evaluate()
    Path(sys.argv[1]).write_text(json.dumps(results,indent=2),encoding="utf8")
    print("Expected passage at rank one:", sum(r["passage_rank"] == 1 for r in results))
    print("Expected passage in top three:", sum(r["passage_rank"] is not None for r in results))
    print("Top three source hits:",sum(r["hit"] for r in results),"/ 30; abstentions:",
          sum(r["answer"]["status"]=="insufficient_evidence" for r in results if r["expected"]=="unsupported"),"/ 10")
