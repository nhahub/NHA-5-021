#!/usr/bin/env python3
"""Validate the actual SH-01 files, provenance, citations, UI availability and arithmetic.

This verifies dataset integrity. It does not evaluate an LLM, scientific accuracy,
accessibility compliance or the completeness of a lunar mission design.
"""
import argparse
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def load(path):
    return json.loads(path.read_text(encoding='utf-8'))

def load_lines(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,required=True)
    args=parser.parse_args()
    data=args.data.resolve()
    checks=[]
    def check(name,condition,details):
        checks.append({'check':name,'passed':bool(condition),'details':details})
    manifest=load(data/'source_manifest.json')
    records={r['document_id']:r for r in manifest['records']}
    check('unique source identifiers',len(records)==len(manifest['records']),len(records))
    prepared=[r for r in records.values() if r['status']=='prepared']
    check('representative real downloaded sources',len(prepared)>=3,len(prepared))
    check('no unresolved active retrieval failures',not any(r['status']=='failed' for r in records.values()),
        {status:sum(r['status']==status for r in records.values()) for status in ['prepared','excluded','failed']})
    for record in prepared:
        raw_path=(data/record['raw_path']).resolve()
        check('raw path within dataset: '+record['document_id'],raw_path.is_relative_to(data),record['raw_path'])
        raw=raw_path.read_bytes()
        check('raw integrity: '+record['document_id'],sha(raw)==record['raw_sha256'] and len(raw)==record['bytes'],len(raw))
    external=load_lines(data/'processed/passages.jsonl')
    knowledge=load_lines(data/'processed/knowledge.jsonl')
    by_id={p['passage_id']:p for p in knowledge}
    check('unique knowledge passage identifiers',len(by_id)==len(knowledge),len(knowledge))
    project_rows=[p for p in knowledge if p.get('content_origin')=='project_documentation']
    project_integrity=True
    for row in project_rows:
        snapshot=(data/row['snapshot_path']).resolve()
        project_integrity &= snapshot.is_relative_to(data) and sha(snapshot.read_bytes())==row['raw_sha256']
    check('project snapshots preserve exact source bytes',project_integrity,len(project_rows))
    valid_passage_content=True
    for passage in external:
        doc=load(data/'processed/documents'/f"{passage['document_id']}.json")
        record=records[passage['document_id']]
        segment=next(s for s in doc['segments'] if s.get('pdf_page_1based')==passage['pdf_page_1based'])
        expected=' '.join(segment['text'].split()[passage['word_start']:passage['word_end']])
        valid_passage_content &= (passage['text']==expected and sha(passage['text'].encode())==passage['text_sha256']
            and passage['raw_sha256']==record['raw_sha256'] and passage['source_url']==record['final_url'])
    check('every external passage traces to the saved source span and hash',valid_passage_content,len(external))
    check('rights and citation metadata retained',all(p.get('license_url') and p.get('copyright_notice') and p.get('source_url') for p in external),len(external))
    check('failed/excluded sources absent from knowledge corpus',all(records[p['document_id']]['status']=='prepared' for p in external),len(external))
    refs=[]
    for path in [data/'student/learning_cards.jsonl',data/'student/navigation_guides.jsonl',data/'evaluation/qa_cases.jsonl']:
        for row in load_lines(path):
            refs.extend(row.get('evidence_passage_ids',[]))
    for row in knowledge:
        refs.extend(row.get('evidence_passage_ids',[]))
    assumption_registry=load(data/'simulator/assumptions.json')
    parameters={p['parameter_id']:p for p in assumption_registry['parameters']}
    for row in parameters.values():
        refs.extend(row['evidence_passage_ids'])
        check('parameter provenance: '+row['parameter_id'],
            row['raw_sha256']==records[row['source_document_id']]['raw_sha256'] and bool(row['unit']) and bool(row['applicability']),row['source_locator'])
    check('all evidence references resolve',all(ref in by_id for ref in refs),len(refs))
    for example in load(data/'simulator/worked_examples.json')['examples']:
        rate=Decimal(str(parameters[example['parameter_id']]['value']))
        expected=rate*Decimal(str(example.get('eva_crewmember_hours',example.get('crewmembers',0)*example.get('duration_days',0))))
        check('example arithmetic: '+example['example_id'],expected==Decimal(str(example['result'])),example['result'])
    guides=load_lines(data/'student/navigation_guides.jsonl')
    check('planned screens explicitly labelled',all('planned' in g['availability'] for g in guides if g['guide_id'] in ['navigation_assistant','navigation_simulator','navigation_workspace']),
        [g['guide_id'] for g in guides if 'planned' in g['availability']])
    check('uncertain engineering inputs retained as null',all(p['value'] is None for p in assumption_registry['unresolved_inputs']),
        len(assumption_registry['unresolved_inputs']))
    counts=load(data/'coverage.json')
    check('coverage counts match data',counts['external_reference_passages']==len(external) and counts['total_knowledge_records']==len(knowledge)
        and counts['simulator_parameters']==len(parameters) and counts['downloaded_sources']==len(prepared),counts)
    report={'verified_at_utc':datetime.now(timezone.utc).isoformat(),'passed':sum(c['passed'] for c in checks),
        'failed':sum(not c['passed'] for c in checks),'checks':checks,
        'not_evaluated':['LLM answer quality','complete science review of every passage','current mission engineering requirements',
            'runtime UI accessibility','real simulator or shared workspace implementation','fine tuning or embeddings']}
    (data/'verification').mkdir(exist_ok=True)
    (data/'verification/dataset-validation.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8',newline='\n')
    print(f"Dataset integrity checks: {report['passed']} passed, {report['failed']} failed")
    for item in checks:
        if not item['passed']:
            print(item)
    return int(report['failed']>0)

if __name__=='__main__':
    raise SystemExit(main())
