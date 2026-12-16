import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { evaluatePaperSearch } from '../evaluations/paper-search.mjs';
import { PGlite } from '@electric-sql/pglite';
import { arxivPage, crossref, lookup, nasaPage, refresh, sourcePage } from '../src/papers.mjs';

const doi='10.1000/lunar', fix='10.1000/lunar-fix', retract='10.1000/lunar-retraction';
const stamp='2026-01-02T00:00:00Z', now=new Date('2026-01-03T04:00:00Z');
const search=(sql,params)=>lookup(sql,new URL('https://site.invalid/api/research/papers?'+new URLSearchParams(params)));
const put=(sql,r)=>sql('SELECT nvip.record_paper($1::jsonb)',[JSON.stringify(r)]);
function arxiv(id,license='https://creativecommons.org/licenses/by/4.0/') {
  const xml='<OAI-PMH><ListRecords><record><header><identifier>oai:arXiv.org:'+id+'</identifier><datestamp>2026-01-02</datestamp></header>'+
    '<metadata><arXiv><title>Exoplanet transit &amp; lunar geology</title><authors><author><forenames>Sara</forenames><keyname>Diaz</keyname>'+
    '</author></authors><created>2025-08-09</created><abstract>Dolomite excerpt.</abstract><doi>'+doi+'</doi><license>'+license+
    '</license></arXiv></metadata></record></ListRecords></OAI-PMH>';
  return arxivPage('arxiv-astronomy',xml).records[0];
}
const record=(id,extra={})=>({source:'ntrs',id,version:stamp,updated:stamp,title:'Satellite observation '+id,
  url:'https://ntrs.nasa.gov/citations/'+id,published:'2025-01-02',withdrawn:false,authors:[],abstract:'',...extra});
const notice=(id,type)=>({DOI:id,'update-to':[{DOI:doi,type}],indexed:{'date-time':stamp}});
const result=message=>Response.json({status:'ok',message});
function crossrefResponse(url,reverse,daily=[]) {
  const f=url.searchParams.get('filter');
  if(f?.startsWith('is-update:true')) return result({'total-results':daily.length,items:daily});
  if(f?.startsWith('updates:')) return result({'total-results':reverse.length,items:reverse});
  return result({DOI:doi,title:['Published exoplanet observation'],indexed:{'date-time':stamp},'container-title':['Test journal'],
    published:{'date-parts':[[2026,1,2]]},author:[{given:'Sam',family:'Smith'}]});
}
test('rights, authors and paginated archive responses',()=>{
  assert.equal(arxiv('1').abstract,'Dolomite excerpt.');assert.match(arxiv('1').title,/ & /);
  assert.equal(arxiv('2','https://arxiv.org/licenses/nonexclusive-distrib/1.0/').abstract,'');
  assert.deepEqual(arxiv('1').authors,['Sara Diaz']);assert.throws(()=>arxivPage('arxiv-astronomy','<broken/>'));
  assert.equal(arxivPage('arxiv-astronomy','<OAI-PMH><error code="badResumptionToken">expired</error></OAI-PMH>').restart,true);
  const p=nasaPage({results:[{id:23,title:'Lunar water',modified:stamp,abstract:'source excerpt',authorAffiliations:[{meta:{author:{name:'A Smith'}}}]}],stats:{total:30}},0);
  assert.equal(p.next,'1');assert.equal(p.records[0].abstract,'');assert.deepEqual(p.records[0].authors,['A Smith']);
  assert.throws(()=>nasaPage({results:[],stats:{total:30}},0));
});
test('PostgreSQL paper permissions, recovery, DOI matching and scientific notices',async t=>{
  const db=new PGlite(), sql=async (q,p=[])=>(await db.query(q,p)).rows;
  t.after(()=>db.close());
  for(const f of ['schema.sql','science.sql','paper-functions.sql']) await db.exec(await readFile(new URL('../'+f,import.meta.url),'utf8'));
  await db.exec('CREATE SCHEMA neon_auth; CREATE TABLE neon_auth.account("userId" text,"providerId" text,"updatedAt" timestamptz)');
  for(const f of ['auth-bridge.sql','migration/grants.sql']) await db.exec(await readFile(new URL('../'+f,import.meta.url),'utf8'));
  await db.exec('SET ROLE nvip_harvest');
  await t.test('an outage then an expired cursor replay the page and preserve progress',async()=>{
    const first=arxiv('2601.10000'), next=record('77',{doi,title:'Alternate exoplanet spectroscopy'});
    await refresh(sql,now,async(_s,_d,token)=>{
      if(!token) return {records:[first],next:'page2'};
      throw Error('upstream unavailable');
    },['arxiv-astronomy']);
    const [f]=await sql('SELECT cursor,last_success,last_error FROM nvip.harvest');
    assert.equal(f.cursor,'page2');assert.equal(f.last_success,null);assert.ok(f.last_error);
    await sql('UPDATE nvip.harvest SET retry_after=NULL');
    let expired=false;
    await refresh(sql,now,async(_s,_d,token)=>{
      if(token&&!expired) {expired=true;return {records:[],restart:true};}
      return token?{records:[next],next:null}:{records:[first],next:'page2'};
    },['arxiv-astronomy']);
    const [d]=await sql('SELECT day::text,cursor,last_success,last_error FROM nvip.harvest');
    assert.equal(d.day,'2026-01-03');assert.equal(d.cursor,null);assert.ok(d.last_success);assert.equal(d.last_error,null);
    assert.equal((await sql('SELECT count(*)::int AS n FROM nvip.paper_history'))[0].n,2);
    assert.equal((await sql("SELECT nvip.record_page('arxiv-astronomy',0,'[]',NULL,false) AS ok"))[0].ok,false);
  });
  await t.test('a web reader can search approved excerpts, authors, aliases and corrections',async()=>{
    await crossref(sql,null,now,async url=>crossrefResponse(url,[notice(fix,'correction')]));
    await db.exec('RESET ROLE; SET ROLE nvip_web');
    await assert.rejects(sql('SELECT * FROM nvip.papers'),{code:'42501'});
    const p=(await search(sql,{id:'ntrs:77'})).record;
    assert.equal(p.id,doi);assert.deepEqual(p.relation.notices,[{doi:fix,type:'correction'}]);
    assert.equal(p.venue,'Test journal');assert.equal(p.institution,'arXiv');assert.equal(p.abstract,'Dolomite excerpt.');
    for(const q of ['Diaz','dolomite','spectroscopy','https://doi.org/'+doi,'arxiv:2601.10000']) assert.equal((await search(sql,{q})).results.length,1,q);
    await assert.rejects(search(sql,{id:doi,q:'lunar'}),{status:400});
    await db.exec('RESET ROLE; SET ROLE nvip_harvest');
  });
  await t.test('a later notice hides a DOI and aliases without any forward link from the original',async()=>{
    await crossref(sql,null,new Date(now.getTime()+86400000),async url=>crossrefResponse(url,[],[notice(retract,'retraction')]));
    await db.exec('RESET ROLE; SET ROLE nvip_web');
    assert.equal((await search(sql,{q:'exoplanet'})).results.length,0);
    await assert.rejects(search(sql,{id:'arxiv:2601.10000'}),{status:404});
    await db.exec('RESET ROLE; SET ROLE nvip_harvest');
  });
  await t.test('an older archive revision cannot revive a withdrawn paper',async()=>{
    const seed=record('138');await put(sql,seed);
    await put(sql,{...seed,withdrawn:true,version:'2026-01-05',updated:'2026-01-05'});await put(sql,seed);
    await db.exec('RESET ROLE; SET ROLE nvip_web');
    await assert.rejects(search(sql,{id:'ntrs:138'}),{status:404});
  });
});
test('daily update windows resume after the source cursor lifetime',async()=>{
  let calls=0;
  const request=async url=>{
    assert.match(url.searchParams.get('filter'),/is-update:true,from-index-date:/);
    return ++calls===1?result({'total-results':501,items:[]}):result({'total-results':1,items:[notice(fix,'correction')]});
  };
  const a=await sourcePage('crossref-updates','2026-01-01',null,null,request);
  const b=await sourcePage('crossref-updates','2026-01-01',a.next,null,request);
  const c=await sourcePage('crossref-updates','2026-01-01',b.next,null,request);
  assert.equal(c.next,null);assert.equal(c.records[0].notice,fix);
});

test('English paper requests retrieve the expected source on the fixed metadata panel', async () => {
  const cases = await evaluatePaperSearch();
  assert.deepEqual(cases.filter(item => !item.pass), []);
});

test('title matches rank before newer abstract matches across pages', async t => {
  const db = new PGlite();
  const sql = async (q, params = []) => (await db.query(q, params)).rows;
  t.after(() => db.close());
  for (const file of ['schema.sql', 'paper-functions.sql']) {
    await db.exec(await readFile(new URL('../' + file, import.meta.url), 'utf8'));
  }
  await put(sql, record('title', {title:'Lunar ice', published:'2001-01-01'}));
  await put(sql, record('abstract', {title:'Remote measurements', abstract:'Lunar ice', published:'2024-01-01'}));
  const first = await search(sql, {q:'Please find papers on lunar ice', limit:1});
  assert.equal(first.results[0].id, 'ntrs:title');
  const next = await search(sql, {q:'lunar ice', limit:1, offset:first.next_offset});
  assert.equal(next.results[0].id, 'ntrs:abstract');
  assert.equal(next.next_offset, null);
});

test('Crossref throttling pauses the whole provider and resumes unfinished work', async t => {
  for (const [stage, code] of [['daily',429], ['metadata',503], ['reverse',429]]) {
    await t.test(stage, async t => {
      const db = new PGlite();
      const sql = async (q, params = []) => (await db.query(q, params)).rows;
      t.after(() => db.close());
      for (const file of ['schema.sql', 'paper-functions.sql']) {
        await db.exec(await readFile(new URL('../' + file, import.meta.url), 'utf8'));
      }
      await put(sql, record('1', {doi}));
      await put(sql, record('2', {doi:'10.1000/second'}));
      const calls = [];
      let throttle = true;
      const request = async url => {
        const filter = url.searchParams.get('filter') || '';
        const endpoint = filter.startsWith('is-update:') ? 'daily' : filter.startsWith('updates:') ? 'reverse' : 'metadata';
        calls.push(endpoint);
        if (throttle && endpoint === stage) return new Response(null, {status:code, headers:{'Retry-After':'172800'}});
        if (endpoint === 'metadata') {
          const id = decodeURIComponent(url.pathname.slice('/works/'.length));
          return result({DOI:id, title:['Reconciled metadata'], indexed:{'date-time':stamp}});
        }
        return result({'total-results':0,items:[]});
      };
      await crossref(sql, null, now, request);
      const expected = ['daily', 'metadata', 'reverse'];
      assert.deepEqual(calls, expected.slice(0, expected.indexOf(stage)+1));
      const [paused] = await sql("SELECT day::text, retry_after > now()+interval '47 hours' AS waiting FROM nvip.harvest");
      assert.equal(paused.waiting, true);
      assert.equal(paused.day, stage === 'daily' ? '2026-01-02' : '2026-01-03');
      assert.equal((await sql('SELECT count(*)::int AS n FROM nvip.papers WHERE crossref_checked IS NOT NULL'))[0].n, 0);
      calls.length = 0;
      await crossref(sql, null, now, request);
      assert.deepEqual(calls, []);
      throttle = false;
      await sql("UPDATE nvip.harvest SET retry_after=now()-interval '1 second'");
      await crossref(sql, null, now, request);
      assert.equal(calls.filter(x => x === 'metadata').length, 2);
      assert.equal(calls.filter(x => x === 'reverse').length, 2);
      assert.equal((await sql('SELECT count(DISTINCT doi)::int AS n FROM nvip.papers WHERE crossref_checked IS NOT NULL'))[0].n, 2);
    });
  }
});
