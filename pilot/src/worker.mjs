import { neon } from '@neondatabase/serverless';
import { generate, models } from './generation.mjs';
import { account, mailEnabled, principal, verificationMode } from './auth.mjs';
import { body, HttpError, json, readBytes, trustedMutation } from './http.mjs';
import { collections, crossref, lookup, refresh } from './papers.mjs';
import { catalog, science } from './science.mjs';
import { researcher, workspaces } from './workspaces.mjs';

const protectedPost=['/api/assistant/ask','/api/priority','/api/classify/image','/api/research/ask','/api/research/conversations'];
const signedPaths=new Set(['/api/pilot/evidence', ...protectedPost]);
const nativePost=new Set([...protectedPost,'/api/classify/tabular',
  '/api/student/chat','/api/student/simulate','/api/v1/images/predict-change','/api/research/speak']);
const nativeGet=new Set(['/api/metrics','/api/health','/api/student/overview','/api/research/knowledge']);
function db(env,writer=false) {
  const uri=writer?env.HARVEST_DATABASE_URL:env.DATABASE_URL;
  if(!uri) throw new HttpError(503,'Staging database is not configured.');
  const client=neon(uri);
  return (statement,params=[])=>client.query(statement,params);
}
async function limit(binding,key) {
  if(!binding) throw new HttpError(503,'Rate limiting is unavailable.');
  if(!(await binding.limit({key})).success) throw new HttpError(429,'Too many requests. Try again later.');
}
async function native(request,env,path,url,role,bytes) {
  if(!env.INFERENCE_ORIGIN) throw new HttpError(503,'Native inference is not configured.');
  const origin=new URL(env.INFERENCE_ORIGIN);
  if(origin.protocol!=='https:'||!origin.hostname.endsWith('.azurewebsites.net')||origin.username||origin.password) throw new HttpError(503,'Invalid inference origin.');
  const target=new URL(path,origin.origin);
  target.search=url.search;
  const headers=new Headers({Accept:'application/json','X-NVIP-Request':'1'});
  if(bytes) headers.set('Content-Type',request.headers.get('Content-Type')||'application/json');
  if(!env.INFERENCE_SECRET||env.INFERENCE_SECRET.length<32) throw new HttpError(503,'Native identity bridge is not configured.');
  const encoder=new TextEncoder();
  const hex=b=>Array.from(new Uint8Array(b),v=>v.toString(16).padStart(2,'0')).join('');
  const key=await crypto.subtle.importKey('raw',encoder.encode(env.INFERENCE_SECRET),{name:'HMAC',hash:'SHA-256'},false,['sign']);
  const sign=async message=>hex(await crypto.subtle.sign('HMAC',key,encoder.encode(message)));
  headers.set('X-NVIP-Origin-Token',await sign('nvip-native-origin'));
  if(signedPaths.has(path)) {
    const time=String(Math.floor(Date.now()/1000)),nonce=crypto.randomUUID();
    const sum=hex(await crypto.subtle.digest('SHA-256',bytes));
    const message=['POST',path,role,time,nonce,sum].join('\n');
    const sig=await sign(message);
    for(const [name,value] of Object.entries({Role:role,Time:time,Nonce:nonce,Signature:sig})) headers.set('X-NVIP-Edge-'+name,value);
  }
  const result=await fetch(target,{method:request.method,headers,body:bytes,redirect:'manual',signal:AbortSignal.timeout(45000)});
  if(!result.headers.get('content-type')?.includes('application/json') && !(path==='/api/research/speak'&&result.ok&&result.headers.get('content-type')?.startsWith('audio/'))) throw new HttpError(503,'Inference service returned an unexpected response.');
  return new Response(result.body,{status:result.status,headers:{'Content-Type':result.headers.get('Content-Type'),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}});
}
function paperCitation(paper) {
  const notices=Array.isArray(paper.relation?.notices) ? paper.relation.notices : [];
  const credits=[paper.authors?.join(', '),paper.rights].filter(Boolean);
  for(const item of notices) credits.push(item.type+' · https://doi.org/'+item.doi);
  return {title:paper.title,document_id:paper.id,source_url:paper.url,quote:paper.abstract,required_notice:credits.join(' · ')};
}
export async function route(request,env,services={}) {
  const url=new URL(request.url),path=url.pathname;
  if(!path.startsWith('/api/')) return env.ASSETS.fetch(request);
  if(!env.PUBLIC_ORIGIN||url.origin!==env.PUBLIC_ORIGIN) throw new HttpError(503,'Staging origin is not configured.');
  const method=request.method;
  if(!['GET','POST','PATCH','PUT'].includes(method)) throw new HttpError(405,'Unsupported method.');
  if(method!=='GET') trustedMutation(request,env.PUBLIC_ORIGIN);
  if(path==='/api/pilot/capabilities') return json({recovery:mailEnabled(env),verification_mode:mailEnabled(env)?verificationMode(env):null,paper_feed:true});
  const sql=services.sql||db(env);
  if(path.startsWith('/api/web/auth/')) {
    const action=path.slice('/api/web/auth/'.length);
    if(!['login','register','logout','me','forgot-password','reset-password','profile','password','send-verification','verify-email'].includes(action)) throw new HttpError(404,'Unknown account route.');
    if(method!=='GET') await limit(env.ACCOUNT_LIMIT,request.headers.get('CF-Connecting-IP')||'local');
    return account(request,env,sql,action,services.provider);
  }
  if(path==='/api/catalog'&&method==='GET') return json(await catalog(sql,url,env.CATALOG_SHA));
  if(path==='/api/health'&&method==='GET') {
    const rows=await sql('SELECT DISTINCT mission FROM nvip.catalog WHERE release_sha=$1',[env.CATALOG_SHA||'']);
    if(rows.length!==2) throw new HttpError(503,'Both science catalogs must be available.');
    const res=await native(request,env,path,url,null);
    if(!res.ok) throw new HttpError(503,'Native health unavailable.');
    const result=await res.json();
    return json({...result,source:'neon-postgres',hosting:'cloudflare',native_commit:result.deployment_commit,deployment_commit:env.RELEASE_COMMIT||null});
  }
  const row=await principal(request,env,sql,services.provider);
  if(!row) throw new HttpError(401,'Sign in to use this feature.');
  if(path.startsWith('/api/student/') && row.role!=='student') throw new HttpError(403,'This tool requires a Student account.');
  if(path==='/api/pilot/evidence') throw new HttpError(404,'Unknown API route.');
  if(path.startsWith('/api/workspaces')) return workspaces(request,url,sql,row);
  if(path==='/api/user/preferences') {
    const defaults={audio_muted:false,audio_volume:70,high_contrast:false,reduced_motion:false,color_palette:'default',text_scale:1,updated_at:null};
    if(method==='GET') return json({preferences:{...defaults,...(await sql('SELECT preferences FROM nvip.people WHERE user_id=$1',[row.user_id]))[0].preferences}});
    if(!['PUT','PATCH'].includes(method)) throw new HttpError(405,'Unsupported method.');
    const prefs=await body(request,4096);
    const types={audio_muted:'boolean',audio_volume:'number',high_contrast:'boolean',reduced_motion:'boolean',color_palette:'string',text_scale:'number'};
    if(Object.entries(prefs).some(([k,v])=>!Object.hasOwn(types,k)||typeof v!==types[k]||typeof v==='number'&&!Number.isFinite(v))) throw new HttpError(400,'Invalid preference.');
    if(!Object.keys(prefs).length || ('audio_volume' in prefs && (!Number.isInteger(prefs.audio_volume)||prefs.audio_volume<0||prefs.audio_volume>100)) ||
       ('text_scale' in prefs && (prefs.text_scale<.5||prefs.text_scale>3)) ||
       ('color_palette' in prefs && (!prefs.color_palette.trim()||prefs.color_palette.length>50))) throw new HttpError(400,'Invalid preference.');
    prefs.updated_at=new Date().toISOString();
    const [saved]=await sql('UPDATE nvip.people SET preferences=preferences||$2::jsonb WHERE user_id=$1 RETURNING preferences',[row.user_id,JSON.stringify(prefs)]);
    return json({preferences:{...defaults,...saved.preferences}});
  }
  if(path.startsWith('/api/science/')&&method==='GET') {
    if(path==='/api/science/signals') researcher(row);
    return json(await science(sql,url));
  }
  if((path.startsWith('/api/research/')&&!['/api/research/speak','/api/research/knowledge'].includes(path))||path==='/api/classify/image'||path==='/api/priority') researcher(row);
  if(path==='/api/research/papers'&&method==='GET') return json(await lookup(sql,url));
  if(path==='/api/research/paper-sync'&&method==='GET') {
    const rows=await sql('SELECT source,day::text AS next_day,last_success,last_error FROM nvip.harvest ORDER BY source');
    return json({sources:rows,expected_sources:Object.keys(collections)});
  }
  if(method==='GET'&&nativeGet.has(path)) return native(request,env,path,url,row.role);
  if(method!=='POST'||!nativePost.has(path)) throw new HttpError(404,'Unknown API route.');
  await limit(env.SCIENCE_LIMIT,row.user_id);
  const image=path==='/api/v1/images/predict-change';
  const bytes=await readBytes(request,image?16*1024*1024:path==='/api/classify/image'?1500000:65536);
  if(path==='/api/assistant/ask') {
    let data;
    try { data=JSON.parse(new TextDecoder().decode(bytes)); } catch { throw new HttpError(400,'Invalid question.'); }
    if(!data||typeof data.question!=='string'||!data.question.trim()||data.question.length>2000) throw new HttpError(400,'Invalid question.');
    if(['research','papers','priority'].includes(data.tool)||row.role==='researcher') researcher(row);
    if (!['en','ar'].includes(data.language||'en')) throw new HttpError(400,'Choose English or Arabic.');
    if (data.tool==='research' && Object.hasOwn(models,env.APPROVED_GENERATOR||'')) {
      const language=data.language||'en';
      const evidenceBody=new TextEncoder().encode(JSON.stringify({question:data.question,language}));
      const evidenceRequest=await native(request,env,'/api/pilot/evidence',url,row.role,evidenceBody);
      let citations=evidenceRequest.ok?(await evidenceRequest.json()).citations:[];
      const query=new URL(url); query.search=new URLSearchParams({q:data.question.slice(0,500),limit:'2'});
      const feed=await lookup(sql,query);
      // A corrected paper is searchable with its notice. Use its abstract for generation only after review.
      const newEvidence=feed.results.filter(p=>p.abstract && p.rights && p.authors?.length && !p.relation?.notices?.length).map(paperCitation);
      citations=[...newEvidence,...citations].slice(0,3);
      if(citations.length && env.AI) {
        try {
          const result=await generate(env.AI,env.APPROVED_GENERATOR,data.question,language,citations);
          if(result.status==='answered') return json({...result,language,route_key:'assistant'});
        } catch { /* Provider quota and availability never remove evidence search. */ }
      }
      return json({status:citations.length?'sources':'insufficient_evidence',language,route_key:'assistant',citations,
          answer:language==='ar'?'راجع المقاطع المتاحة ومصادرها.':'Review the available excerpts and their sources.'});
    }
    if(data.tool==='papers') {
      const u=new URL(url); u.search=new URLSearchParams({q:data.question.slice(0,500),limit:'4'});
      const results=await lookup(sql,u);
      return json({status:results.results.length?'sources':'insufficient_evidence',language:data.language,route_key:'papers',
         answer:data.language==='ar'?'نتائج البحث في فهرس الأوراق العلمية.':'Results from the synchronized paper index.',
         citations:results.results.map(paperCitation)});
    }
  }
  return native(request,env,path,url,row.role,bytes);
}
export default {
  async fetch(request,env) {
    try {return await route(request,env);}
    catch(e) {return json({error:e instanceof HttpError?e.message:'The staging service is temporarily unavailable.'},e instanceof HttpError?e.status:503);}
  },
  async scheduled(controller,env,context) {
    const sources={'17 2 * * *':'arxiv-astronomy','22 2 * * *':'arxiv-imagery','27 2 * * *':'ntrs'};
    const sql=db(env,true),date=new Date(controller.scheduledTime);
    if(controller.cron==='32 2 * * *') context.waitUntil(crossref(sql,env.CROSSREF_CONTACT,date));
    else if(sources[controller.cron]) context.waitUntil(refresh(sql,date,undefined,[sources[controller.cron]]));
  }
};
