import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { PGlite } from '@electric-sql/pglite';
import { route } from '../src/worker.mjs';
import { fingerprint, importSnapshot, linkVerifiedSubjects, reconcile } from '../migration/migrate.mjs';

const at='2026-12-07T12:00:00Z', room='10000000-0000-4000-8000-000000000001';
const client='10000000-0000-4000-8000-000000000002';
const digest=s=>createHash('sha256').update(s).digest('hex');
function sample() {
  const people = ['owner','former','student'].map((s,i)=>({user_id:s,email_key:s+'@example.invalid',display_name:s,
    role:i===2?'explorer':'researcher', active:true, preferences:i===0?{audio_volume:27}:{}, created_at:at}));
  const candidates=['Kepler','TESS'].map((mission,i)=>({mission,candidate_id:'candidate-'+i,star_id:'s'+i,
    payload:{mission,candidate_id:'candidate-'+i,star_id:'s'+i,period_days:2}}));
  const catalog=candidates.map(c=>({release_sha:'a'.repeat(64),mission:c.mission,candidate_id:c.candidate_id,
    priority:'high priority',score:95.25,payload:{id:c.candidate_id,mission:c.mission,score:95.25}}));
  return {
    people, workspaces:[{workspace_id:room,title:'A private investigation',created_at:at}],
    members:[{workspace_id:room,user_id:'owner',owner:true}],
    invites:[{workspace_id:room,code_hash:digest('private-fixture-invitation'),expires_at:'2026-12-10T00:00:00Z',used_at:null}],
    messages:[{message_id:'9007199254740993',workspace_id:room,author_id:'former',client_id:client,
      body:'Private fixture observation',created_at:at}], candidates, catalog,
    signals:[{signal_id:'k1',mission:'Kepler',candidate_id:'candidate-0',star_id:'s0',payload:{baseline_days:10}},
             {signal_id:'t1',mission:'TESS',candidate_id:null,star_id:'s9',payload:{baseline_days:null}}],
    source_records:[{source_table:'Stars',source_id:'45',payload:{starid:45,hostname:'archive test'}},
      {source_table:'Planets',source_id:'Example',payload:{hostid:45,pl_name:'Example'}}],
    source_links:[{source_table:'Planets',source_id:'Example',source_column:'hostid',target_table:'Stars',target_id:'45'}],
    mission_summary:candidates.map((c,i)=>({mission:c.mission,candidates:1,host_stars:1,measured_periods:1,mean_period_days:2,
      signals:1,linked_signals:i===0?1:0,unlinked_signals:i===1?1:0,mean_signal_baseline_days:i===0?10:null})),
  };
}
async function snapshot(dir, input) {
  const manifest={format:'nvip-azure-projection-1',source:'NASA_DB',unmapped_tables:[],user_preferences:1,workspace_owners:1,tables:{}};
  for(const [name,rows] of Object.entries(input)) {
    const bytes=rows.map(r=>JSON.stringify(r)+'\n').join('');
    await writeFile(join(dir,name+'.jsonl'),bytes);
    manifest.tables[name]={rows:rows.length,sha256:digest(bytes)};
  }
  await writeFile(join(dir,'manifest.json'),JSON.stringify(manifest));
}
async function sqlFile(db,name) {
  await db.exec(await readFile(new URL('../'+name,import.meta.url),'utf8'));
}

test('Rehearse the Azure projection, managed identity linking and latest-write restore offline',async t=>{
  const db=new PGlite(), dir=await mkdtemp(join(tmpdir(),'nvip-migrate-'));
  t.after(async()=>{await db.close(); await rm(dir,{recursive:true,force:true});});
  for(const file of ['schema.sql','science.sql','paper-functions.sql','migration/archive.sql']) await sqlFile(db,file);
  // This fixture implements only the managed columns used by the bridge. Real-provider behavior is a staging gate.
  await db.exec(`CREATE SCHEMA neon_auth;
    CREATE TABLE neon_auth."user"(id text primary key,email text unique,"emailVerified" boolean);
    CREATE TABLE neon_auth.account("userId" text,"providerId" text,"updatedAt" timestamptz);
    INSERT INTO neon_auth."user" VALUES('subject1','OWNER@example.invalid',true),('subject2','former@example.invalid',false)`);
  await sqlFile(db,'auth-bridge.sql');
  await sqlFile(db,'migration/grants.sql');
  await snapshot(dir,sample());
  await t.test('copy, reconcile and replay the same snapshot',async()=>{
    const first=await importSnapshot(db,dir);
    assert.deepEqual(first,await importSnapshot(db,dir));
    assert.equal(first.awaiting_recovery,3);
    assert.equal(first.rows.catalog,2);
    assert.deepEqual((await db.query("SELECT role,auth_subject FROM nvip.people WHERE user_id='student'")).rows,
      [{role:'student',auth_subject:null}]);
    assert.equal((await db.query("SELECT message_id::text FROM nvip.messages WHERE author_id='former'")).rows[0].message_id,'9007199254740993');
    assert.equal((await db.query("SELECT count(*)::int AS n FROM nvip.members WHERE user_id='former'")).rows[0].n,0);
  });
  await t.test('reject corrupt input, changed rows and different scientific totals atomically',async()=>{
    await writeFile(join(dir,'workspaces.jsonl'),'');
    await assert.rejects(importSnapshot(db,dir),/checksum or row-count/);
    const badSample=sample(); badSample.workspaces[0].title='Stale'; await snapshot(dir,badSample);
    await assert.rejects(importSnapshot(db,dir),/Different source/);
    const badTotal=sample(); badTotal.mission_summary[0].signals=4; await snapshot(dir,badTotal);
    await assert.rejects(importSnapshot(db,dir),/Scientific summaries/);
    assert.equal((await db.query('SELECT title FROM nvip.workspaces')).rows[0].title,'A private investigation');
  });
  await t.test('link only an explicit verified identity with matching email, preserve original IDs',async()=>{
    const owner={user_id:'owner',auth_subject:'subject1'}, former={user_id:'former',auth_subject:'subject2'};
    await assert.rejects(linkVerifiedSubjects(db,[owner,former]),/could not be matched/);
    assert.equal((await db.query('SELECT count(*)::int AS n FROM nvip.people WHERE auth_subject IS NOT NULL')).rows[0].n,0);
    await assert.rejects(linkVerifiedSubjects(db,[{user_id:'former',auth_subject:'subject1'}]),/could not be matched/);
    assert.deepEqual(await linkVerifiedSubjects(db,[owner]),{linked:1});
    assert.deepEqual(await linkVerifiedSubjects(db,[owner]),{linked:1});
  });
  await t.test('restrict the web and harvesting roles across sensitive tables',async()=>{
    await db.exec('SET ROLE nvip_web');
    assert.equal((await db.query('SELECT count(*)::int AS n FROM nvip.candidates')).rows[0].n,2);
    await assert.rejects(db.query('SELECT * FROM neon_auth."user"'),e=>e.code==='42501');
    await assert.rejects(db.query('SELECT * FROM nvip_archive.source_records'),e=>e.code==='42501');
    await assert.rejects(db.query("UPDATE nvip.people SET auth_subject='other' WHERE user_id='owner'"),e=>e.code==='42501');
    await db.exec('RESET ROLE; SET ROLE nvip_harvest');
    await assert.rejects(db.query('SELECT body FROM nvip.messages'),e=>e.code==='42501');
    await db.exec('RESET ROLE');
  });
  await t.test('harvester stores a correction and verified researcher searches with web-role grants',async()=>{
    const sql=async (statement,values=[]) => (await db.query(statement,values)).rows;
    const publication={source:'ntrs',id:'fixture-nasa',version:at,updated:at,doi:'10.1234/fixture',
      title:'Lunar orbit fixture',url:'https://ntrs.nasa.gov/citations/1',published:'2026-12-07',rights:null,
      withdrawn:false,abstract:'',authors:[]};
    await db.exec('SET ROLE nvip_harvest');
    await sql('SELECT nvip.record_paper($1::jsonb)',[JSON.stringify(publication)]);
    await sql('SELECT nvip.record_paper($1::jsonb)',[JSON.stringify({kind:'notice',doi:publication.doi,
      notice:'10.1234/fixture-correction',notice_type:'correction',updated:at})]);
    await db.exec('RESET ROLE; SET ROLE nvip_web');
    try {
      const req=new Request('https://example.invalid/api/research/papers?q=lunar',{
        headers:{Cookie:'__Host-nvip_staging=opaque-fixture-session'}});
      const provider=async()=>({status:200,data:{
        session:{userId:'subject1',createdAt:at,expiresAt:new Date(Date.now()+3600000).toISOString()},user:{id:'subject1',email:'owner@example.invalid',emailVerified:true}}});
      const response=await route(req,{PUBLIC_ORIGIN:'https://example.invalid'},{sql,provider});
      assert.equal(response.status,200);
      const data=await response.json();
      assert.equal(data.results[0].id,publication.doi);
      assert.deepEqual(data.results[0].relation.notices,[{doi:'10.1234/fixture-correction',type:'correction'}]);
      await assert.rejects(db.query('SELECT * FROM nvip.paper_notices'),e=>e.code==='42501');
    } finally {await db.exec('RESET ROLE');}
  });
  await t.test('restore all committed post-cutover writes and detect rollback to a stale backup',async()=>{
    const before=await fingerprint(db);
    await db.query("UPDATE nvip.people SET preferences=preferences||'{\"audio_volume\":42}' WHERE user_id='owner'");
    const newMessage=await db.query(`INSERT INTO nvip.messages(workspace_id,author_id,client_id,body)
      VALUES($1,'owner','00000000-0000-4000-8000-000000000090','Written after cutover') RETURNING message_id::text`,[room]);
    assert.equal(newMessage.rows[0].message_id,'9007199254740994');
    await db.exec(`INSERT INTO neon_auth.account VALUES ('subject1','credential',now())`);
    const after=await fingerprint(db);
    assert.throws(()=>reconcile(before,after),/Restored state differs/);
    assert.throws(()=>reconcile({format:after.format,tables:{}},after),/Incomplete reconciliation/);
    const fresh=new PGlite({loadDataDir:await db.dumpDataDir()});
    try {
      const check=await fingerprint(fresh);
      assert.equal(reconcile(after,check).matching_relations,Object.keys(after.tables).length);
      assert.equal((await fresh.query("SELECT count(*)::int AS n FROM nvip.messages WHERE body='Written after cutover'")).rows[0].n,1);
    } finally {await fresh.close();}
  });
});
