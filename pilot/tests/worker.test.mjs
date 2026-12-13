import { before, after, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { PGlite } from '@electric-sql/pglite';
import { route } from '../src/worker.mjs';
import { generate, validateAnswer } from '../src/generation.mjs';
import { summarize } from '../benchmark-generators.mjs';
import { loginMessage, resetMessage } from '../src/auth.mjs';

const origin='https://nvip.test', release='fixture-release';
const allowed={limit:async()=>({success:true})};
const env={PUBLIC_ORIGIN:origin,NEON_AUTH_URL:'https://fixture.neon.tech/neondb/auth',PILOT_MAIL_RECIPIENTS:'owner@example.test,new@example.test,unverified@example.test',CATALOG_SHA:release,ACCOUNT_LIMIT:allowed,SCIENCE_LIMIT:allowed};
let pg,sql;
let changed={},registrationVerified=false;
const actors={owner:['researcher',true],member:['researcher',true],stranger:['researcher',true],unverified:['researcher',false],learner:['student',true]};
const tokenCookie=actor=>'__Host-nvip_staging='+actor;
async function provider(req,cfg,action,input) {
  if(action==='get-session'){
    const key=(req.headers.get('Cookie')||'').split('=')[1];
    if(!actors[key]) return {status:401};
    return {status:200,data:{user:{id:key,email:key+'@example.test',emailVerified:actors[key][1]},
      session:{userId:key,createdAt:'2026-01-01T00:00:00Z',expiresAt:'2099-01-01T00:00:00Z'}}};
  }
  if(action==='sign-in/email') return {status:401};
  if(action==='sign-up/email') return {status:200,data:{user:{id:'registered',email:input.email,emailVerified:registrationVerified}},cookies:[]};
  if(action==='request-password-reset') return {status:input.email==='unknown@example.test'?404:200};
  if(action==='reset-password'){
    if(input.token!=='fixture-one-use'||changed.spent) return {status:400};
    changed.spent=true;
    await sql("UPDATE neon_auth.account SET \"updatedAt\"=now() WHERE \"userId\"=$1",['owner']);
    return {status:200};
  }
  if(action==='send-verification-email'||action==='email-otp/send-verification-otp') return {status:200};
  if(action==='email-otp/verify-email') return {status:input.otp==='654321'?200:400};
  throw Error('Unexpected identity operation');
}
async function call(path,{actor,method='GET',body,overrides={},headers={}}={}) {
  const h={'Origin':origin,...headers};
  if(actor) h.Cookie=tokenCookie(actor);
  if(body!==undefined) h['Content-Type']='application/json';
  try {
    const result=await route(new Request(origin+path,{method,headers:h,body:body===undefined?undefined:JSON.stringify(body)}),
      {...env,...overrides},{sql,provider});
    return {status:result.status,data:await result.json(),headers:result.headers};
  } catch(e) { if(!e.status) throw e; return {status:e.status,data:{error:e.message}}; }
}

before(async()=>{
  pg=new PGlite();
  sql=async(stmt,args=[]) => (await pg.query(stmt,args)).rows;
  for(const file of ['schema.sql','science.sql','paper-functions.sql'])
    await pg.exec(await readFile(new URL('../'+file,import.meta.url),'utf8'));
  await pg.exec('CREATE SCHEMA neon_auth; CREATE TABLE neon_auth.account ("userId" text, "providerId" text, "updatedAt" timestamptz)');
  await pg.exec(await readFile(new URL('../auth-bridge.sql',import.meta.url),'utf8'));
  for(const [id,[role]] of Object.entries(actors)) {
    await sql('INSERT INTO nvip.people(user_id,auth_subject,display_name,email_key,role) VALUES($1,$1,$1,$2,$3)',[id,id+'@example.test',role]);
    await sql("INSERT INTO neon_auth.account VALUES($1,'credential','2025-12-01')",[id]);
  }
  for(const mission of ['Kepler','TESS']) {
    const id=mission+'-1',record={mission,id,priority:'high priority',score:90};
    await sql('INSERT INTO nvip.catalog VALUES($1,$2,$3,$4,$5,$6)',[release,mission,id,record.priority,record.score,JSON.stringify(record)]);
    await sql('INSERT INTO nvip.candidates VALUES($1,$2,$3,$4)',[mission,id,mission+'-star',JSON.stringify({mission,candidate_id:id,period_days:2})]);
    await sql('INSERT INTO nvip.signals VALUES($1,$2,$3,$4,$5)',[id+'-signal',mission,mission+'-star',id,JSON.stringify({signal_id:id+'-signal'})]);
  }
});
after(async()=>pg.close());

test('public catalog reports both missions, independent bootstrap reads, candidate relationships and summary',async()=>{
  for(const mission of ['Kepler','TESS']) {
    const catalog=await call('/api/catalog?mission='+mission+'&limit=1');
    assert.equal(catalog.data.source,'neon-postgres'); assert.equal(catalog.data.results[0].mission,mission);
    const details=await call('/api/science/candidates/'+mission+'/'+mission+'-1',{actor:'learner'});
    assert.deepEqual(details.data.signal_ids,[mission+'-1-signal']);
  }
  assert.equal((await call('/api/science/summary',{actor:'learner'})).data.results.length,2);
  assert.equal((await call('/api/catalog',{overrides:{CATALOG_SHA:'missing'}})).status,503);
});
test('anonymous, wrong role and unverified accounts cannot open researcher endpoints',async()=>{
  const samples=[['/api/workspaces','GET'],['/api/research/papers?q=transit','GET'],['/api/research/paper-sync','GET'],
    ['/api/science/signals','GET'],['/api/classify/image','POST'],['/api/priority','POST'],['/api/research/ask','POST'],
    ['/api/research/conversations','POST'],['/api/assistant/ask','POST']];
  for(const [path,method] of samples) for(const [actor,expected] of [[null,401],['learner',403],['unverified',403]]) {
    const reply=await call(path,{actor,method,body:method==='POST'?{tool:'research',question:'What is a transit?'}:undefined});
    assert.equal(reply.status,expected,path+' '+actor);
  }
  assert.equal((await call('/api/assistant/ask',{method:'POST',actor:'owner',body:{question:'x'},overrides:{SCIENCE_LIMIT:{limit:async()=>({success:false})}}})).status,429);
  assert.equal((await call('/api/web/auth/profile',{actor:'owner',method:'PATCH',body:{name:'x'},headers:{Origin:'https://other.test'}})).status,403);
});
test('workspace ownership, one-use invitations, idempotent posting and membership isolation',async()=>{
  const created=await call('/api/workspaces',{actor:'owner',method:'POST',body:{title:'Fixture room'}});
  const room=created.data.workspaces[0].id, path='/api/workspaces/'+room+'/messages';
  assert.equal((await call(path,{actor:'stranger'})).status,403);
  const invitation=await call('/api/workspaces/invites',{actor:'owner',method:'POST',body:{workspace_id:room}});
  assert.equal(invitation.data.workspaces[0].id,room);
  const join={actor:'member',method:'POST',body:{code:invitation.data.code}};
  assert.equal((await call('/api/workspaces/join',join)).status,200);
  assert.equal((await call('/api/workspaces/join',join)).status,400);
  assert.equal((await call('/api/workspaces/invites',{actor:'member',method:'POST',body:{workspace_id:room}})).status,403);
  const message={actor:'owner',method:'POST',body:{client_id:crypto.randomUUID(),body:'A shared fixture note'}};
  const first=await call(path,message),second=await call(path,message);
  assert.equal(first.status,200); assert.equal(second.data.message_id,first.data.message_id);
  assert.equal((await call(path,{...message,body:{...message.body,body:'Changed payload'}})).status,409);
  assert.equal((await call(path,{actor:'member'})).data.messages[0].body,message.body.body);
  await sql('DELETE FROM nvip.members WHERE workspace_id=$1 AND user_id=$2',[room,'member']);
  assert.equal((await call(path,{actor:'member'})).status,403);
});
test('account API preserves display name and bounded preferences, returns a neutral recovery receipt and revokes old sessions',async()=>{
  assert.equal((await call('/api/web/auth/me',{actor:'learner'})).data.user.role,'explorer');
  const patch=(path,body)=>call(path,{actor:'owner',method:'PATCH',body});
  assert.equal((await patch('/api/web/auth/profile',{name:'A new name'})).data.user.name,'A new name');
  assert.equal((await patch('/api/web/auth/profile',{name:'x',role:'researcher'})).status,403);
  assert.equal((await patch('/api/user/preferences',{audio_volume:101})).status,400);
  assert.equal((await patch('/api/user/preferences',{audio_volume:24})).data.preferences.audio_volume,24);
  const post=(action,body,actor)=>call('/api/web/auth/'+action,{actor,method:'POST',body});
  assert.equal((await post('login',{email:'no@example.test',password:'wrong'})).data.error,loginMessage);
  assert.equal((await post('login',{})).data.error,loginMessage);
  assert.equal((await post('register',{email:'new@example.test',password:'twelve-or-more',name:'New user',role:'explorer'})).data.verification_required,true);
  for(const email of ['owner@example.test','unknown@example.test'])
    assert.deepEqual((await post('forgot-password',{email})).data,{message:resetMessage});
  assert.equal((await post('send-verification',{},'unverified')).status,200);
  assert.equal((await post('verify-email',{email:'unverified@example.test',code:'123456'})).status,400);
  assert.equal((await post('verify-email',{email:'unverified@example.test',code:'654321'})).status,200);
  const reset={token:'fixture-one-use',new_password:'different-long-test-password'};
  assert.equal((await post('reset-password',reset)).status,200);
  assert.equal((await post('reset-password',reset)).status,400);
  assert.equal((await call('/api/web/auth/me',{actor:'owner'})).data.user,null);
});
test('generated answer citations resolve only against supplied excerpts and missing audits remain unmeasured',async()=>{
  const source={title:'Reference',quote:'Flux decreases during a transit.',source_url:'https://example.test/ref'};
  assert.equal(validateAnswer('No source', [source]).status,'insufficient_evidence');
  assert.equal(validateAnswer('Unlisted [2]', [source]).status,'insufficient_evidence');
  assert.equal(validateAnswer('https://invented.example [1]', [source]).status,'insufficient_evidence');
  const row=await generate({run:async()=>({response:'Flux decreases [1]',usage:{total_tokens:15}})},'qwen','Transit?','en',[source]);
  assert.equal(row.citations[0].source_url,source.source_url);
  const result=summarize([],[],{citation_support_min:.95,unsupported_abstention_min:.9,fabricated_references_max:0});
  assert.ok(result.every(r=>r.gates==='unmeasured'));
});

test('the paper guide credits the abstract and withholds it from generation after a correction', async t => {
  const stamp='2026-01-01T00:00:00Z', doi='10.1000/fixture-coverage', correction='10.1000/fixture-update';
  const write=value=>sql('SELECT nvip.record_paper($1::jsonb)',[JSON.stringify(value)]);
  await write({source:'arxiv',id:'local-paper',doi,title:'Fixture coverage paper',version:stamp,updated:stamp,
    url:'https://example.test/paper',published:'2026-01-01',rights:'https://creativecommons.org/licenses/by/4.0/',
    abstract:'A short test excerpt.',authors:['Fixture author']});
  await write({kind:'notice',doi,notice:correction,notice_type:'correction',updated:stamp});
  const data={language:'en',question:'Fixture coverage paper'};
  const search=await call('/api/assistant/ask',{actor:'member',method:'POST',body:{...data,tool:'papers'}});
  assert.equal(search.status,200);
  const [citation]=search.data.citations;
  assert.match(citation.required_notice,/Fixture author/);
  assert.ok(citation.required_notice.includes(correction));
  let called=false;
  t.mock.method(globalThis,'fetch',async () => Response.json({citations:[]}));
  const response=await call('/api/assistant/ask',{actor:'member',method:'POST',body:{...data,tool:'research'},
    overrides:{APPROVED_GENERATOR:'gemma',INFERENCE_SECRET:'local-fixture-service-secret-material',
      INFERENCE_ORIGIN:'https://fixture.azurewebsites.net',AI:{run:async()=>{called=true; return {};}}}});
  assert.equal(response.status,200);
  assert.equal(response.data.status,'insufficient_evidence');
  assert.equal(called,false);
});
