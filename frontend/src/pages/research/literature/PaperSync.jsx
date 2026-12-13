import { useEffect, useState } from 'react';
import { apiFetch } from '../../../services/api.js';

const labels = {
  'arxiv-astronomy': 'arXiv astronomy', 'arxiv-imagery': 'arXiv image processing',
  ntrs: 'NASA Technical Reports Server', crossref: 'Crossref', 'crossref-updates': 'Crossref updates',
};

export default function PaperSync() {
  const [feed, setFeed] = useState(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    apiFetch('/research/paper-sync', { signal: AbortSignal.any([controller.signal, AbortSignal.timeout(10000)]) })
      .then(data => {
        if (!Array.isArray(data?.sources) || !Array.isArray(data.expected_sources)) throw new Error('Invalid feed status.');
        if (!controller.signal.aborted) setFeed(data);
      })
      .catch(() => { if (!controller.signal.aborted) setError(true); });
    return () => controller.abort();
  }, []);

  const names = feed ? new Set([...feed.expected_sources, ...feed.sources.map(row => row.source)]) : [];
  return <section className="literature-panel literature-snapshot" aria-labelledby="paper-refresh-title">
    <h2 id="paper-refresh-title">Paper feed updates</h2>
    {error ? <p role="status">The last successful sync could not be verified.</p> : !feed ? <p role="status">Checking sources…</p> :
      <dl>{Array.from(names, source => {
        const row = feed.sources.find(item => item.source === source);
        const when = row?.last_success ? new Date(row.last_success) : null;
        return <div key={source}><dt>{labels[source] || source}</dt><dd>
          {when && Number.isFinite(when.getTime())
            ? <>Last synced <time dateTime={when.toISOString()}>{when.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })}</time></>
            : 'Awaiting first sync'}{row?.last_error ? ' · Latest attempt failed' : ''}
        </dd></div>;
      })}</dl>}
  </section>;
}
