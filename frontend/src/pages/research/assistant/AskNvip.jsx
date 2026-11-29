import { useId, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowUpRight, CircleHelp, Send, Telescope } from 'lucide-react';
import { Button } from '../../../components/common/primitives.jsx';
import { useAuth } from '../../../hooks/useAuth.js';
import { candidatePath } from '../../exoplanets/catalogApi.js';
import { readSourceContext } from '../sourceContext.js';
import { assistantService, evidenceIndex, questionLimit, readAssistantContext } from './assistantBoundary.js';
import Conversation from './Conversation.jsx';
import EvidencePanel from './EvidencePanel.jsx';
import './assistant.css';

const suggestions = {
  explorer: [
    'How do scientists discover exoplanets?',
    'Why can a star dim even when there is no planet?',
    'What can a transit light curve tell us?',
    'How can satellites detect environmental changes?',
    'What does an AI prediction mean?',
    'What is the difference between a planet candidate and a confirmed planet?',
  ],
  researcher: [
    'What evidence distinguishes a transit candidate from a false positive?',
    'How does phase folding help interpret periodic transit signals?',
    'What are the limitations of the released transit classifiers?',
    'How does joint quality masking affect change estimates?',
    'How should low change-mask IoU affect scientific interpretation?',
    'How do Kepler and TESS catalog dispositions differ?',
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
  const composer = useRef(null);
  const evidence = evidenceIndex([], useId());
  const questions = suggestions[researcher ? 'researcher' : 'explorer'];

  function fillQuestion(question) {
    setDraft(question);
    composer.current?.focus();
  }

  return (
    <div className="ask-workspace" data-destination="research">
      <header className="ask-intro">
        <div>
          <nav aria-label="Breadcrumb"><Link to="/research">Research Discovery</Link><span aria-hidden="true"> / </span>Ask NVIP</nav>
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
            <div className="ask-panel-title"><Telescope size={21} aria-hidden="true" /><h2 id="ask-compose-title">Prepare a question</h2></div>
            {initial.candidate && <p className="ask-context">
              Selected catalog context: <Link to={candidatePath(initial.candidate.id, initial.candidate.mission)}>
                {initial.candidate.mission} {initial.candidate.id}
              </Link>. This is a navigation reference. No records have been retrieved.
            </p>}
            {initial.source && <p className="ask-context">
              Selected {initial.source.kind} reference <code>{initial.source.id}</code>. Source details require retrieval.
            </p>}
            <form className="ask-form" onSubmit={(event) => event.preventDefault()}>
              <label htmlFor="ask-question">Scientific question</label>
              <textarea ref={composer} id="ask-question" rows={5} maxLength={questionLimit}
                value={draft} onChange={(event) => setDraft(event.target.value)}
                placeholder={researcher ? 'What observation or method do you want to examine?' : 'Start with a question about space or Earth…'}
                aria-describedby="ask-availability ask-privacy" />
              <div className="ask-actions">
                <div className="actions">
                  <Button type="submit" disabled={!assistantService.available || !draft.trim()}>
                    <Send size={16} aria-hidden="true" />Submit question
                  </Button>
                  <Button variant="secondary" disabled={!draft} onClick={() => fillQuestion('')}>Clear draft</Button>
                </div>
                <span className="ask-count">{draft.length.toLocaleString('en-US')} / {questionLimit.toLocaleString('en-US')}</span>
              </div>
              <div className="ask-availability" id="ask-availability"><CircleHelp size={18} aria-hidden="true" /><p>{assistantService.notice}</p></div>
              <p id="ask-privacy" className="ask-note">Edits stay on this page. Leaving or refreshing discards them.</p>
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
          <Conversation messages={[]} evidence={evidence} onDraftQuestion={fillQuestion} />
        </div>
        <EvidencePanel evidence={evidence} researcher={researcher} />
      </div>

      <nav className="ask-related actions" aria-label="Related workspaces">
        <Link to="/research">Research Discovery</Link>
        <Link to="/research/literature">Scientific Literature</Link>
        <Link to="/exoplanets/light-curves">Light Curve Lab</Link>
        <Link to="/earth/change-detection">Change Detection Lab</Link>
      </nav>
    </div>
  );
}

export default function AskNvip() {
  const [params] = useSearchParams();
  const { session, preview } = useAuth();
  const researcher = (session?.role ?? preview?.role) === 'researcher';
  const context = { ...readAssistantContext(params), source: readSourceContext(params) };
  return <AssistantWorkspace key={JSON.stringify(context)} initial={context} researcher={researcher} />;
}
