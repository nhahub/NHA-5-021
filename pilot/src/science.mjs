import { HttpError, integer } from './http.mjs';
export async function catalog(sql,url,release) {
  const p=url.searchParams;
  if(!release || !(await sql('SELECT 1 FROM nvip.catalog WHERE release_sha=$1 LIMIT 1',[release])).length) throw new HttpError(503,'The catalog database is unavailable.');
  const paged=p.has('limit')||p.has('offset'),limit=integer(p.get('limit')??40,1,100),offset=integer(p.get('offset')??0,0,1000000);
  const values=[release,(p.get('q')||'').trim().slice(0,100),p.get('mission')||'',p.get('priority')||'',limit+1,offset];
  const rows=await sql(`SELECT payload FROM nvip.catalog WHERE release_sha=$1 AND strpos(lower(candidate_id),lower($2))>0 AND ($3='' OR mission=$3)
   AND ($4='' OR priority=$4) ORDER BY (priority='high priority') DESC,score DESC,candidate_id LIMIT $5 OFFSET $6`,values);
  return {source:'neon-postgres',results:rows.slice(0,limit).map(r=>r.payload),...(paged?{limit,offset,next_offset:rows.length>limit?offset+limit:null}:{})};
}
export async function science(sql,url) {
  const [, , , kind, mission, candidate]=url.pathname.split('/');
  const params=url.searchParams;
  if(kind==='candidates' && mission && candidate) {
    const [row]=await sql('SELECT payload FROM nvip.candidates WHERE mission=$1 AND candidate_id=$2',[decodeURIComponent(mission),decodeURIComponent(candidate)]);
    if(!row) throw new HttpError(404,'Candidate absent from the relational catalog.');
    const signals=await sql('SELECT signal_id FROM nvip.signals WHERE mission=$1 AND candidate_id=$2 ORDER BY signal_id',[decodeURIComponent(mission),decodeURIComponent(candidate)]);
    return {candidate:row.payload,signal_ids:signals.map(s=>s.signal_id),source:'neon-postgres'};
  }
  if(!['candidates','signals','summary'].includes(kind)||mission) throw new HttpError(404,'Unknown science resource.');
  const scope=params.get('mission')||'';
  if(scope&&!['Kepler','TESS'].includes(scope)) throw new HttpError(400,'Invalid mission.');
  if(kind==='summary') return {source:'neon-postgres',results:await sql("SELECT * FROM nvip.mission_summary WHERE ($1='' OR mission=$1) ORDER BY mission",[scope])};
  const signal=kind==='signals';
  const allowed=new Set(['q','mission','star_id','limit','offset',...(signal?['linked','candidate_id','signal_id','label']:['disposition'])]);
  for (const key of params.keys()) if (!allowed.has(key)||params.getAll(key).length!==1) throw new HttpError(400,'Unexpected filter.');
  let values=[scope],where=["($1='' OR mission=$1)"];
  const column=signal?'signal_id':'candidate_id';
  for (const key of ['star_id',...(signal?['candidate_id','signal_id','label']:['disposition'])]) if(params.get(key)) {
    values.push(params.get(key)); where.push((key==='label'||key==='disposition'?"payload->>'"+key+"'":key)+'=$'+values.length);
  }
  if(params.has('linked')) {
    if(!['true','false'].includes(params.get('linked'))) throw new HttpError(400,'Invalid linked filter.');
    where.push('candidate_id IS '+(params.get('linked')==='true'?'NOT NULL':'NULL'));
  }
  if(params.get('q')) {values.push(params.get('q'));const n=values.length;where.push('(strpos(lower('+column+'),lower($'+n+'))>0 OR strpos(star_id,$'+n+')>0)');}
  const limit=integer(params.get('limit')??40,1,100),offset=integer(params.get('offset')??0,0,1000000);
  values.push(limit+1,offset);
  const result=await sql('SELECT payload FROM nvip.'+kind+' WHERE '+where.join(' AND ')+' ORDER BY mission,'+column+' LIMIT $'+(values.length-1)+' OFFSET $'+values.length,values);
  return {source:'neon-postgres',limit,offset,next_offset:result.length>limit?offset+limit:null,results:result.slice(0,limit).map(r=>r.payload)};
}
