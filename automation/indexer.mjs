import { createHash } from 'node:crypto';

export const defaultModel = 'e5-614241f6';
export function chunks(abstract) {
  const words = abstract.trim().split(/\s+/u);
  const out=[];
  for (let start=0;start<words.length;start+=110) {
    out.push(words.slice(start,start+132).join(' '));
    if(start+132>=words.length) break;
  }
  return out;
}
export function vector(values) {
  if (!Array.isArray(values) || values.length!==384 || !values.every(Number.isFinite)
    || Math.abs(values.reduce((sum,x)=>sum+x*x,0)-1)>.001) throw Error('Invalid encoder output');
  return JSON.stringify(values);
}
export function passageId(r) {
  return createHash('sha256').update(JSON.stringify([r.work,r.fingerprint,r.idx,r.passage])).digest('hex');
}

export async function indexNew(sql,encode,model) {
  const pending=await sql(`SELECT work,fingerprint,abstract FROM nvip.allowed_feed a WHERE NOT EXISTS
    (SELECT 1 FROM nvip.feed_vectors v WHERE v.citation_id IS NOT NULL AND v.model=$1 AND a.work=v.work AND v.fingerprint=a.fingerprint)
    ORDER BY a.work LIMIT 128`,[model]);
  for(const r of pending) {
    const passages=chunks(r.abstract);
    const vectors=await encode(passages,'passage',model);
    if(vectors.length!==passages.length) throw Error('Incomplete encoder output');
    const rows=passages.map((passage,idx)=>({idx,passage,embedding:vector(vectors[idx]),citation_id:passageId({...r,idx,passage})}));
    // Single-statement replacement. A failed batch never leaves part of an abstract visible.
    await sql(`WITH removed AS (DELETE FROM nvip.feed_vectors WHERE model=$1 AND work=$2 AND idx >= $5)
      INSERT INTO nvip.feed_vectors(model,work,fingerprint,idx,passage,embedding,citation_id)
      SELECT $1,$2,$3,idx,passage,embedding::vector,citation_id FROM jsonb_to_recordset($4)
      AS r(idx integer,passage text,embedding text,citation_id text)
      ON CONFLICT (model,work,idx) DO UPDATE SET
      fingerprint=excluded.fingerprint,passage=excluded.passage,embedding=excluded.embedding,citation_id=excluded.citation_id`,
      [model,r.work,r.fingerprint,JSON.stringify(rows),rows.length]);
  }
  return pending.length;
}
export function fuse(semantic,lexical) {
  const ranks=new Map();
  for(const results of [lexical,semantic]) {
    results.forEach((item,i)=>{
      const id=passageId(item), previous=ranks.get(id);
      ranks.set(id,{item,score:(previous?.score??0)+1/(61+i)});
    });
  }
  const seen=new Set(), citations=[];
  for(const {item} of [...ranks.values()].sort((a,b)=>b.score-a.score)) {
    if(seen.has(item.work)) continue;
    seen.add(item.work);
    citations.push({document_id:item.work,passage_id:passageId(item),title:item.title,source_url:item.url,
      quote:item.passage,required_notice:item.authors.join(', ')+' · '+item.rights});
    if(citations.length===3) break;
  }
  return citations;
}
export async function evidence(sql,encode,model,query) {
  const [q]=await encode([query],'query',model);
  const ranked=await sql(`WITH visible AS MATERIALIZED (
    SELECT work,fingerprint,idx,passage,title,url,authors,rights,
      1-(embedding <=> $2::vector) AS similarity,
      ts_rank_cd(to_tsvector('english',title||' '||passage),plainto_tsquery('english',$3)) AS keyword
    FROM nvip.live_vectors WHERE model=$1)
    (SELECT 'semantic' AS kind,* FROM visible WHERE similarity >= 0.8 ORDER BY similarity DESC,work,idx LIMIT 30)
    UNION ALL (SELECT 'lexical' AS kind,* FROM visible WHERE keyword>0 ORDER BY keyword DESC,work,idx LIMIT 30)`,
    [model,vector(q),query]);
  const results=(kind,score)=>ranked.filter(r=>r.kind===kind).sort((a,b)=>b[score]-a[score] || a.work.localeCompare(b.work) || a.idx-b.idx);
  return fuse(results('semantic','similarity'),results('lexical','keyword'));
}
