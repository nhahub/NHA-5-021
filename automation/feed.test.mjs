import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {readApi, reviews} from './feed.mjs';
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
