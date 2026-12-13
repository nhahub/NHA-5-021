import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowUpRight, BookCopy, FileSearch, ListFilter, MessageSquareText, Search, Telescope } from 'lucide-react';
import WorkspaceBanner from '../../../components/common/WorkspaceBanner.jsx';
import { Button, FormField } from '../../../components/common/primitives.jsx';
import { imagery } from '../../public/imagery.js';
import { useAuth } from '../../../hooks/useAuth.js';
import AccessLink, { LockMark } from '../../../features/access/AccessLink.jsx';
import { useAccess } from '../../../features/access/context.js';
import { literatureModes, queryLimit } from './literatureBoundary.js';
import LiteratureResults from './LiteratureResults.jsx';
import PaperSync from './PaperSync.jsx';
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
  const { session, capabilities } = useAuth();
  const researcher = (session?.role) === 'researcher';
  const { isLocked, showRestriction } = useAccess();
  const [mode, setMode] = useState('reference');
  const activeMode = researcher ? mode : 'reference';
  const [draft, setDraft] = useState('');
  const field = useRef(null);
  const selection = literatureModes[activeMode];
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
      <WorkspaceBanner
        eyebrow="Research Center · Knowledge & Sources"
        title="Scientific Literature"
        description={researcher
          ? 'Search NVIP’s curated reference passages and scientific publications. Inspect evidence and follow each paper back to its source.'
          : 'Discover the scientific evidence behind space and Earth observations through the curated Student reference library.'}
        image={imagery.einsteinRing}
        motif="cosmos"
        actions={<LibraryDiagram />}
      />

      <section className="literature-modes" aria-label="Literature discovery mode">
        {Object.entries(literatureModes).map(([key, { title, description }]) => {
          const Icon = key === 'reference' ? BookCopy : FileSearch;
          const locked = key === 'publication' && isLocked('researcher-literature');
          return (
            <button className="literature-mode" key={key} type="button" aria-pressed={activeMode === key}
              data-researcher-locked={locked || undefined} aria-haspopup={locked ? 'dialog' : undefined}
              aria-describedby={locked ? 'researcher-only-hint' : undefined}
              aria-controls={locked ? undefined : 'literature-search'} onClick={() => {
                if (locked) showRestriction('researcher-literature');
                else if (activeMode !== key) { reset(); setMode(key); }
              }}>
              <Icon size={22} aria-hidden="true" />
              <span><strong>{key === 'reference' ? 'Student mode' : 'Researcher mode'} · {title}{locked && <LockMark />}</strong><span>{description}</span></span>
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
          <LiteratureResults {...(mode === activeMode ? result : { status: 'initial' })} researcher={researcher} onCancel={reset}
            onRetry={() => search(result.query, result.offset)} onPage={(offset) => search(result.query, offset)} />
        </div>

        <aside className="literature-aside" aria-label="Search guidance">
          {researcher && session.email_verified !== false && capabilities?.paperFeed && <PaperSync />}
          <section className="literature-panel literature-topics" aria-labelledby="literature-topics-title">
            <h2 id="literature-topics-title">{researcher ? 'Research topics' : 'Topics to explore'}</h2>
            <p>Choose a topic to add it to your draft.</p>
            <ul>{topics[researcher ? 'researcher' : 'explorer'].map((topic) =>
              <li key={topic}><button type="button" onClick={() => fillDraft(topic)}>{topic}<ArrowUpRight size={15} aria-hidden="true" /></button></li>)}</ul>
          </section>

          {activeMode === 'reference' && <section className="literature-panel literature-snapshot" aria-labelledby="literature-snapshot-title">
            <h2 id="literature-snapshot-title">NVIP curated corpus</h2>
            <p className="literature-note">Verified NASA, W3C, and platform reference snapshot</p>
            <dl>
              <div><dt>Indexed reference documents</dt><dd>23</dd></div>
              <div><dt>Curated knowledge records</dt><dd>711</dd></div>
              <div><dt>Curated research passages</dt><dd>669</dd></div>
              <div><dt>Retrieval-eligible passages</dt><dd>567</dd></div>
              <div><dt>Indexed search windows</dt><dd>1,640</dd></div>
            </dl>
            <p>Passages preserve source lineage, retrieval dates, locators, and SHA-256 integrity checks. Always inspect the quoted evidence before relying on an answer.</p>
          </section>}
          <details className="literature-panel literature-guide">
            <summary>{researcher ? 'Research methodology, provenance, and limits' : 'From question to scientific evidence'}</summary>
            <ol className="literature-workflow-steps">
              <li><MessageSquareText size={16} aria-hidden="true" /> <strong>Question:</strong> Define the observation or scientific claim you want to examine.</li>
              <li><Search size={16} aria-hidden="true" /> <strong>Retrieve evidence:</strong> {researcher ? 'Search the curated reference collection or published literature.' : 'Search the curated reference collection.'}</li>
              <li><ListFilter size={16} aria-hidden="true" /> <strong>Examine sources:</strong> Check the citation, study method, publication date, and supporting passage.</li>
              <li><Telescope size={16} aria-hidden="true" /> <strong>Interpret findings:</strong> Distinguish what the cited evidence supports from what remains uncertain.</li>
            </ol>
            <p>{researcher
              ? 'Dataset integrity checks describe corpus quality. When evidence is insufficient, Ask NVIP reports that limit explicitly.'
              : 'A citation identifies a source. A supporting passage shows what that source says about a claim. Search relevance reflects query overlap rather than scientific proof.'}</p>
          </details>
        </aside>
      </div>

      <nav className="literature-related actions" aria-label="Related workspaces">
        <Link to="/research/assistant">Ask NVIP</Link>
        <AccessLink to="/research/workspaces">Research Workspaces</AccessLink>
        <AccessLink to="/exoplanets/light-curves">Light Curve Lab</AccessLink>
        <Link to="/earth/gallery">Satellite Gallery</Link>
      </nav>
    </div>
  );
}
