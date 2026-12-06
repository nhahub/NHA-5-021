import { useId, useLayoutEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowUpRight, CircleHelp, Send, Telescope } from 'lucide-react';
import { Button } from '../../../components/common/primitives.jsx';
import { useAuth } from '../../../hooks/useAuth.js';
import { candidatePath } from '../../exoplanets/catalogApi.js';
import { readSourceContext } from '../sourceContext.js';
import { askResearchQuestion, evidenceIndex, questionLength, questionLimit, readAssistantContext } from './assistantBoundary.js';
import Conversation from './Conversation.jsx';
import EvidencePanel from './EvidencePanel.jsx';
import './assistant.css';

const suggestions = {
  explorer: [
    'What does the term exoplanet mean?',
    'What did the Kepler mission look for?',
    'What is remote sensing?',
  ],
  researcher: [
    "What does a star's brightness plotted against time let a transit observer see?",
    'Why might a satellite analyst want to know the scale of a scene?',
    'How does the International Space Station reclaim water from the cabin air?',
  ],
};

function OrbitDiagram() {
  return (
    <svg className="ask-orbit" viewBox="0 0 260 170" aria-hidden="true" fill="none">
      <g transform="translate(132 84) rotate(-26)" stroke="currentColor">
        <ellipse rx="34" ry="20" opacity=".75" />
        <ellipse rx="62" ry="36" opacity=".55" />
        <ellipse rx="89" ry="51" opacity=".4" />
        <ellipse rx="115" ry="67" opacity=".22" />
        <path d="M-117 0H117 M0-68V68" strokeDasharray="2 7" opacity=".32" />
        <circle cx="0" cy="0" r="5" fill="currentColor" />
        <circle cx="47" cy="-23" r="4" fill="currentColor" />
        <circle cx="-75" cy="28" r="3" fill="currentColor" />
        <circle cx="100" cy="33" r="3" fill="currentColor" />
      </g>
    </svg>
  );
}

function AssistantWorkspace({ initial, researcher }) {
  const [draft, setDraft] = useState(initial.draft);
  const [turns, setTurns] = useState([]);
  const composer = useRef(null);
  const active = useRef(null);
  const nextTurn = useRef(0);
  const latest = turns.at(-1);
  const pending = latest?.state === 'pending';
  const length = questionLength(draft);
  const prefix = useId();
  const evidence = evidenceIndex(turns.flatMap(({ id, reply }) => (reply?.citations ?? [])
    .map((citation) => ({ ...citation, id: `${id}/${citation.passageId}` }))), prefix);
  const questions = suggestions[researcher ? 'researcher' : 'explorer'];

  useLayoutEffect(() => () => active.current?.controller.abort(), []);

  function fillQuestion(question) {
    setDraft(question);
    composer.current?.focus();
  }

  function updateTurn(id, changes) {
    setTurns((current) => current.map((turn) => turn.id === id ? { ...turn, ...changes } : turn));
  }

  async function send(question, retryId) {
    const size = questionLength(question);
    if (active.current || !size || size > questionLimit) return;
    const id = retryId ?? ++nextTurn.current;
    const controller = new AbortController();
    const request = { id, controller };
    active.current = request;
    if (retryId) updateTurn(id, { state: 'pending', error: '' });
    else setTurns((current) => [...current, { id, question, state: 'pending' }]);
    try {
      const history = turns.filter((turn) => turn.id < id && turn.state === 'complete').map((turn) => turn.question);
      const reply = await askResearchQuestion(question, controller.signal, history);
      if (active.current !== request || controller.signal.aborted) return;
      updateTurn(id, { state: 'complete', reply });
      setDraft((current) => current.trim() === question ? '' : current);
    } catch (error) {
      if (active.current === request && !controller.signal.aborted) {
        updateTurn(id, { state: 'error', error: error.message });
      }
    } finally {
      if (active.current === request) active.current = null;
    }
  }

  function cancel() {
    const request = active.current;
    if (!request) return;
    active.current = null;
    request.controller.abort();
    updateTurn(request.id, { state: 'cancelled' });
    composer.current?.focus();
  }

  function clearConversation() {
    cancel();
    setTurns([]);
    fillQuestion('');
  }

  return (
    <div className="ask-workspace" data-destination="research">
      <header className="ask-intro">
        <div>
          <h1>What would you like to investigate?</h1>
          <p>{researcher
            ? 'Frame a scientific question around observations, methods, and the quality of the available evidence.'
            : 'Explore scientific questions through evidence, observations, and research.'}</p>
        </div>
        <OrbitDiagram />
      </header>

      <div className="ask-grid">
        <div className="ask-main">
          <section className="ask-panel" aria-labelledby="ask-compose-title">
            <div className="ask-panel-title"><Telescope size={21} aria-hidden="true" /><h2 id="ask-compose-title">Ask a question</h2></div>
            {initial.candidate && <p className="ask-context">
              Selected catalog context: <Link to={candidatePath(initial.candidate.id, initial.candidate.mission)}>
                {initial.candidate.mission} {initial.candidate.id}
              </Link>. This is a navigation reference. No records have been retrieved.
            </p>}
            {initial.source && <p className="ask-context">
              Selected {initial.source.kind} reference <code>{initial.source.id}</code> for navigation. The assistant receives only your question.
            </p>}
            <form className="ask-form" onSubmit={(event) => { event.preventDefault(); void send(draft.trim()); }}>
              <div className="ask-availability research-service-state" id="ask-availability"><CircleHelp size={18} aria-hidden="true" />
                <p>Ask about the curated public reference collection. Write each question with the context it needs.</p>
              </div>
              <label htmlFor="ask-question">Scientific question</label>
              <textarea ref={composer} id="ask-question" rows={5} maxLength={questionLimit * 2}
                value={draft} onChange={(event) => setDraft(event.target.value)}
                placeholder={researcher ? 'What observation or method do you want to examine?' : 'Start with a question about space or Earth…'}
                aria-describedby={'ask-availability ask-privacy ask-count' + (length > questionLimit ? ' ask-length-error' : '')}
                aria-invalid={length > questionLimit || undefined} />
              <div className="ask-actions">
                <div className="actions">
                  <Button type="submit" disabled={pending || !length || length > questionLimit}>
                    <Send size={16} aria-hidden="true" />Submit question
                  </Button>
                  <Button variant="secondary" disabled={!draft} onClick={() => fillQuestion('')}>Clear draft</Button>
                  <Button variant="secondary" disabled={!turns.length} onClick={clearConversation}>Clear conversation</Button>
                </div>
                <span className="ask-count" id="ask-count">{length.toLocaleString('en-US')} / {questionLimit.toLocaleString('en-US')} characters</span>
              </div>
              {length > questionLimit && <p id="ask-length-error">Shorten your question to 2,000 characters or fewer.</p>}
              <p id="ask-privacy" className="ask-note">Follow-up requests include up to four earlier questions from this page. Leaving or refreshing clears the conversation. Avoid including private information.</p>
            </form>
          </section>

          <section className="ask-panel ask-suggestions" aria-labelledby="ask-suggestions-title">
            <h2 id="ask-suggestions-title">{researcher ? 'Investigation prompts' : 'Suggested questions'}</h2>
            <p>Choose a prompt to copy it into your editable draft.</p>
            <ul>
              {questions.map((question) => <li key={question}>
                <button type="button" onClick={() => fillQuestion(question)}><span>{question}</span><ArrowUpRight size={17} aria-hidden="true" /></button>
              </li>)}
            </ul>
          </section>
          <Conversation turns={turns} evidence={evidence} researcher={researcher} onCancel={cancel}
            onRetry={() => void send(latest.question, latest.id)} />
        </div>
        <EvidencePanel evidence={evidence} researcher={researcher} />
      </div>

      <nav className="ask-related actions" aria-label="Related workspaces">
        <Link to="/research">Research Center overview</Link>
        <Link to="/research/literature">Scientific Literature</Link>
        <Link to="/exoplanets/light-curves">Light Curve Lab</Link>
        <Link to="/earth/change-detection">Change Detection Lab</Link>
      </nav>
    </div>
  );
}

export default function AskNvip() {
  const [params] = useSearchParams();
  const { session } = useAuth();
  const researcher = (session?.role) === 'researcher';
  const context = { ...readAssistantContext(params), source: readSourceContext(params) };
  return <AssistantWorkspace key={JSON.stringify(context)} initial={context} researcher={researcher} />;
}
