import { useState } from 'react';
import ReferenceLink from '../../../components/common/ReferenceLink.jsx';
import { Button } from '../../../components/common/primitives.jsx';
import { bibliographicCitation, investigationPath, normalizeSource } from './literatureBoundary.js';

export function LiteratureSourceDetail({ source, researcher }) {
  const [copyStatus, setCopyStatus] = useState('');
  const citation = bibliographicCitation(source);
  const askPath = researcher ? investigationPath(source.context) : null;
  const metadata = [
    ['Authors', source.authors.join(', ')], ['Institution', source.institution],
    ['Published', source.publicationDate], ['Updated', source.updatedDate], ['Source type', source.sourceType],
    ['Journal or repository', source.venue], ['Scientific domain', source.domain],
    ['DOI', source.doi], ['Identifier', source.identifier],
    ['Open access', source.openAccess === null ? '' : source.openAccess ? 'Yes' : 'No'],
    ['Reuse terms', source.rights], ['Provenance', source.provenance], ['Document ID', researcher ? source.documentId : ''],
  ].filter(([, value]) => value);
  const hasActions = source.url || citation || askPath;

  if (!metadata.length && !source.abstract && !source.approvedSummary && !source.approvedPassage && !hasActions) return null;

  async function copyCitation() {
    try {
      await navigator.clipboard.writeText(citation);
      setCopyStatus('Bibliographic citation copied.');
    } catch {
      setCopyStatus('Clipboard unavailable. You can select the citation text.');
    }
  }

  return (
    <details className="literature-source-detail">
      <summary>Inspect source</summary>
      {metadata.length > 0 && <dl>{metadata.map(([label, value]) =>
        <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>}
      {source.abstract && <div><h4>Abstract</h4><p>{source.abstract}</p></div>}
      {source.approvedSummary && <div><h4>Source summary</h4><p>{source.approvedSummary}</p></div>}
      {source.approvedPassage && <div>
        <h4>Supporting passage</h4>
        <blockquote>{source.approvedPassage}</blockquote>
        {researcher && source.passageId && <p><code>{source.passageId}</code></p>}
      </div>}
      {citation && <div><h4>Bibliographic citation</h4><p>{citation}</p></div>}
      {hasActions && <div className="actions">
        {source.url && <ReferenceLink className="reference-note" href={source.url}>Open original source</ReferenceLink>}
        {citation && <Button variant="secondary" onClick={copyCitation}>Copy citation</Button>}
        {askPath && <Button to={askPath} variant="secondary">Start in Ask NVIP</Button>}
      </div>}
      {citation && <p role="status">{copyStatus}</p>}
    </details>
  );
}

export default function LiteratureSource({ record, researcher }) {
  const source = normalizeSource(record);
  const description = [source.sourceType, source.venue, source.publicationDate || source.updatedDate].filter(Boolean).join(' · ');
  return (
    <article className="literature-source">
      <h3>{source.title || 'Source title unavailable'}</h3>
      {source.authors.length > 0 && <p className="literature-source-authors">{source.authors.join(', ')}</p>}
      {description && <p className="literature-source-meta">{description}</p>}
      {source.notices.length > 0 && <ul aria-label="Publication notices">
        {source.notices.map(n => <li key={n.type + n.doi}>
          <ReferenceLink href={'https://doi.org/' + n.doi}>Publication {n.type} · {n.doi}</ReferenceLink>
        </li>)}</ul>}
      <LiteratureSourceDetail key={bibliographicCitation(source)} source={source} researcher={researcher} />
    </article>
  );
}
