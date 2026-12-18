import assert from 'node:assert/strict';
import test from 'node:test';
import {publishSnapshot, sendWithRetry} from './snapshot.mjs';

const sql = async () => [{papers:[{
  id:'arxiv:example', title:'Test', published:'2026-01-01', source:'arxiv',
  authors:['Example'], url:'https://arxiv.org/abs/example',
}], passages:[], sources:[]}];
const key = 'x'.repeat(32);
const noop = async () => {};

test('a lost receipt retries the identical snapshot and accepts unchanged', async () => {
  const attempts = [], waits = [];
  const receipt = await publishSnapshot(sql, 'test', key, async (url, init) => {
    attempts.push(init.body);
    if (attempts.length === 1) throw Object.assign(new Error(), {cause:{code:'ECONNRESET'}});
    if (attempts.length === 2) return new Response(null, {status:429, headers:{'Retry-After':'3'}});
    return Response.json({status:'unchanged', papers:1, passages:0});
  }, async ms => waits.push(ms));
  assert.deepEqual(waits, [1000, 3000]);
  assert.equal(new Set(attempts).size, 1);
  assert.equal(receipt.captured_at, JSON.parse(attempts[0]).captured_at);
  assert.equal(receipt.status, 'unchanged');
});

test('permission, redirect, stale and validation errors are not retried', async () => {
  for (const status of [302, 400, 401, 403, 409, 413, 415]) {
    let calls = 0;
    await assert.rejects(publishSnapshot(sql,'test',key,async (_, options) => {
      calls++;
      assert.equal(options.redirect, 'manual');
      return new Response(null, {status});
    },noop), {httpStatus:status});
    assert.equal(calls, 1);
  }
});

test('honor long backoff and bound retries on encoder or publication outage', async () => {
  for (const [status, headers, total] of [[503,{},3],[429,{'Retry-After':'90'},1]]) {
    let calls = 0;
    const r = await sendWithRetry(async () => {
      calls++;
      return new Response(null,{status,headers});
    },'https://example.invalid',{},1000,noop);
    assert.equal(calls,total);
    assert.equal(r.status,status);
  }
});

test('reject incorrect acknowledgment counts',async () => {
  await assert.rejects(publishSnapshot(sql,'test',key, async () =>
    Response.json({status:'published',papers:2,passages:0}),noop), /unexpected receipt/);
});
