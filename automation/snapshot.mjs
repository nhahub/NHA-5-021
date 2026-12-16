import { passageId } from './indexer.mjs';

const MAX_BYTES = 2 * 1024 * 1024;
const DESTINATION = 'https://ai-in-space.azurewebsites.net/api/internal/research/snapshot';

export async function publishSnapshot(sql, model, token, send = fetch) {
  if (!token || token.length < 32) throw Error('Snapshot publishing token is missing');
  // All rows share one database snapshot. Withdrawn, corrected and superseded passages
  // are excluded by the existing paper_search and live_vectors views.
  const [batch] = await sql(`WITH works AS MATERIALIZED (
    SELECT coalesce(doi,source||':'||source_id) AS id, title, url, published, authors, source
    FROM nvip.paper_search ORDER BY published DESC NULLS LAST, source, source_id LIMIT 400
  ) SELECT
    (SELECT coalesce(jsonb_agg(to_jsonb(w) ORDER BY published DESC NULLS LAST, id),'[]') FROM works w) AS papers,
    (SELECT coalesce(jsonb_agg(to_jsonb(v) ORDER BY work,idx),'[]') FROM (
      SELECT work,fingerprint,idx,passage,rights,authors FROM nvip.live_vectors
      WHERE model=$1 AND work IN (SELECT id FROM works) ORDER BY work,idx LIMIT 1600
    ) v) AS passages,
    (SELECT coalesce(jsonb_agg(jsonb_build_object('source',source,'last_success',last_success,
      'last_error',last_error IS NOT NULL) ORDER BY source),'[]') FROM nvip.harvest) AS sources`, [model]);
  const papers = batch.papers.map(p => ({
    id: p.id, title: p.title.trim().slice(0, 1000), url: p.url, provenance: p.source,
    publicationDate: /^\d{4}-\d{2}-\d{2}/.exec(p.published ?? '')?.[0] ?? '',
    authors: p.authors.filter(a => typeof a === 'string' && a.trim()).slice(0, 20).map(a => a.trim().slice(0, 200)),
  }));
  const citations = batch.passages.map(p => ({
    document_id: p.work, passage_id: passageId(p), quote: p.passage,
    required_notice: p.authors.join(', ') + ' · ' + p.rights,
    license_url: p.rights.replace(/^http:/, 'https:').toLowerCase(),
  }));
  if (!papers.length) throw Error('Paper index is empty');
  const body = JSON.stringify({captured_at:new Date().toISOString(), papers, citations, sources:batch.sources});
  if (Buffer.byteLength(body) > MAX_BYTES) throw Error('Paper index exceeded the upload limit');
  const response = await send(DESTINATION, {
    method:'POST', redirect:'error', signal:AbortSignal.timeout(40000),
    headers:{'Content-Type':'application/json','Authorization':'Bearer '+token}, body,
  });
  if (!response.ok) throw Error('Paper sync rejected with HTTP ' + response.status);
  const result = await response.json();
  if (!['published','unchanged'].includes(result.status) ||
      result.papers !== papers.length || result.passages !== citations.length)
    throw Error('Paper sync returned an unexpected receipt');
  return result;
}
