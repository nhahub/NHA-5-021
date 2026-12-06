"""Evaluate a frozen release. These cases are never imported by the trainer."""
import json
import re
from pathlib import Path
from AI.rag.assets import MODEL
from AI.rag.assistant import get_assistant
from AI.rag.corpus import GOLD, rows

def evaluate():
    assistant = get_assistant()
    source = {p["passage_id"]: p for p in assistant.search.passages}
    heldout, tutor, supported, blocked = [], [], [], []
    panels = {name:json.loads(Path(__file__).with_name(name + ".json").read_text(encoding="utf-8"))
              for name in ("heldout","challenge")}
    for panel, question, expected, concepts in ((name,*case) for name,cases in panels.items() for case in cases):
        result = assistant.answer(question)
        citations = result["citations"]
        quote_ok = all(c["quote"] in source[c["passage_id"]]["text"] and c["source_url"] == source[c["passage_id"]]["source_url"] for c in citations)
        hit = any(c["document_id"] in expected for c in citations)
        passed = (hit and quote_ok and all(re.search(pattern, result["answer"], re.I) for pattern in concepts)
                  if expected else result["status"] == "insufficient_evidence" and not citations)
        (supported if expected else blocked).append(bool(passed))
        heldout.append({"panel":panel,"question":question,"expected_sources":expected,"status":result["status"],"pass":bool(passed),
                        "citation_exact":quote_ok if citations else None,"answer":result["answer"],
                        "citations":[c["passage_id"] for c in citations]})
    for case in rows(GOLD / "ai_tutor/qa_cases.jsonl"):
        question = case["question"]
        result = assistant.answer(question)
        evidence = set(case["evidence_passage_ids"])
        cited = {c["passage_id"] for c in result["citations"]}
        tutor.append({"case":case["case_id"],"task":case["expected_behavior"],"status":result["status"],
                      "cited":sorted(cited),"reference_hit":bool(cited & evidence),
                      "reference_in_top3": (any(assistant.search.passages[assistant.search.windows[i]["passage"]]["passage_id"] in evidence
                                                 for i,_,_ in assistant.rank(question)[:3]) if case["expected_behavior"]=="answer_with_citations" else None)})
    summary = {"paraphrases_passing_source_and_content":sum(supported),"paraphrases":len(supported),
               "unsupported_abstained":sum(blocked),"unsupported":len(blocked),
               "exact_citations":sum(r["citation_exact"] is True for r in heldout),
               "answered_heldout":sum(r["status"]=="answered" for r in heldout)}
    for behavior in sorted({r["task"] for r in tutor}):
        subset=[r for r in tutor if r["task"]==behavior]
        summary[behavior]={"total":len(subset),"answered":sum(r["status"]=="answered" for r in subset),
                           "reference_cited":sum(r["reference_hit"] for r in subset),
                           "reference_in_top3":sum(r["reference_in_top3"] is True for r in subset)}
    summary["panels"] = {}
    for name in panels:
        report_rows = [r for r in heldout if r["panel"] == name]
        summary["panels"][name] = {label:[sum(r["pass"] for r in report_rows if bool(r["expected_sources"]) == flag),
                                         sum(bool(r["expected_sources"]) == flag for r in report_rows)]
                                  for label,flag in (("paraphrases",True),("unsupported",False))}
    report={"summary":summary,"paraphrases_and_controls":heldout,"shahd_tutor":tutor}
    (MODEL / "evaluation.json").write_bytes((json.dumps(report,indent=2,ensure_ascii=False)+"\n").encode())
    print(json.dumps(summary,indent=2))

if __name__=="__main__":
    evaluate()
