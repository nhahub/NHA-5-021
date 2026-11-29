import { BookOpen } from 'lucide-react';
import { safeSourceUrl } from './assistantBoundary.js';

const labels = {
  author: 'Author', institution: 'Institution', sourceType: 'Source type',
  publicationDate: 'Publication date', updatedDate: 'Updated date', doi: 'DOI',
  documentId: 'Document ID', passageId: 'Passage ID', locator: 'Source locator', provenance: 'Provenance',
};

export default function EvidencePanel({ evidence, researcher }) {
  return (
    <aside className="ask-panel ask-evidence" aria-labelledby="ask-evidence-title">
      <div className="ask-panel-title"><BookOpen size={20} aria-hidden="true" /><h2 id="ask-evidence-title">Supporting evidence</h2></div>
      {evidence.size === 0 ? (
        <div className="ask-evidence-empty">
          <h3>No evidence retrieved</h3>
          <p>When retrieval is available, cited sources and the passages they support will appear here.</p>
        </div>
      ) : <ol className="ask-evidence-list">
        {[...evidence.values()].map((entry) => {
          const url = safeSourceUrl(entry.url);
          return (
            <li key={entry.id} id={entry.anchor} tabIndex={-1}>
              <h3>{url ? <a href={url}>{entry.title || 'Open original source'}</a> : entry.title || 'Source title unavailable'}</h3>
              <dl>
                {Object.entries(labels).map(([key, label]) => typeof entry[key] === 'string' && entry[key].trim() &&
                  ((key !== 'documentId' && key !== 'passageId') || researcher)
                  ? <div key={key}><dt>{label}</dt><dd>{entry[key]}</dd></div> : null)}
              </dl>
              {typeof entry.excerpt === 'string' && entry.excerpt.trim() && <blockquote className="ask-preline">{entry.excerpt}</blockquote>}
            </li>
          );
        })}
      </ol>}
      <details>
        <summary>How to assess an answer</summary>
        <p>Check that each excerpt supports the claim it is cited for. Consider the source date, method, and limits. A generated explanation can contain errors and still needs scientific verification.</p>
        <p>If the evidence is insufficient, the assistant should say so. The prepared corpus passed dataset integrity checks. Runtime answer quality has yet to be evaluated.</p>
      </details>
    </aside>
  );
}
