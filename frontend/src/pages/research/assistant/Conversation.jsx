import { memo, useState } from 'react';
import { BookOpen, ChevronDown, ChevronUp, ExternalLink, FileText, Pause, Play, RotateCcw, Square, Volume2 } from 'lucide-react';
import ReferenceLink from '../../../components/common/ReferenceLink.jsx';
import { Button, ErrorState, LoadingState } from '../../../components/common/primitives.jsx';
import { safeSourceUrl } from './assistantBoundary.js';

function SourcePaperButton({ item, researcher }) {
  const [open, setOpen] = useState(false);
  const url = safeSourceUrl(item.url);
  const drawerId = `${item.anchor}-drawer`;

  return (
    <li className="ask-source-item">
      <button
        type="button"
        className="ask-source-button"
        aria-expanded={open}
        aria-controls={drawerId}
        onClick={() => setOpen((current) => !current)}
      >
        <span className="ask-source-button-label">
          <FileText size={16} aria-hidden="true" />
          <span>
            <strong>{item.title}</strong>
            <small>{researcher ? 'Show research paper / source' : 'Show source details'}</small>
          </span>
        </span>
        {open ? <ChevronUp size={16} aria-hidden="true" /> : <ChevronDown size={16} aria-hidden="true" />}
      </button>

      {open && (
        <div id={drawerId} className="ask-source-drawer">
          <dl className="ask-source-meta">
            {item.institution && <div><dt>Institution</dt><dd>{item.institution}</dd></div>}
            {item.locator && <div><dt>Locator</dt><dd>{item.locator}</dd></div>}
            {researcher && item.documentId && <div><dt>Document ID</dt><dd>{item.documentId}</dd></div>}
            {researcher && item.passageId && <div><dt>Passage ID</dt><dd>{item.passageId}</dd></div>}
          </dl>
          {item.excerpt && <blockquote className="ask-preline">{item.excerpt}</blockquote>}
          {item.notice && <p className="ask-note ask-preline">{item.notice}</p>}
          <div className="actions ask-source-actions">
            {url && (
              <ReferenceLink className="button button--secondary" href={url}>
                <ExternalLink size={15} aria-hidden="true" /> Open research paper / source
              </ReferenceLink>
            )}
            <a className="button button--tertiary" href={'#' + item.anchor}>
              <BookOpen size={15} aria-hidden="true" /> Focus in evidence panel
            </a>
            {researcher && (
              <Button to="/research/literature" variant="tertiary">
                Search Scientific Literature
              </Button>
            )}
          </div>
        </div>
      )}
    </li>
  );
}

function Answer({ turn, evidence, researcher, speech }) {
  const { id, reply } = turn;
  const citations = reply.citations
    .map(({ passageId }) => evidence.get(`${id}/${passageId}`))
    .filter(Boolean);
  const label = {
    source_excerpt: 'Source excerpt selected by the model',
    verified_generation: 'Generated sentence matched to the source',
  };
  const isCurrent = speech?.activeTurnId === id;
  const isSpeaking = isCurrent && speech.status === 'speaking';
  const isStarting = isCurrent && speech.status === 'starting';
  const isPaused = isCurrent && speech.status === 'paused';

  return (
    <div className="ask-answer">
      <div className="ask-answer-head">
        <h4>{reply.status === 'insufficient_evidence' ? 'Insufficient evidence' : label[reply.mode]}</h4>
        {speech?.supported && (
          <div className="ask-answer-voice" data-own-audio="">
            {isStarting ? (
              <Button type="button" variant="secondary" onClick={speech.stop}>
                <Square size={14} aria-hidden="true" /> Stop
              </Button>
            ) : isSpeaking ? (
              <>
                <Button type="button" variant="secondary" onClick={speech.pause}>
                  <Pause size={15} aria-hidden="true" /> Pause
                </Button>
                <Button type="button" variant="secondary" onClick={speech.stop}>
                  <Square size={14} aria-hidden="true" /> Stop
                </Button>
              </>
            ) : isPaused ? (
              <>
                <Button type="button" variant="secondary" onClick={speech.resume}>
                  <Play size={15} aria-hidden="true" /> Resume
                </Button>
                <Button type="button" variant="secondary" onClick={speech.stop}>
                  <Square size={14} aria-hidden="true" /> Stop
                </Button>
              </>
            ) : (
              <Button type="button" variant="secondary" onClick={() => speech.speak(id, reply)}>
                {isCurrent && speech.status === 'ended' ? <RotateCcw size={15} aria-hidden="true" /> : <Volume2 size={15} aria-hidden="true" />}
                {isCurrent && speech.status === 'ended' ? 'Replay answer' : 'Listen'}
              </Button>
            )}
          </div>
        )}
      </div>
      <p className="ask-preline">{reply.answer}</p>
      {researcher && <p className="ask-note">Model <code>{reply.model}</code></p>}
      {researcher && reply.focus && reply.focus !== reply.answer && <details>
        <summary>Selected source sentence</summary>
        <p className="ask-preline">{reply.focus}</p>
      </details>}
      {citations.length > 0 && (
        <div className="ask-sources-block">
          <p className="ask-note">{researcher ? 'Cited sources & research papers:' : 'Cited sources:'}</p>
          <ul className="ask-sources-list" aria-label="Cited sources and papers">
            {citations.map((item) => (
              <SourcePaperButton key={item.id} item={item} researcher={researcher} />
            ))}
          </ul>
        </div>
      )}
      {reply.missingEvidence && <p>Some returned citations could not be displayed.</p>}
    </div>
  );
}

export default memo(function Conversation({ turns, evidence, researcher, speech, onCancel, onRetry }) {
  if (!turns.length) return null;
  const latest = turns.at(-1);
  const received = latest.state === 'complete';
  return (
    <section className="ask-panel ask-conversation" aria-labelledby="ask-conversation-title">
      <h2 id="ask-conversation-title">Investigation conversation</h2>
      <p className="ask-note" role="status">{received
        ? (latest.reply.status === 'answered' ? 'Response ready. Supporting evidence follows the answer.' : 'The service found insufficient evidence.')
        : ''}</p>
      {turns.map((turn) => <article key={turn.id} className="ask-turn">
        <h3>Your question</h3>
        <p className="ask-preline">{turn.question}</p>
        {turn.reply && <Answer turn={turn} evidence={evidence} researcher={researcher} speech={speech} />}
        {turn.state === 'cancelled' && <p className="ask-note">Request cancelled.</p>}
        {turn.state === 'error' && (turn === latest
          ? <ErrorState message={turn.error} onRetry={onRetry} />
          : <p className="ask-note">{turn.error}</p>)}
      </article>)}
      {latest.state === 'pending' && <>
        <LoadingState message="Searching the public reference collection…" />
        <Button variant="secondary" onClick={onCancel}>Cancel request</Button>
      </>}
    </section>
  );
});
