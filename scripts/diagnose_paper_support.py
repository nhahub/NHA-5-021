"""Development replay only. Measure correct paper vs correct passage vs exact excerpt."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from AI.rag.multilingual import EvidenceIndex, INDEX, REV, sha, normalize_arabic

PANEL = ROOT / 'AI/evaluations/2026-12-11/research-retrieval'


def evaluate(hits, targets, docs):
    expected = {t['passage_id'] for t in targets}
    return dict(document=int(any(h['document_id'] in {docs[t] for t in expected} for h in hits)),
                passage=int(any(h['passage_id'] in expected for h in hits)),
                excerpt=int(any(h['passage_id'] == t['passage_id'] and t['anchor'].casefold() in h['quote'].casefold()
                                for h in hits for t in targets)))


def run(cache, out):
    index = EvidenceIndex(cache)
    panel = (PANEL/'frozen-questions.json').read_bytes().replace(b'\r\n', b'\n')
    reference = json.loads((PANEL/'results.json').read_bytes())
    digest = hashlib.sha256(panel).hexdigest()
    if digest != reference['frozen']['questions_sha256'] or sha(INDEX) != reference['corpus_sha256']:
        raise ValueError('Question or index mismatch')
    docs = {p['passage_id']: p['document_id'] for p in index.passages}
    groups = defaultdict(list)
    for i, window in enumerate(index.windows):
        groups[window['passage']].append(i)
    centers = np.stack([index.vectors[g].mean(axis=0) for g in groups.values()])
    centers /= np.maximum(np.linalg.norm(centers, axis=1, keepdims=True), 1e-9)
    results, rows = {}, []
    for language in ['en', 'ar']:
        for q in json.loads(panel):
            prompt = q[language]
            vector = index.encoder.encode(['query: ' + prompt])[0]
            raw = index.vectors @ vector
            # Pool passage-level context without using target IDs in ranking.
            context = centers @ vector
            adjusted = raw.copy()
            for group, value in zip(groups.values(), context):
                adjusted[group] = (raw[group] + value) / 2
            arms = {'windows': raw, 'context': adjusted}
            if language == 'ar':
                alternate = index.encoder.encode(['query: ' + normalize_arabic(prompt)])[0]
                arms['dual_query'] = (raw + index.vectors @ alternate) / 2
            arms.update({k+'_neighbors':scores for k,scores in arms.items() if k != 'context'})
            for name, scores in arms.items():
                ranked = np.argsort(-scores, kind='stable')
                hits = index.from_ranking(ranked, 3, full_attribution=True, expand=name.endswith('_neighbors'))
                if name == 'dual_query_neighbors' and hits != index.contextual_evidence(prompt):
                    raise ValueError('Serving and evaluation results disagree')
                counts = results.setdefault(language+'_'+name, dict(n=0, document=0, passage=0, excerpt=0,
                                                                   unsupported=0, unsupported_with_hits=0))
                metrics = evaluate(hits, q['targets'], docs)
                if q['targets']:
                    counts['n'] += 1
                    counts['words'] = counts.get('words',0) + sum(len(h['quote'].split()) for h in hits)
                    for key, value in metrics.items():
                        counts[key] += value
                else:
                    counts['unsupported'] += 1
                    counts['unsupported_with_hits'] += int(bool(hits))
                rows.append(dict(language=language, id=q['id'], arm=name, **metrics,
                                 hit_ids=[h['passage_id'] for h in hits],
                                 hashes=[hashlib.sha256(h['quote'].encode()).hexdigest() for h in hits]))
    print(results, flush=True)
    out.write_text(json.dumps(dict(development_only=True, model=REV, corpus=sha(INDEX), questions=digest,
                                   results=results, rows=rows),indent=1)+'\n',encoding='utf-8')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('cache', type=Path)
    cli.add_argument('output', type=Path)
    args = cli.parse_args()
    run(args.cache, args.output)
