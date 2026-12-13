import { memo } from 'react';
import { BookOpen } from 'lucide-react';
import ReferenceLink from '../../../components/common/ReferenceLink.jsx';
import { ReferenceInfo } from '../../../components/common/ImageCredits.jsx';
import { safeSourceUrl } from './assistantBoundary.js';

const labels = {
  institution: 'Institution', locator: 'Source locator', documentId: 'Document ID', passageId: 'Passage ID',
};

export default memo(function EvidencePanel({ evidence, researcher }) {
  return (
    <aside className="ask-panel ask-evidence" aria-labelledby="ask-evidence-title">
      <div className="ask-panel-title"><BookOpen size={20} aria-hidden="true" /><h2 id="ask-evidence-title">Supporting evidence</h2></div>
      {evidence.size === 0 ? (
        <div className="ask-evidence-empty">
          <h3>No evidence retrieved</h3>
          <p>When an answer has supporting material, its cited sources and excerpts appear here.</p>
        </div>
      ) : <ol className="ask-evidence-list">
        {[...evidence.values()].map((entry) => {
          const url = safeSourceUrl(entry.url);
          return (
            <li key={entry.id} id={entry.anchor} tabIndex={-1}>
              <h3>{url ? <ReferenceLink href={url}>{entry.title || 'Open original source'}</ReferenceLink> : entry.title || 'Source title unavailable'}</h3>
              <dl>
                {Object.entries(labels).map(([key, label]) => typeof entry[key] === 'string' && entry[key].trim() &&
                  ((key !== 'documentId' && key !== 'passageId') || researcher)
                  ? <div key={key}><dt>{label}</dt><dd>{entry[key]}</dd></div> : null)}
              </dl>
              {typeof entry.excerpt === 'string' && entry.excerpt.trim() && <blockquote className="ask-preline">{entry.excerpt}</blockquote>}
              <p className="ask-preline ask-note">{entry.notice}</p>
              {entry.licenseUrl && <ReferenceInfo label={`Rights and attribution for ${entry.title}`}>
                <ReferenceLink href={entry.licenseUrl}>View rights and attribution</ReferenceLink>
              </ReferenceInfo>}
            </li>
          );
        })}
      </ol>}
      <details>
        <summary>How to assess an answer</summary>
        <p>Check that each excerpt supports the claim it is cited for. Consider the source date, method, and limits. A generated explanation can contain errors and still needs scientific verification.</p>
        <p>The assistant can return insufficient evidence. A matching excerpt establishes where the text came from. Review whether it answers the question.</p>
      </details>
    </aside>
  );
});
