"""Paired English generation check on previously scored retrieval questions."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from AI.rag import assets, feed


def replay(args):
    if not feed.endpoint():
        raise RuntimeError('Configure the private local research feed first')
    assets.BASE = args.base
    from AI.rag.assistant import get_assistant
    model = get_assistant()
    panel = ROOT / 'AI/evaluations/2026-12-11/research-retrieval/frozen-questions.json'
    raw = panel.read_bytes().replace(b'\r\n', b'\n')
    out = dict(development_only=True, panel_sha256=hashlib.sha256(raw).hexdigest(), results={})
    for item in json.loads(raw):
        question = item['en']
        data = feed.request('evidence',question=question)
        if data is None:
            raise RuntimeError('Cannot verify live feed response')
        fresh = feed.citations(data)
        for arm, evidence in [('frozen',[]), ('with_feed',fresh)]:
            # Use one verified snapshot per query. Timings exclude fetching abstracts.
            with patch.object(feed,'evidence',return_value=evidence):
                start = perf_counter()
                reply = model.answer(question)
                elapsed = 1000*(perf_counter()-start)
            references = reply['citations']
            hit = any(ref['passage_id'] == t['passage_id'] and t['anchor'].casefold() in ref['quote'].casefold()
                      for ref in references for t in item['targets'])
            row = dict(id=item['id'],answerable=bool(item['targets']), status=reply['status'],
                       mode=reply.get('answer_mode'), candidates=len(evidence), anchor_hit=hit,
                       citation_ids=[r['passage_id'] for r in references],
                       answer_sha256=hashlib.sha256(reply['answer'].encode()).hexdigest(), compute_ms=round(elapsed,2))
            out['results'].setdefault(arm,[]).append(row)
    for arm,rows in out['results'].items():
        print(arm,sum(r['anchor_hit'] for r in rows),
              sum(r['status']=='answered' and r['answerable'] for r in rows),
              sum(r['status']=='insufficient_evidence' and not r['answerable'] for r in rows))
    args.output.write_text(json.dumps(out,indent=1)+'\n',encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base',type=Path)
    parser.add_argument('output',type=Path)
    replay(parser.parse_args())
