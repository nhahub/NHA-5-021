import { Button, ErrorState, LoadingState } from '../../../components/common/primitives.jsx';

function Answer({ turn, evidence, researcher }) {
  const { id, reply } = turn;
  const citations = reply.citations.map(({ passageId }) => evidence.get(`${id}/${passageId}`));
  const label = {
    source_excerpt: 'Source excerpt selected by the model',
    verified_generation: 'Generated sentence matched to the source',
  };
  return (
    <div className="ask-answer">
      <h4>{reply.status === 'insufficient_evidence' ? 'Insufficient evidence' : label[reply.mode]}</h4>
      <p className="ask-preline">{reply.answer}</p>
      {researcher && <p className="ask-note">Model <code>{reply.model}</code></p>}
      {researcher && reply.focus && reply.focus !== reply.answer && <details>
        <summary>Selected source sentence</summary>
        <p className="ask-preline">{reply.focus}</p>
      </details>}
      {citations.length > 0 && <ul aria-label="Linked evidence">
        {citations.map((item) => <li key={item.id}><a href={'#' + item.anchor}>{item.title} · Supporting passage</a></li>)}
      </ul>}
      {reply.missingEvidence && <p>Some returned citations could not be displayed.</p>}
    </div>
  );
}

export default function Conversation({ turns, evidence, researcher, onCancel, onRetry }) {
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
        {turn.reply && <Answer turn={turn} evidence={evidence} researcher={researcher} />}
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
}
