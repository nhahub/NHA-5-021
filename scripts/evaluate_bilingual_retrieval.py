"""Evaluate document retrieval independently of generated answers and export fixed evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from AI.rag.multilingual import ASSETS, INDEX, MODEL, REV, EvidenceIndex, sha


def evaluate(args):
    index=EvidenceIndex(args.cache,build=args.build)
    vectorizer=TfidfVectorizer(sublinear_tf=True)
    matrix=vectorizer.fit_transform(index.texts)
    rows=[]
    packs=[]
    for case in json.loads(args.questions.read_bytes()):
        for lang in ("en","ar"):
            question=case[lang]
            start=time.perf_counter()
            lexical_score=(matrix @ vectorizer.transform([question]).T).toarray().ravel()
            lexical=index.from_ranking(np.argsort(-lexical_score,kind="stable")[lexical_score[np.argsort(-lexical_score,kind="stable")]>0],3)
            lex_ms=(time.perf_counter()-start)*1000
            start=time.perf_counter()
            dense=index.evidence(question)
            dense_ms=(time.perf_counter()-start)*1000
            for arm,refs,ms in (("lexical",lexical,lex_ms),("multilingual",dense,dense_ms)):
                ids=[c["document_id"] for c in refs]
                expected=set(case["expected"])
                rows.append(dict(id=case["id"],language=lang,arm=arm,ms=round(ms,2),expected=sorted(expected),documents=ids,
                                 top1=ids[0] in expected if expected and ids else False,
                                 top3=bool(expected.intersection(ids))))
            packs.append(dict(id=case["id"],language=lang,question=question,answerable=bool(case["expected"]),evidence=dense))
    summary=[]
    for lang in ("en","ar"):
        for arm in ("lexical","multilingual"):
            eligible=[r for r in rows if r["language"]==lang and r["arm"]==arm and r["expected"]]
            summary.append(dict(language=lang,arm=arm,answerable=len(eligible),top1=sum(r["top1"] for r in eligible),
                                top3=sum(r["top3"] for r in eligible),median_ms=float(np.median([r["ms"] for r in eligible]))))
    args.packs.write_text(json.dumps(packs,ensure_ascii=False),encoding="utf-8")
    args.report.write_text(json.dumps(dict(protocol="Document hit at ranks 1 and 3 on aligned English/Arabic questions. Related documents do not establish claim support.",
           corpus_sha256=sha(INDEX),questions_sha256=sha(args.questions),fixed_evidence_sha256=sha(args.packs),model=MODEL,
           revision=REV,model_files=ASSETS,passages=len(index.passages),windows=len(index.windows),summary=summary,rows=rows),indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(summary,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ("cache","questions","report","packs"): parser.add_argument(n,type=Path)
    parser.add_argument("--build",action="store_true")
    evaluate(parser.parse_args())
