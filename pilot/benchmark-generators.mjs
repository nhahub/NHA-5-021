import { createHash } from 'node:crypto';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { generate, models } from './src/generation.mjs';

const sha = value => createHash('sha256').update(value).digest('hex');
const read = async file => JSON.parse(await readFile(file, 'utf8'));
const save = (file, rows) => writeFile(file, JSON.stringify(rows, null, 2) + '\n', 'utf8');
const recordId = (key, item, snapshot) => sha([snapshot, key, item.id, item.language].join('|')).slice(0, 20);

export function summarize(rows, reviews, thresholds) {
  const notes = new Map(reviews.map(r => [r.id, r]));
  if (notes.size !== reviews.length) throw Error('Duplicate audit IDs.');
  const output = [];
  for (const key of Object.keys(models)) for (const language of ['en','ar']) {
    const matches = rows.filter(r => r.model === key && r.language === language);
    let claims = 0, supported = 0, fabrications = 0, abstained = 0, full = 0, reviewed = 0;
    for (const r of matches) {
      const n = notes.get(r.id);
      if (!r.complete || !n || typeof n.full_answer !== 'boolean' || typeof n.appropriate_abstention !== 'boolean' ||
          ![n.claims,n.supported,n.fabricated_references].every(v => Number.isInteger(v) && v >= 0) ||
          n.supported > n.claims || (n.full_answer && !n.claims)) continue;
      reviewed++;
      claims += n.claims; supported += n.supported; fabrications += n.fabricated_references;
      if (r.answerable && n.full_answer) full++;
      if (!r.answerable && n.appropriate_abstention) abstained++;
    }
    const negative = matches.filter(r => !r.answerable).length;
    const measured = matches.filter(r => r.complete);
    const latency = measured.map(r => r.latency_ms).sort((a,b) => a-b);
    const quota = measured.map(r => r.usage?.total_tokens);
    const neurons = measured.map(r => r.usage?.neurons);
    const enough = reviewed === matches.length && matches.length > 0 && negative > 0 && claims > 0;
    output.push({model:key,language,expected:matches.length,complete:measured.length,reviewed,
      claim_support:claims ? supported/claims : null,fabrications,appropriate_abstention:negative ? abstained/negative : null,
      answerable:matches.length-negative,fully_answered:full,median_ms:latency.length?latency[Math.floor((latency.length-1)/2)]:null,
      p95_ms:latency.length?latency[Math.ceil(.95*latency.length)-1]:null,
      total_tokens:quota.length&&quota.every(Number.isFinite)?quota.reduce((a,b)=>a+b,0):null,
      total_neurons:neurons.length&&neurons.every(Number.isFinite)?neurons.reduce((a,b)=>a+b,0):null,
      gates:!enough?'unmeasured':supported/claims>=thresholds.citation_support_min &&
        abstained/negative>=thresholds.unsupported_abstention_min && fabrications<=thresholds.fabricated_references_max ? 'pass':'fail'});
  }
  return output;
}

async function main([mode,file,dir]) {
  if (!['prepare','run','score'].includes(mode)||!file||!dir) throw Error('Usage: node benchmark-generators.mjs prepare|run|score FIXED_EVIDENCE.json LOCAL_OUTPUT');
  const bytes = await readFile(file), snapshot = sha(bytes);
  const protocol = await read(new URL('../AI/evaluations/2026-12-07/retrieval.json',import.meta.url));
  if (snapshot !== protocol.fixed_evidence_sha256) throw Error('Evidence checksum differs from the frozen panel.');
  const gates = (await read(new URL('../AI/evaluations/2026-12-07/gates.json',import.meta.url))).assistant;
  const panel = JSON.parse(bytes);
  await mkdir(dir,{recursive:true});
  const tasks = Object.keys(models).flatMap(key => panel.map(item => ({key,item,id:recordId(key,item,snapshot)})));
  const manifest = {evidence_sha256:snapshot,models,requests:tasks.length,language_cases:panel.length};
  await save(join(dir,'manifest.json'),manifest);
  const responseFile = join(dir,'responses.json');
  let completed;
  try { completed = await read(responseFile); } catch(e) { if(e.code!=='ENOENT') throw e; completed=[]; }
  const previous = new Map(completed.map(r=>[r.id,r]));
  if(mode==='run') {
    const account=process.env.CLOUDFLARE_ACCOUNT_ID, token=process.env.CLOUDFLARE_API_TOKEN;
    if(!/^[a-fA-F0-9]{32}$/.test(account||'')||!token) throw Error('Configure a staging Workers AI run token and account outside the repository.');
    const binding={async run(model,input) {
      const response=await fetch('https://api.cloudflare.com/client/v4/accounts/'+account+'/ai/run/'+model,{
        method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},
        body:JSON.stringify(input),signal:AbortSignal.timeout(60000)});
      if(!response.ok) throw Error('Cloudflare HTTP '+response.status);
      const result=await response.json();
      if(!result.success||!result.result) throw Error('Workers AI returned no result.');
      return result.result;
    }};
    for(const {id,key,item} of tasks) {
      if(previous.get(id)?.complete) continue;
      const start=performance.now();
      try {
        const result=await generate(binding,key,item.question,item.language,item.evidence,{audit:true});
        previous.set(id,{...result,id,model:key,language:item.language,answerable:item.answerable,latency_ms:Math.round(performance.now()-start),complete:true});
      } catch(e) {
        console.error('Stopped at',id,e.name);
        break;
      }
      await save(responseFile,[...previous.values()]);
    }
  }
  const rows=tasks.map(({id,key,item})=>previous.get(id)||{id,model:key,language:item.language,answerable:item.answerable,complete:false});
  if(mode!=='score') {
    const blind=tasks.filter(t=>previous.get(t.id)?.complete).map(({item,id})=>({
      id,question:item.question,evidence:item.evidence,raw_answer:previous.get(id).raw_answer,displayed_answer:previous.get(id).answer,status:previous.get(id).status,
      full_answer:null,claims:null,supported:null,fabricated_references:null,appropriate_abstention:null
    })).sort((a,b)=>a.id.localeCompare(b.id));
    await save(join(dir,'blind-template.json'),blind);
  }
  let review=[];
  if(mode==='score') review=await read(join(dir,'human-audit.json'));
  const report=summarize(rows,review,gates);
  await save(join(dir,'summary.json'),{...manifest,results:report});
  console.log(JSON.stringify({expected:rows.length,completed:rows.filter(r=>r.complete).length,results:report.map(r=>[r.model,r.language,r.gates])}));
  if(mode==='run'&&rows.some(r=>!r.complete)) process.exitCode=2;
}
if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href)
  main(process.argv.slice(2)).catch(e=>{console.error(e.message);process.exitCode=1;});
