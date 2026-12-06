import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUpRight, BookCopy, FileSearch, Search } from 'lucide-react';
import { Button, FormField } from '../../../components/common/primitives.jsx';
import { useAuth } from '../../../hooks/useAuth.js';
import { literatureModes, queryLimit } from './literatureBoundary.js';
import LiteratureResults from './LiteratureResults.jsx';
import { apiFetch } from '../../../services/api.js';
import './literature.css';

const topics = {
  explorer: [
    'How exoplanets are discovered', 'Kepler and TESS missions', 'Understanding transit light curves',
    'Satellite observations of Earth', 'Artificial intelligence in space science',
  ],
  researcher: [
    'Exoplanet transit false-positive identification', 'Phase-folded transit photometry', 'Kepler and TESS catalog dispositions',
    'Satellite land-cover change detection', 'Remote sensing quality masks', 'Machine learning evaluation in scientific classification',
  ],
};

function LibraryDiagram() {
  return (
    <svg className="literature-diagram" viewBox="0 0 190 92" aria-hidden="true" fill="none" stroke="currentColor">
      <path d="M95 23C77 10 50 11 25 16v53c27-5 51-4 70 9 19-13 43-14 70-9V16c-25-5-52-6-70 7v55Z" />
      <path d="M37 30c17-2 31 0 46 6m-46 8c17-2 31 0 46 6m-46 8c17-2 31 0 46 6m24-28c15-6 29-8 46-6m-46 20c15-6 29-8 46-6m-46 20c15-6 29-8 46-6" opacity=".55" />
      <path d="M13 35v40l13 6c27-5 51-4 69 8 18-12 42-13 69-8l13-6V35" opacity=".3" />
      <circle cx="95" cy="23" r="3" fill="currentColor" />
    </svg>
  );
}

export default function ScientificLiterature() {
  const { session } = useAuth();
  const researcher = (session?.role) === 'researcher';
  const [mode, setMode] = useState('reference');
  const [draft, setDraft] = useState('');
  const field = useRef(null);
  const selection = literatureModes[mode];
  const [result, setResult] = useState({ status: 'initial' });
  const request = useRef(null);
  useEffect(() => () => request.current?.abort(), []);

  function reset() {
    request.current?.abort();
    setResult({ status: 'initial' });
  }

  async function search(query, offset = 0) {
    request.current?.abort();
    const controller = new AbortController();
    request.current = controller;
    setResult({ status: 'loading', query, offset });
    try {
      const params = new URLSearchParams({ q: query, offset, limit: 8 });
      const data = await apiFetch(selection.endpoint + '?' + params, { signal: controller.signal });
      if (!controller.signal.aborted) setResult({ status: data.results.length ? 'success' : 'empty',
        records: data.results, query, offset, page: { previous: offset > 0 ? Math.max(0, offset - 8) : null, next: data.next_offset } });
    } catch (error) {
      if (!controller.signal.aborted) setResult({ status: 'error', query, offset,
        message: error.status === 429 ? 'Search is busy. Try again shortly.' : 'The search service could not complete this request.' });
    }
  }

  function fillDraft(value) {
    setDraft(value);
    field.current?.focus();
  }

  return (
    <div className="literature-workspace" data-destination="research">
      <header className="literature-intro">
        <div>
          <h1>Scientific Literature</h1>
          <p>{researcher
            ? 'Search scientific papers and project references. Inspect publication details and the evidence behind a result.'
            : 'Discover the evidence behind scientific understanding. Start with a topic and learn how to read sources and their citations.'}</p>
        </div>
        <LibraryDiagram />
      </header>

      <section className="literature-modes" aria-label="Literature discovery mode">
        {Object.entries(literatureModes).map(([key, { title, description }]) => {
          const Icon = key === 'reference' ? BookCopy : FileSearch;
          return (
            <button className="literature-mode" key={key} type="button" aria-pressed={mode === key}
              aria-controls="literature-search" onClick={() => { if (mode !== key) { reset(); setMode(key); } }}>
              <Icon size={22} aria-hidden="true" />
              <span><strong>{title}</strong><span>{description}</span></span>
            </button>
          );
        })}
      </section>

      <div className="literature-grid">
        <div className="literature-main">
          <section className="literature-panel" id="literature-search" aria-labelledby="literature-search-title">
            <div className="literature-heading"><Search aria-hidden="true" size={20} /><h2 id="literature-search-title">Search sources</h2></div>
            <form className="literature-form" role="search" aria-label={selection.title} onSubmit={(event) => { event.preventDefault(); if (draft.trim()) void search(draft.trim()); }}>
              <FormField ref={field} type="search" id="literature-query" label="Search terms"
                hint="Enter a topic, title, keyword, author, DOI, or publication identifier."
                maxLength={queryLimit} value={draft} onChange={(event) => setDraft(event.target.value)} />
              <div className="actions">
                <Button type="submit" disabled={!draft.trim()}><Search size={16} aria-hidden="true" />Search</Button>
                <Button variant="secondary" disabled={!draft} onClick={() => { reset(); fillDraft(''); }}>Clear draft</Button>
              </div>
              <p className="literature-note">Your draft stays here when you change modes. Leaving or refreshing clears it.</p>
            </form>
          </section>
          <LiteratureResults {...result} researcher={researcher} onCancel={reset}
            onRetry={() => search(result.query, result.offset)} onPage={(offset) => search(result.query, offset)} />
        </div>

        <aside className="literature-aside" aria-label="Search guidance">
          <section className="literature-panel literature-topics" aria-labelledby="literature-topics-title">
            <h2 id="literature-topics-title">{researcher ? 'Research topics' : 'Topics to explore'}</h2>
            <p>Choose a topic to add it to your draft.</p>
            <ul>{topics[researcher ? 'researcher' : 'explorer'].map((topic) =>
              <li key={topic}><button type="button" onClick={() => fillDraft(topic)}>{topic}<ArrowUpRight size={15} aria-hidden="true" /></button></li>)}</ul>
          </section>

          {mode === 'reference' && <section className="literature-panel literature-snapshot" aria-labelledby="literature-snapshot-title">
            <h2 id="literature-snapshot-title">Audited collection</h2>
            <time dateTime="2026-10-25">25 October 2026</time>
            <dl>
              <div><dt>Downloaded reference files</dt><dd>23</dd></div>
              <div><dt>Knowledge records</dt><dd>711</dd></div>
            </dl>
            <p>Records include source excerpts, project passages, and learning material. These counts describe a curated snapshot.</p>
          </section>}
          <details className="literature-panel literature-guide">
            <summary>{researcher ? 'Assessing provenance and evidence' : 'Reading scientific sources'}</summary>
            <p>{researcher
              ? 'Check the study design, source version, and passage locator. Dataset integrity checks describe corpus quality. Retrieval effectiveness requires separate evaluation.'
              : 'A citation identifies a source. A supporting passage shows what that source says about a claim. Check how the evidence was gathered and what it can establish.'}</p>
            <p>Search relevance describes how closely a result matches a query. Assess scientific reliability using the source and its methods.</p>
          </details>
        </aside>
      </div>

      <nav className="literature-related actions" aria-label="Related workspaces">
        <Link to="/research">Research Center overview</Link>
        <Link to="/research/assistant">Ask NVIP</Link>
        <Link to="/exoplanets/light-curves">Light Curve Lab</Link>
        <Link to="/earth/gallery">Satellite Gallery</Link>
      </nav>
    </div>
  );
}
