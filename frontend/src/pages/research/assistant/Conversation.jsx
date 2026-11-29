import { Button, ErrorState, LoadingState } from '../../../components/common/primitives.jsx';

function AnswerBlock({ block }) {
  if (block?.type === 'heading' && typeof block.text === 'string') return <h4>{block.text}</h4>;
  if (block?.type === 'paragraph' && typeof block.text === 'string') return <p>{block.text}</p>;
  if (block?.type === 'list' && Array.isArray(block.items)) {
    return <ul>{block.items.filter((item) => typeof item === 'string').map((text, index) => <li key={index}>{text}</li>)}</ul>;
  }
  return null;
}

function EvidenceReferences({ ids = [], evidence }) {
  const references = [...new Set(ids)];
  const cited = references.flatMap((id) => evidence.has(id) ? [evidence.get(id)] : []);
  return <>
    {cited.length > 0 && <ul aria-label="Linked evidence">
      {cited.map((item) => <li key={item.id}><a href={'#' + item.anchor}>Source {item.number}{item.title ? ' · ' + item.title : ''}</a></li>)}
    </ul>}
    {references.length > cited.length && <p>Some references could not be matched to supporting evidence.</p>}
  </>;
}

export default function Conversation({ messages, evidence, pending, error, onCancel, onRetry, onDraftQuestion }) {
  if (!messages.length && !pending && !error) return null;

  return (
    <section className="ask-panel ask-conversation" aria-labelledby="ask-conversation-title">
      <h2 id="ask-conversation-title">Investigation conversation</h2>
      {messages.map((message) => {
        const assistant = message.kind === 'assistant';
        return (
          <article key={message.id}>
            <h3>{assistant ? 'Ask NVIP' : 'Your question'}</h3>
            {assistant && message.status === 'insufficient_evidence' && <p><strong>Insufficient evidence</strong></p>}
            {typeof message.text === 'string' && <p className="ask-preline">{message.text}</p>}
            {assistant && (message.blocks ?? []).map((block, index) => <div key={index}>
              <AnswerBlock block={block} />
              <EvidenceReferences ids={block?.evidenceIds} evidence={evidence} />
            </div>)}
            {assistant && <EvidenceReferences ids={message.evidenceIds} evidence={evidence} />}
            {assistant && Boolean(message.limitations?.length) && <div><h4>Uncertainty and limitations</h4>
              <ul>{message.limitations.map((item, index) => <li key={index}>{item}</li>)}</ul>
            </div>}
            {assistant && onDraftQuestion && Boolean(message.followUps?.length) && <div className="actions">
              {message.followUps.map((question) => <Button key={question} variant="secondary" onClick={() => onDraftQuestion(question)}>{question}</Button>)}
            </div>}
          </article>
        );
      })}
      {pending && <>
        <LoadingState message="Waiting for supporting evidence…" />
        {onCancel && <Button variant="secondary" onClick={onCancel}>Cancel request</Button>}
      </>}
      {error && <ErrorState message={error} onRetry={onRetry} />}
    </section>
  );
}
