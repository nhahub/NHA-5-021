import { XMLParser } from 'fast-xml-parser';
import { HttpError, integer } from './http.mjs';

export const collections={'arxiv-astronomy':'physics:astro-ph','arxiv-imagery':'eess:eess:IV',ntrs:null,'crossref-updates':null};
const topics=/exoplanet|planetary transit|transiting planet|light[ -]?curve|time[- ]domain astronomy|earth observation|remote sensing|satellite imag|land.cover|lunar|moon resource/i;
const xml=new XMLParser({ignoreAttributes:false,removeNSPrefix:true,processEntities:true,parseTagValue:false});
const list=value=>value==null?[]:Array.isArray(value)?value:[value];
const day=value=>new Date(value).toISOString().slice(0,10);
export const nextDay=value=>day(Date.parse(value)+86400000);
export function normalizeDOI(value) {
  const s=String(value||'').trim().replace(/^https?:\/\/(?:dx\.)?doi\.org\//i,'').toLowerCase();
  return /^10\.\d{4,9}\/[^\s<>"']{1,240}$/.test(s)?s:null;
}
function clear(value) { return typeof value==='string'?value.replace(/\s+/g,' ').trim():''; }
function licenseAllowsAbstract(rights) { return /^https?:\/\/creativecommons\.org\/(?:licenses\/by\/4\.0|publicdomain\/zero\/1\.0)\/?$/i.test(rights); }
export function arxivPage(source,text) {
  if(/<!DOCTYPE|<!ENTITY/i.test(text)) throw Error('Unexpected XML document type.');
  const x=xml.parse(text)['OAI-PMH'];
  if(x?.error?.['@_code']==='noRecordsMatch') return {records:[],next:null};
  if(x?.error?.['@_code']==='badResumptionToken') return {records:[],restart:true};
  if(!x?.ListRecords) throw Error('Unexpected archive response.');
  const records=[];
  for(const record of list(x.ListRecords.record)) {
    const header=record.header, id=String(header.identifier||'').replace(/^oai:arXiv.org:/,'');
    if(!id||!header.datestamp) throw Error('Missing archive identifier.');
    const meta=record.metadata?.arXiv;
    const removed=header['@_status']==='deleted'||/^(?:withdrawn\b|this (?:paper|article|submission) (?:has been|is) withdrawn\b)/i.test(clear(meta?.comments));
    if(!removed && !meta) throw Error('Missing arXiv metadata.');
    if(!removed && !topics.test([meta.title,meta.abstract,meta.categories].join(' '))) continue;
    const rights=clear(meta?.license);
    const authors=list(meta?.authors?.author).map(a=>[a.forenames,a.keyname].filter(Boolean).join(' ')).filter(Boolean);
    records.push({source:'arxiv',id,version:header.datestamp,updated:header.datestamp,doi:normalizeDOI(meta?.doi),
      title:clear(meta?.title),url:'https://arxiv.org/abs/'+id,published:meta?.created||null,rights,withdrawn:removed,
      abstract:licenseAllowsAbstract(rights)&&authors.length?clear(meta.abstract).slice(0,8000):'',authors});
  }
  const token=x.ListRecords.resumptionToken;
  return {records,next:typeof token==='string'?token||null:token?.['#text']||null};
}
export function nasaPage(data,offset,limit) {
  if(!Array.isArray(data.results)||!Number.isFinite(data.stats?.total)) throw Error('Unexpected NASA metadata.');
  const records=data.results.filter(r=>r.withdrawn===true||topics.test([r.title,r.abstract,...(r.keywords||[])].join(' '))).map(r=>{
    if(!r.id||!r.modified||!r.title) throw Error('Missing NASA record fields.');
    const pub=list(r.publications)[0]||{};
    return {source:'ntrs',id:String(r.id),version:r.modified,updated:r.modified,doi:normalizeDOI(r.doi||pub.doi),
      title:clear(r.title),url:'https://ntrs.nasa.gov/citations/'+r.id,published:pub.publicationDate||r.distributionDate||null,
      rights:r.copyright?.determinationType||null,withdrawn:r.withdrawn===true,abstract:'',authors:list(r.authorAffiliations).map(a=>clear(a.meta?.author?.name)).filter(Boolean),relation:{venue:clear(pub.publicationName)}};
  });
  if(data.results.length===0 && offset<data.stats.total) throw Error('Premature NASA pagination end.');
  return {records,next:offset+data.results.length<data.stats.total?String(offset+data.results.length):null};
}
async function checked(url,init={},request=fetch) {
  const response=await request(url,{...init,signal:AbortSignal.timeout(25000)});
  if(!response.ok) {
    const retry=response.headers.get('Retry-After');
    const delay=/^\d+$/.test(retry||'')?Number(retry):Math.max(0,(Date.parse(retry)-Date.now())/1000);
    const err=Error('Source HTTP '+response.status);
    err.status=response.status;
    err.retrySeconds=Math.min(2147483647,Math.max(60,Number.isFinite(delay)?Math.ceil(delay):900));
    throw err;
  }
  return response;
}
export async function sourcePage(source,date,cursor,contact,request=fetch) {
  if(source==='crossref-updates') return crossrefPage(date,cursor,contact,request);
  if(source==='ntrs') {
    const offset=Number(cursor||0),size=30;
    const response=await checked('https://ntrs.nasa.gov/api/citations/search',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({modified:{gte:date,lt:nextDay(date)},page:{from:offset,size},sort:{field:'id',order:'asc'}})},request);
    return nasaPage(await response.json(),offset,size);
  }
  if(!Object.hasOwn(collections,source)) throw Error('Unknown metadata source.');
  const url=new URL('https://oaipmh.arxiv.org/oai');
  url.search=new URLSearchParams(cursor?{verb:'ListRecords',resumptionToken:cursor}:
    {verb:'ListRecords',metadataPrefix:'arXiv',set:collections[source],from:date,until:date});
  return arxivPage(source,await (await checked(url,{},request)).text());
}
function throttled(error) {
  return error.status===429 || error.status===503;
}
async function deferCrossref(sql,error) {
  // Invalidate any in-flight page commit so it cannot clear the provider's cooldown.
  await sql(`UPDATE nvip.harvest SET last_error='Crossref temporarily unavailable',
    revision=revision+1,retry_after=greatest(retry_after,now()+make_interval(secs=>$1))
    WHERE source='crossref-updates'`,[error.retrySeconds]);
}
export async function refresh(sql,now=new Date(),fetchPage=sourcePage,sources=Object.keys(collections),maxPages=8) {
  const yesterday=day(now.getTime()-86400000);
  for(const source of sources) {
    await sql('INSERT INTO nvip.harvest(source,day) VALUES($1,$2) ON CONFLICT(source) DO NOTHING',[source,yesterday]);
    for(let page=0;page<maxPages;page++) {
      const [state]=await sql('SELECT day::text,cursor,revision FROM nvip.harvest WHERE source=$1 AND day<=$2 AND (retry_after IS NULL OR retry_after<=now())',[source,yesterday]);
      if(!state) break;
      try {
        if(page>0 && source.startsWith('arxiv-') && fetchPage===sourcePage) await new Promise(resolve=>setTimeout(resolve,3100));
        const data=await fetchPage(source,state.day,state.cursor);
        const [commit]=await sql('SELECT nvip.record_page($1,$2,$3::jsonb,$4,$5) AS ok',
          [source,state.revision,JSON.stringify(data.records),data.next||null,Boolean(data.restart)]);
        if(!commit.ok) break;
      } catch(err) {
        if(source==='crossref-updates' && throttled(err)) {
          await deferCrossref(sql,err);
          break;
        }
        await sql("UPDATE nvip.harvest SET last_error=$2,retry_after=now()+make_interval(secs=>$3) WHERE source=$1 AND revision=$4",
          [source,'Metadata source temporarily unavailable',err.retrySeconds||900,state.revision]);
        break;
      }
    }
  }
}
function metadataURL(path,params,contact) {
  const url=new URL('https://api.crossref.org/works'+path);
  url.search=new URLSearchParams(params);
  if(contact) url.searchParams.set('mailto',contact);
  return url;
}
function noticeRows(work,original) {
  const notice=normalizeDOI(work.DOI),updated=work.indexed?.['date-time'];
  if(!notice||!updated) throw Error('Invalid Crossref notice.');
  return list(work['update-to']).flatMap(t=>{
    const doi=normalizeDOI(t.DOI);
    if(!doi||original && doi!==original) return [];
    return [{kind:'notice',doi,notice,notice_type:clear(t.type).toLowerCase()||'update',updated}];
  });
}
async function crossrefPage(date,cursor,contact,request) {
  // Persist inclusive time ranges. Their boundaries remain usable after Crossref cursors expire.
  const ranges=cursor?JSON.parse(cursor):[[Date.parse(date),Date.parse(nextDay(date))]];
  const [start,end,offset=0]=ranges.shift(),format=n=>new Date(n).toISOString().slice(0,19);
  const filter='is-update:true,from-index-date:'+format(start)+',until-index-date:'+format(end);
  const url=metadataURL('',{filter,rows:500,offset,select:'DOI,update-to,indexed',sort:'indexed',order:'asc'},contact);
  const page=(await (await checked(url,{},request)).json()).message;
  if(!Array.isArray(page?.items)||!Number.isInteger(page['total-results'])) throw Error('Invalid Crossref page.');
  const more=offset+page.items.length<page['total-results'];
  let records=[];
  if(more&&end-start>1000) {
    const mid=start+Math.floor((end-start)/2000)*1000;
    ranges.unshift([start,mid],[mid,end]);
  } else {
    records=page.items.flatMap(item=>noticeRows(item));
    if(more) {
      const following=offset+page.items.length;
      if(!page.items.length||following>=10000) throw Error('Too many notices in one second.');
      ranges.unshift([start,end,following]);
    }
  }
  return {records,next:ranges.length?JSON.stringify(ranges):null};
}

export async function crossref(sql,contact,now=new Date(),request=fetch) {
  // Daily indexed notices catch new changes even when an old DOI has no forward relation.
  await refresh(sql,now,(s,d,c)=>sourcePage(s,d,c,contact,request),['crossref-updates'],4);
  const pending=await sql("SELECT doi FROM nvip.papers WHERE doi IS NOT NULL GROUP BY doi HAVING max(crossref_checked) IS NULL OR max(crossref_checked)<now()-interval '30 days' ORDER BY max(crossref_checked) ASC NULLS FIRST,doi LIMIT 4");
  for(const {doi} of pending) {
    const [state]=await sql("SELECT 1 AS ready FROM nvip.harvest WHERE source='crossref-updates' AND (retry_after IS NULL OR retry_after<=now())");
    if(!state) break;
    try {
      let res;
      try {
        res=await checked(metadataURL('/'+encodeURIComponent(doi),{},contact),{},request);
      } catch(error) {
        if(error.status!==404) throw error;
        await sql('UPDATE nvip.papers SET crossref_checked=now() WHERE doi=$1',[doi]);
        continue;
      }
      const work=(await res.json()).message;
      if(normalizeDOI(work?.DOI)!==doi||!work.indexed?.['date-time']||!clear(work.title?.[0])) continue;
      // Initial reconciliation also retrieves corrections that predate the pilot's daily feed.
      const noticesURL=metadataURL('',{filter:'updates:'+doi,rows:1000,select:'DOI,update-to,indexed'},contact);
      const found=(await (await checked(noticesURL,{},request)).json()).message;
      if(!Array.isArray(found?.items)||found.items.length!==found['total-results']) throw Error('Incomplete Crossref notice page.');
      const notices=found.items.flatMap(item=>noticeRows(item,doi));
      for(const u of list(work['updated-by'])) {
        const notice=normalizeDOI(u.DOI);
        if(notice) notices.push({kind:'notice',doi,notice,notice_type:clear(u.type).toLowerCase()||'update',updated:work.indexed['date-time']});
      }
      const relation={...work.relation,venue:clear(work['container-title']?.[0])};
      const authors=list(work.author).map(a=>clear([a.given,a.family].filter(Boolean).join(' '))||clear(a.name)).filter(Boolean);
      const date=work.published?.['date-parts']?.[0];
      const row={source:'crossref',id:doi,doi,version:work.indexed['date-time'],updated:work.indexed['date-time'],
        title:clear(work.title[0]),url:'https://doi.org/'+doi,published:Array.isArray(date)?date.map((n,i)=>String(n).padStart(i?2:4,'0')).join('-'):null,
        rights:list(work.license).map(l=>l.URL).filter(Boolean).join(' '),withdrawn:list(relation['is-retracted-by']).length>0,relation,authors,abstract:''};
      await sql('SELECT nvip.record_paper(item) FROM jsonb_array_elements($1::jsonb) AS batch(item)',[JSON.stringify([row,...notices,...noticeRows(work)])]);
      await sql('UPDATE nvip.papers SET crossref_checked=now() WHERE doi=$1',[doi]);
    } catch(error) {
      if(throttled(error)) {
        await deferCrossref(sql,error);
        break;
      }
    }
  }
}
// Remove English request framing only at the start. Scientific terms keep AND semantics.
function paperTopic(query) {
  const prompt = query.replace(/[?.!]+$/, '').trim();
  const request = /^(?:(?:please|(?:can|could|would) you)\s+)*(?:find|show(?: me)?|search for|list|recommend|retrieve|i(?: am|'m) looking for|are there(?: any)?)\s+/i;
  const publications = /^(?:(?:any|some)\s+)?(?:research\s+)?(?:papers?|articles?|publications?|studies)(?:\s+(?:on|about|concerning|related to)\b\s*|$)/i;
  const afterRequest = prompt.replace(request, '');
  return publications.test(afterRequest) ? afterRequest.replace(publications, '').trim() : prompt;
}
export async function lookup(sql,url) {
  const p=url.searchParams, raw=p.get('id'), id=normalizeDOI(raw)||raw, q=(p.get('q')||'').trim();
  for(const key of p.keys()) if(!['id','q','limit','offset'].includes(key)||p.getAll(key).length!==1) throw new HttpError(400,'Invalid paper search parameter.');
  if(p.has('id') && (!id||p.size!==1) || !id&&!q || q.length>500 || (id||'').length>300) throw new HttpError(400,'Enter one paper identifier or a search query.');
  const limit=integer(p.get('limit')??10,1,20),offset=integer(p.get('offset')??0,0,10000);
  if(offset+limit>10000) throw new HttpError(400,'Refine your search.');
  const topic=paperTopic(q);
  if(!id && !topic) return {results:[],next_offset:null};
  const rows=await sql(`SELECT coalesce(p.doi,p.source||':'||p.source_id) AS id,p.doi,p.title,left(p.published,10) AS "publicationDate",p.url,
    p.source AS provenance,p.rights,p.abstract,p.authors,p.relation,p.venue,p.source_updated AS "updatedDate"
    FROM nvip.paper_search p
    CROSS JOIN LATERAL (SELECT
      setweight(to_tsvector('english',p.alternate_titles),'A') ||
      setweight(to_tsvector('english',p.authors::text),'B') ||
      setweight(to_tsvector('english',p.abstract),'C') AS document) ranked
    CROSS JOIN (SELECT plainto_tsquery('english',$6) AS terms) search
    WHERE ($1::text IS NULL OR p.doi=$1 OR $1=ANY(p.aliases))
    AND ($2='' OR $2=ANY(p.aliases) OR p.doi=$3::text OR
      ranked.document @@ search.terms)
    ORDER BY ($2=ANY(p.aliases) OR coalesce(p.doi=$3,false)) DESC,
      ts_rank(ranked.document,search.terms) DESC,p.published DESC NULLS LAST,p.source,p.source_id LIMIT $4 OFFSET $5`,[id,q,normalizeDOI(q)||normalizeDOI(topic),limit+1,offset,topic]);
  if(id&&!rows.length) throw new HttpError(404,'Unknown paper.');
  const sources={ntrs:'NASA STI Compliance and Distribution Services',arxiv:'arXiv',crossref:'Crossref'};
  const format=row=>({...row,institution:sources[row.provenance],sourceType:'Publication metadata'});
  return id?{record:format(rows[0])}:{results:rows.slice(0,limit).map(format),next_offset:rows.length>limit?offset+limit:null};
}
