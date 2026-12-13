import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Link, Navigate, useSearchParams } from 'react-router-dom';
import AccessLink from '../../../features/access/AccessLink.jsx';
import { ArrowUpRight, CircleHelp, Pause, Play, RotateCcw, Send, Square, Telescope, Volume2 } from 'lucide-react';
import ImageCredits from '../../../components/common/ImageCredits.jsx';
import { Button } from '../../../components/common/primitives.jsx';
import { useAuth } from '../../../hooks/useAuth.js';
import { useAudio } from '../../../features/audio/context.js';
import { audioEvents } from '../../../features/audio/tones.js';
import { candidatePath } from '../../exoplanets/catalogApi.js';
import { imagery } from '../../public/imagery.js';
import { readSourceContext } from '../sourceContext.js';
import { askResearchQuestion, evidenceIndex, questionLength, questionLimit, readAssistantContext } from './assistantBoundary.js';
import CompanionAvatar from './CompanionAvatar.jsx';
import Conversation from './Conversation.jsx';
import EvidencePanel from './EvidencePanel.jsx';
import { useCompanionSpeech } from './useCompanionSpeech.js';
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

function resolveCompanionState(latestState, speechStatus, answeredPulse) {
  if (latestState === 'pending') return 'thinking';
  if (speechStatus === 'starting') return 'starting';
  if (speechStatus === 'speaking') return 'speaking';
  if (speechStatus === 'paused') return 'paused';
  if (latestState === 'error' || speechStatus === 'error') return 'error';
  if (answeredPulse) return 'answered';
  return 'idle';
}

function AssistantWorkspace({ initial, researcher }) {
  const audio = useAudio();
  const { play } = audio;
  const speech = useCompanionSpeech({ audio });
  const [draft, setDraft] = useState(initial.draft);
  const [turns, setTurns] = useState([]);
  const [answeredPulse, setAnsweredPulse] = useState(false);
  const composer = useRef(null);
  const active = useRef(null);
  const nextTurn = useRef(0);
  const pulseTimeout = useRef(null);
  const latest = turns.at(-1);
  const pending = latest?.state === 'pending';
  const length = questionLength(draft);
  const prefix = useId();
  const evidence = useMemo(
    () => evidenceIndex(turns.flatMap(({ id, reply }) => (reply?.citations ?? [])
      .map((citation) => ({ ...citation, id: `${id}/${citation.passageId}` }))), prefix),
    [turns, prefix],
  );
  const questions = suggestions[researcher ? 'researcher' : 'explorer'];

  useLayoutEffect(() => () => {
    clearTimeout(pulseTimeout.current);
    active.current?.controller.abort();
  }, []);

  useEffect(() => {
    if (!answeredPulse) return;
    clearTimeout(pulseTimeout.current);
    pulseTimeout.current = setTimeout(() => setAnsweredPulse(false), 1800);
    return () => clearTimeout(pulseTimeout.current);
  }, [answeredPulse]);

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
    speech.prepareAnswer();
    setAnsweredPulse(false);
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
      play(audioEvents.success);
      setAnsweredPulse(true);
      setDraft((current) => current.trim() === question ? '' : current);
      speech.autoSpeak(id, reply);
    } catch (error) {
      if (active.current === request && !controller.signal.aborted) {
        updateTurn(id, { state: 'error', error: error.message });
        play(audioEvents.warning);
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
    speech.stop();
    setAnsweredPulse(false);
    cancel();
    setTurns([]);
    fillQuestion('');
  }

  const companionState = resolveCompanionState(latest?.state, speech.status, answeredPulse);
  const latestCompleted = [...turns].reverse().find((t) => t.state === 'complete' && t.reply);
  const backdrop = imagery.cosmicCliffs;

  return (
    <div className="ask-workspace" data-destination="research">
      <header className="ask-intro" data-surface="dark-media">
        <img className="ask-intro-media" src={backdrop.src} alt="" width={backdrop.width} height={backdrop.height} decoding="async" />
        <div className="ask-intro-copy">
          <p className="ask-eyebrow">Research Center · Living Scientific Companion</p>
          <h1>What would you like to investigate?</h1>
          <p>{researcher
            ? 'Frame a scientific question around observations, methods, and the quality of available evidence. Ask NVIP cites curated passages and can speak verified responses aloud.'
            : 'Explore scientific questions through evidence, observations, and research. Ask NVIP retrieves grounded answers and can read them aloud.'}</p>

          <div className="ask-voice-bar" aria-label="Companion voice playback controls" data-own-audio="">
            <label className="ask-autoread-toggle">
              <input
                type="checkbox"
                checked={speech.autoRead}
                disabled={!speech.supported}
                onChange={(event) => speech.setAutoRead(event.target.checked)}
              />
              <span>Auto-read new answers</span>
            </label>
            {speech.supported && (
              <div className="actions">
                {latestCompleted && (
                  speech.status === 'starting' && speech.activeTurnId !== '__preview__' ? (
                    <Button type="button" variant="secondary" onClick={speech.stop}>
                      <Square size={14} aria-hidden="true" /> Stop
                    </Button>
                  ) : speech.status === 'speaking' && speech.activeTurnId !== '__preview__' ? (
                    <>
                      <Button type="button" variant="secondary" onClick={speech.pause}>
                        <Pause size={15} aria-hidden="true" /> Pause
                      </Button>
                      <Button type="button" variant="secondary" onClick={speech.stop}>
                        <Square size={14} aria-hidden="true" /> Stop
                      </Button>
                    </>
                  ) : speech.status === 'paused' && speech.activeTurnId !== '__preview__' ? (
                    <>
                      <Button type="button" variant="secondary" onClick={speech.resume}>
                        <Play size={15} aria-hidden="true" /> Resume
                      </Button>
                      <Button type="button" variant="secondary" onClick={speech.stop}>
                        <Square size={14} aria-hidden="true" /> Stop
                      </Button>
                    </>
                  ) : (
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() => speech.speak(latestCompleted.id, latestCompleted.reply)}
                    >
                      {speech.status === 'ended' ? <RotateCcw size={15} aria-hidden="true" /> : <Volume2 size={15} aria-hidden="true" />}
                      {speech.status === 'ended' ? 'Replay latest' : 'Listen to latest'}
                    </Button>
                  )
                )}
                <Button type="button" variant="secondary" onClick={() => speech.previewVoice()}>
                  {speech.activeTurnId === '__preview__' && (speech.status === 'starting' || speech.status === 'speaking') ? (
                    <><Square size={14} aria-hidden="true" /> Stop preview</>
                  ) : (
                    <><Volume2 size={15} aria-hidden="true" /> Preview voice</>
                  )}
                </Button>
              </div>
            )}
            {!speech.supported && (
              <p className="ask-voice-note">Speech playback is unavailable here; written answers and citations remain fully accessible.</p>
            )}
            {speech.supported && (
              <div className="ask-voice-settings">
                <label className="ask-voice-choice">
                  <span>Voice style</span>
                  <select
                    aria-label="Companion voice style"
                    value={speech.voiceStyle}
                    onChange={(event) => speech.setVoiceStyle(event.target.value)}
                  >
                    <option value="robot">Robot companion</option>
                    <option value="natural">Natural voice</option>
                  </select>
                </label>
                <label className="ask-voice-speed">
                  <span>Speed</span>
                  <input
                    type="range"
                    aria-label="Reading speed"
                    min="0.65"
                    max="1.35"
                    step="0.05"
                    value={speech.rate}
                    aria-valuetext={`${speech.rate.toFixed(2)} times`}
                    onChange={(event) => speech.setRate(event.target.value)}
                  />
                  <span className="ask-voice-speed-val">{speech.rate.toFixed(2)}×</span>
                </label>
                {speech.voices.length > 1 && (
                  <label className="ask-voice-choice">
                    <span>Fallback voice</span>
                    <select
                      aria-label="Fallback browser voice"
                      value={speech.selectedVoiceUri}
                      onChange={(event) => speech.setSelectedVoiceUri(event.target.value)}
                    >
                      {speech.voices.map((voice) => {
                        const uri = voice.voiceURI || voice.name;
                        return <option key={uri} value={uri}>{voice.name}</option>;
                      })}
                    </select>
                  </label>
                )}
              </div>
            )}
            {speech.supported && (
              <p className="ask-voice-note">Robot companion and natural voices synthesize on-device with no external cloud speech services.</p>
            )}
            {speech.errorMessage && (
              <p role="status" className="ask-voice-note">{speech.errorMessage}</p>
            )}
          </div>
          <div className="ask-backdrop-credit"><ImageCredits images={[backdrop]} /></div>
        </div>
        <CompanionAvatar state={companionState} speechLevel={speech.speechLevel} voiceStyle={speech.voiceStyle} />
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
                {researcher ? (
                  <p>Researcher RAG over curated papers and documents. Click any source button below an answer to inspect the research paper &amp; excerpt, or visit <Link to="/research/literature">Scientific Literature</Link> and <Link to="/research/workspaces">Research Workspaces</Link>.</p>
                ) : (
                  <p>Ask about the curated public reference collection. Looking for Student Learning Cards and the interactive Space Mission Simulator? Open <Link to="/research/student">Student Cards &amp; Mission Simulator</Link>.</p>
                )}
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
          <Conversation turns={turns} evidence={evidence} researcher={researcher} speech={speech} onCancel={cancel}
            onRetry={() => void send(latest.question, latest.id)} />
        </div>
        <EvidencePanel evidence={evidence} researcher={researcher} />
      </div>

      <nav className="ask-related actions" aria-label="Related workspaces">
        {!researcher && <Link to="/research/student">Student Cards &amp; Mission Simulator</Link>}
        <Link to="/research/literature">Scientific Literature &amp; Corpus</Link>
        <AccessLink to="/research/workspaces">Research Workspaces</AccessLink>
        <Link to="/exoplanets/catalog">Exoplanet Catalog</Link>
        <AccessLink to="/exoplanets/light-curves">Light Curve Lab</AccessLink>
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
  if (!researcher) {
    const search = context.draft ? '?' + new URLSearchParams({ question: context.draft }) : '';
    return <Navigate replace to={{ pathname: '/research/student', search }} />;
  }
  if (session.email_verified === false) return <Navigate replace to="/account" />;
  return <AssistantWorkspace key={JSON.stringify(context)} initial={context} researcher={researcher} />;
}
