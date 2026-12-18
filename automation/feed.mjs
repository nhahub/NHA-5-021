import { createServer } from 'node:http';
import { createHash, timingSafeEqual } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import pg from 'pg';
import { collections, crossref, lookup, refresh, sourcePage } from '../pilot/src/papers.mjs';
import { HttpError, textField } from '../pilot/src/http.mjs';
import { defaultModel, evidence, indexNew, passageId, fuse } from './indexer.mjs';

import { publishSnapshot, sendWithRetry } from './snapshot.mjs';

const native = process.env.NVIP_NATIVE_HOST === '1';
const localBind = native ? '127.0.0.1' : undefined;
const encoder = native ? 'http://127.0.0.1:8793/' : 'http://encoder:8793/';
const model=process.env.NVIP_FEED_ENCODER || defaultModel;
const callEncoder=async (action,payload,timeout)=>{
  const init={
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),
  };
  const response = action === 'embed' && payload.kind === 'passage'
    ? await sendWithRetry(fetch, encoder + action, init, timeout)
    : await fetch(encoder + action, {...init, signal:AbortSignal.timeout(timeout)});
  if (!response.ok) throw Object.assign(Error('Encoder unavailable'), {httpStatus:response.status});
  return response.json();
};
const encode=(texts,kind,name)=>callEncoder('embed',{texts,kind,model:name},kind==='query'?4000:300000);
const metadata=async sql=>({
  expected_sources:Object.keys(collections),
  sources:await sql('SELECT source,day::text AS next_day,last_success,last_error FROM nvip.harvest ORDER BY source')
});
const sha=text=>createHash('sha256').update(text).digest();
export async function readApi(sql, token, req) {
  if(!token || token.length<32 || !timingSafeEqual(sha(req.headers.authorization || ''),sha('Bearer '+token)))
    throw new HttpError(401,'Unauthorized');
  const url=new URL(req.url,'http://feed');
  if(req.method==='GET' && url.pathname==='/api/research/papers') return lookup(sql,url);
  if(req.method==='GET' && url.pathname==='/api/research/paper-sync') return metadata(sql);
  if(req.method==='GET' && url.pathname==='/api/research/passage') {
    const id=url.searchParams.get('id');
    if(!/^[0-9a-f]{64}$/.test(id)) throw new HttpError(400,'Invalid identifier');
    const rows=await sql('SELECT * FROM nvip.live_vectors WHERE model=$1 AND citation_id=$2',[model,id]);
    return {citations:fuse(rows,[])};
  }
  if(req.method==='POST' && url.pathname==='/api/research/evidence') {
    if(req.headers['content-type']?.split(';')[0]!=='application/json') throw new HttpError(415,'Use JSON');
    let text='';
    req.setEncoding('utf8');
    for await(const piece of req) {
      text+=piece;
      if(text.length>10000) throw new HttpError(413,'Question too long');
    }
    let payload;
    try {payload=JSON.parse(text);} catch {throw new HttpError(400,'Invalid JSON');}
    const question=textField(payload?.question,2000,'question');
    return {citations:await evidence(sql,encode,model,question)};
  }
  throw new HttpError(404,'Unknown endpoint');
}

export async function reviews(sql,input) {
  const rows=input.split(/\r?\n/).filter(x=>x.trim()).map(x=>JSON.parse(x));
  if(!rows.length) return [];
  const works=[...new Set(rows.map(r=>r.work))];
  const live=await sql(`SELECT v.work,v.fingerprint,v.idx,v.passage,a.published FROM nvip.live_vectors v
    JOIN nvip.allowed_feed a USING(work,fingerprint) WHERE v.work=ANY($1) AND v.model=$2`,[works,model]);
  const byId=new Map(live.map(r=>[passageId(r),r]));
  return rows.map(r=>{
    const source=byId.get(r.passage_id);
    if(!source || source.work!==r.work || !source.published || !r.approved || !r.reviewer?.trim() ||
       !['train','validation','test'].includes(r.split) || !['en','ar'].includes(r.language) ||
       !r.question?.trim() || r.question.length>2000) throw Error('Invalid review or superseded publication');
    return {...r,family:source.work,published:source.published,passage:source.passage};
  });
}
async function reviewSet(sql) {
  try {return await reviews(sql,await readFile(native ? '/var/lib/nvip-feed/review/questions.jsonl' : '/review/questions.jsonl','utf8'));}
  catch(e) { if(e.code==='ENOENT') return []; throw e; }
}
async function measure(sql,rows,name) {
  const scores={};
  for(const language of ['en','ar']) {
    const cases=rows.filter(r=>r.split==='validation' && r.language===language);
    let hits=0;
    for(const row of cases) {
      const results=await evidence(sql,encode,name,row.question);
      if(results.some(c=>c.passage_id===row.passage_id)) hits++;
    }
    scores[language]={count:cases.length,hits,recall3:cases.length?hits/cases.length:null};
  }
  return scores;
}

const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
// Both arXiv sets use the same OAI-PMH provider. Respect a cooldown across
// collections and cloud runs, without advancing either source's saved cursor.
export async function collectSources(sql, now, read=sourcePage, wait=pause) {
  const arxiv=['arxiv-astronomy','arxiv-imagery'];
  const [{blocked}] = await sql(`SELECT EXISTS (
    SELECT 1 FROM nvip.harvest WHERE source = ANY($1::text[]) AND retry_after > now()
  ) AS blocked`, [arxiv]);
  let next=0, cooldown=0;
  if (!blocked) {
    for (const source of arxiv) {
      await refresh(sql,now,async (name,date,cursor) => {
        await wait(Math.max(0,next-Date.now()));
        try {
          return await read(name,date,cursor);
        } catch (err) {
          if (err.status === 429 || err.status === 503) {
            cooldown = err.retrySeconds || 900;
            console.warn('Archive cooldown',name,err.status,cooldown);
          }
          throw err;
        } finally {
          next=Date.now()+4000;
        }
      },[source],12);
      if (cooldown) break;
    }
  }
  await refresh(sql,now,read,['ntrs'],12);
}

export async function runJob(sql,job,stage=()=>{}) {
  if(job==='report') return {...await metadata(sql),
    jobs:await sql(`SELECT job,count(*)::int AS runs,count(*) FILTER(WHERE result->>'status'='failed')::int AS failures,
      count(*) FILTER(WHERE finished IS NULL)::int AS unfinished,avg(extract(epoch from finished-started))::float AS seconds
      FROM nvip.feed_jobs WHERE started>=now()-interval '7 days' GROUP BY job`)};
  if(job==='evaluate') return measure(sql,await reviewSet(sql),model);
  if(job==='train') {
    const rows=await reviewSet(sql);
    const candidate=await callEncoder('train',{reviews:rows},3600000);
    if(candidate.model) {
      while(await indexNew(sql,encode,candidate.model)===128) { /* process the next 128 */ }
      candidate.scores=await measure(sql,rows,candidate.model);
    }
    return candidate;
  }
  if(job==='collect' || job==='resume') {
    stage('collection');
    await collectSources(sql,new Date());
  }
  if(job==='notices' || job==='resume' || job==='collect') {
    let next=0;
    stage('notices');
    await crossref(sql,process.env.CROSSREF_CONTACT,new Date(),async(url,opts)=>{
      await pause(Math.max(0,next-Date.now()));
      next=Date.now()+1050;
      return fetch(url,opts);
    });
  }
  stage('indexing');
  let indexed=0, n;
  do {
    n=await indexNew(sql,encode,model);
    indexed+=n;
  } while(n===128);
  const state=await metadata(sql);
  const result = {indexed,...state,status:state.sources.some(s=>s.last_error)?'deferred':'ok'};
  if (process.env.NVIP_PAPER_PUSH_TOKEN) {
    stage('publication');
    result.snapshot = await publishSnapshot(sql, model, process.env.NVIP_PAPER_PUSH_TOKEN);
  }
  return result;
}

const jobs=new Set(['collect','resume','index','notices','train','evaluate','report']);
async function run(pool,req) {
  const job=req.url.split('/')[2];
  if(req.method!=='POST' || req.url!=='/jobs/'+job || !jobs.has(job)) throw new HttpError(404,'Unknown job');
  const db=await pool.connect();
  const sql=async(q,args=[])=>(await db.query(q,args)).rows;
  let started, stage='startup';
  try {
    if(!(await sql('SELECT pg_try_advisory_lock(887612) AS ok'))[0].ok) throw new HttpError(409,'Busy');
    [{started}]=await sql('INSERT INTO nvip.feed_jobs(job) VALUES($1) RETURNING started::text',[job]);
    const result=await runJob(sql,job,name=>{ stage=name; });
    await sql('UPDATE nvip.feed_jobs SET finished=now(),result=$1 WHERE job=$2 AND started=$3',[result,job,started]);
    return result;
  } catch(e) {
    // Persist only a fixed stage and numeric status. Never record source text, tokens or exception strings.
    const failure = {status:'failed', stage, httpStatus:Number.isInteger(e.httpStatus) ? e.httpStatus : null};
    if(started) await sql("UPDATE nvip.feed_jobs SET finished=now(),result=$1 WHERE job=$2 AND started=$3",[failure,job,started]);
    throw e;
  } finally {
    db.release(true); // Closing the session releases the lock even on errors.
  }
}
export function server(fn) {
  return createServer(async(req,res)=>{
    res.setHeader('Content-Type','application/json');
    res.setHeader('Cache-Control','no-store');
    try {res.end(JSON.stringify(await fn(req)));}
    catch(e) {
      res.statusCode=e instanceof HttpError?e.status:503;
      res.end(JSON.stringify({error:e instanceof HttpError?e.message:'Feed temporarily unavailable'}));
    }
  });
}
if(process.argv[1] && pathToFileURL(process.argv[1]).href===import.meta.url) {
  const token=process.env.NVIP_PAPER_TOKEN;
  if(!token || token.length<32) throw Error('Set a random NVIP_PAPER_TOKEN of at least 32 characters');
  const pool=new pg.Pool({max:6,connectionTimeoutMillis:5000,statement_timeout:15000});
  const sql=async(q,args=[])=>(await pool.query(q,args)).rows;
  server(req=>readApi(sql,token,req)).listen(8791,localBind);
  // Isolated operator port. Only the read API is published on the host.
  server(req=>run(pool,req)).listen(8792,localBind);
}
