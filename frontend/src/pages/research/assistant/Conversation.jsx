import { Pause, Play, RotateCcw, Square, Volume2 } from 'lucide-react';
import { Button, ErrorState, LoadingState } from '../../../components/common/primitives.jsx';

function Answer({ turn, evidence, researcher, speech }) {
  const { id, reply } = turn;
  const citations = reply.citations.map(({ passageId }) => evidence.get(`${id}/${passageId}`));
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
          <div className="ask-answer-voice">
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
      {citations.length > 0 && <ul aria-label="Linked evidence">
        {citations.map((item) => <li key={item.id}><a href={'#' + item.anchor}>{item.title} · Supporting passage</a></li>)}
      </ul>}
      {reply.missingEvidence && <p>Some returned citations could not be displayed.</p>}
    </div>
  );
}

export default function Conversation({ turns, evidence, researcher, speech, onCancel, onRetry }) {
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
}
