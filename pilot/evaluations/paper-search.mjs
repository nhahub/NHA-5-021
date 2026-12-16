import { readFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { PGlite } from '@electric-sql/pglite';
import { lookup } from '../src/papers.mjs';

export async function evaluatePaperSearch() {
  const panel = JSON.parse(await readFile(new URL('./paper-search-panel.json', import.meta.url)));
  const db = new PGlite();
  const sql = async (query, params = []) => (await db.query(query, params)).rows;
  try {
    for (const file of ['schema.sql', 'paper-functions.sql']) {
      await db.exec(await readFile(new URL('../' + file, import.meta.url), 'utf8'));
    }
    for (const {doi, title, published, firstAuthor} of panel.records) {
      await sql('SELECT nvip.record_paper($1::jsonb)', [JSON.stringify({
        source: 'crossref', id: doi, doi, title, published, authors: [firstAuthor],
        version: published, updated: published, url: 'https://doi.org/' + doi
      })]);
    }
    const cases = [];
    for (const {q, expected} of panel.queries) {
      const url = new URL('https://example.invalid/api/research/papers');
      url.searchParams.set('q', q);
      const {results} = await lookup(sql, url);
      const first = results[0]?.id ?? null;
      cases.push({q, expected, first, pass: first === expected});
    }
    return cases;
  } finally {
    await db.close();
  }
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  console.log(JSON.stringify(await evaluatePaperSearch(), null, 2));
}
