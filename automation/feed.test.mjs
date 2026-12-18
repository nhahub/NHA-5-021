import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {readApi, reviews, collectSources} from './feed.mjs';
import {chunks, fuse, indexNew, vector} from './indexer.mjs';

test('only a signed read request reaches paper status',async()=>{
  const token='s'.repeat(32);
  const req={url:'/api/research/paper-sync',headers:{},method:'GET'};
  await assert.rejects(readApi(null,token,req),/Unauthorized/);
  req.headers.authorization='Bearer '+token;
  const result=await readApi(async()=>[],token,req);
  assert.equal(result.expected_sources.length,4);
  req.url='/jobs/collect';
  await assert.rejects(readApi(null,token,req),/Unknown endpoint/);
});
test('chunk overlap and normalized embedding checks',()=>{
  const windows=chunks(Array.from({length:200},(_,i)=>i).join(' '));
  assert.equal(windows.length,2);
  assert.equal(windows[1].split(' ')[0],'110');
  assert.throws(()=>vector(Array(384).fill(0)));
});
test('failed embedding batch does not create partial records',async()=>{
  let calls=0;
  const sql=async()=>{calls++;return [{work:'a',abstract:'an abstract',fingerprint:'x'}];};
  await assert.rejects(indexNew(sql,async()=>[],'test'),/Incomplete/);
  assert.equal(calls,1);
});
test('ranking removes duplicates and retains evidence provenance',()=>{
  const r={work:'one',authors:['A'],rights:'CC0',passage:'text',idx:0,title:'Sample',url:'https://example.org',fingerprint:'a'};
  const result=fuse([r,{...r,idx:1}],[r]);
  assert.equal(result.length,1);
  assert.match(result[0].required_notice,/CC0/);
});
test('reject a withdrawn or stale training example',async()=>{
  await assert.rejects(reviews(async()=>[],JSON.stringify({work:'one',passage_id:'old'})),/superseded/);
});
test('all scheduler actions use the internal job port',()=>{
  for (const job of ['collect','resume','notices','evaluate','train','report']) {
    const flow=JSON.parse(readFileSync(new URL('./workflows/'+job+'.json',import.meta.url)));
    assert.equal(flow.settings.timezone,'Africa/Cairo');
    assert.equal(flow.nodes[1].parameters.url,'http://feed:8792/jobs/'+job);
    assert.equal(flow.nodes[2].type,'n8n-nodes-base.manualTrigger');
    assert.deepEqual(flow.connections['Run on demand'],flow.connections['Cairo schedule']);
    assert.equal(flow.connections['Cairo schedule'].main[0][0].node,flow.nodes[1].name);
    assert.equal(flow.active,false);
  }
});

test('arXiv sets share throttling and resume the missed day without delaying NASA',async()=>{
  const now = new Date('2026-12-18T12:00:00Z');
  let waiting=false;
  const calls=[], committed=[];
  const sql=async(q,args=[])=>{
    if (q.includes('AS blocked')) {
      assert.deepEqual(args[0],['arxiv-astronomy','arxiv-imagery']);
      return [{blocked:waiting}];
    }
    if (q.includes('INSERT INTO nvip.harvest')) return [];
    if (q.includes('SELECT day::text')) return committed.includes(args[0])?[]:
      [{day:'2026-12-17',cursor:args[0]==='arxiv-astronomy'?'page-2':null,revision:1}];
    if (q.includes('UPDATE nvip.harvest')) {
      assert.equal(args[2],2700);
      waiting=true;
      return [];
    }
    if (q.includes('nvip.record_page')) {
      committed.push(args[0]);
      return [{ok:true}];
    }
    throw Error('Unexpected query');
  };
  const read=async(source,day,cursor)=>{
    calls.push(source);
    assert.equal(day,'2026-12-17');
    if(source==='arxiv-astronomy') assert.equal(cursor,'page-2');
    if(calls.length===1) throw Object.assign(Error('Rate limited'),{status:429,retrySeconds:2700});
    return {records:[],next:null};
  };
  const waits=[];
  const collect=()=>collectSources(sql,now,read,async ms=>waits.push(ms));
  await collect();
  assert.deepEqual(calls,['arxiv-astronomy','ntrs']);
  assert.deepEqual(committed,['ntrs']);
  await collect();
  assert.equal(calls.length,2);
  waiting=false;
  await collect();
  assert.deepEqual(committed,['ntrs','arxiv-astronomy','arxiv-imagery']);
  assert.ok(waits.at(-1)>3000);
});
