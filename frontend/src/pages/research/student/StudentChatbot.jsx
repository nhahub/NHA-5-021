import { useEffect, useId, useLayoutEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  ArrowUpRight,
  BookOpen,
  Compass,
  GraduationCap,
  Pause,
  Play,
  Rocket,
  RotateCcw,
  Send,
  Square,
  Volume2,
} from 'lucide-react';
import ReferenceLink from '../../../components/common/ReferenceLink.jsx';
import { Button, ErrorState, LoadingState } from '../../../components/common/primitives.jsx';
import { useAudio } from '../../../features/audio/context.js';
import { audioEvents } from '../../../features/audio/tones.js';
import CompanionAvatar from '../assistant/CompanionAvatar.jsx';
import { useCompanionSpeech } from '../assistant/useCompanionSpeech.js';
import MissionRealityPanel from './MissionRealityPanel.jsx';
import {
  askStudentQuestion,
  fetchStudentOverview,
  questionLength,
  questionLimit,
  runStudentSimulation,
  safeSourceUrl,
  studentSuggestions,
} from './studentBoundary.js';
import './student.css';

function StudentEvidencePanel({ citations }) {
  return (
    <aside className="student-panel" aria-labelledby="student-evidence-title">
      <div className="student-panel-title">
        <BookOpen size={20} aria-hidden="true" />
        <h2 id="student-evidence-title">Supporting NASA &amp; W3C Sources</h2>
      </div>
      {citations.length === 0 ? (
        <p className="student-note">
          Select a Learning Card or ask the Student Chatbot to inspect the verified source passages and required notices.
        </p>
      ) : (
        <ol className="student-evidence-list">
          {citations.map((entry) => {
            const url = safeSourceUrl(entry.url);
            return (
              <li key={entry.passageId}>
                <h3>{url ? <ReferenceLink href={url}>{entry.title}</ReferenceLink> : entry.title}</h3>
                <p className="student-note">
                  {entry.institution} {entry.locator ? `· ${entry.locator}` : ''} ({entry.passageId})
                </p>
                {entry.excerpt && <blockquote className="student-preline">{entry.excerpt}</blockquote>}
                {entry.notice && <p className="student-note student-preline">{entry.notice}</p>}
              </li>
            );
          })}
        </ol>
      )}
    </aside>
  );
}

function StudentConversation({ turns, speech, onCancel, onRetry, onFollowUp, onOpenMission }) {
  if (!turns.length) return null;
  const latest = turns.at(-1);

  return (
    <section className="student-panel" aria-labelledby="student-conv-title">
      <h2 id="student-conv-title">Student Tutor Conversation</h2>
      {turns.map((turn) => {
        const isCurrent = speech?.activeTurnId === turn.id;
        const isStarting = isCurrent && speech.status === 'starting';
        const isSpeaking = isCurrent && speech.status === 'speaking';
        const isPaused = isCurrent && speech.status === 'paused';
        return (
          <article key={turn.id} className="student-turn">
            <h3>Your question</h3>
            <p className="student-preline">{turn.question}</p>

            {turn.reply && (
              <div className="student-subbox">
                <div className="student-answer-head">
                  <div className="actions">
                    <span className="student-badge">{turn.reply.mode.replace('_', ' ')}</span>
                    <span className="student-badge">{turn.reply.model}</span>
                  </div>
                  {speech?.supported && turn.reply.answer && (
                    <div className="actions" data-own-audio="">
                      {isStarting ? (
                        <Button variant="secondary" onClick={speech.stop}>
                          <Square size={14} aria-hidden="true" /> Stop
                        </Button>
                      ) : isSpeaking ? (
                        <>
                          <Button variant="secondary" onClick={speech.pause}>
                            <Pause size={14} aria-hidden="true" /> Pause
                          </Button>
                          <Button variant="secondary" onClick={speech.stop}>
                            <Square size={14} aria-hidden="true" /> Stop
                          </Button>
                        </>
                      ) : isPaused ? (
                        <>
                          <Button variant="secondary" onClick={speech.resume}>
                            <Play size={14} aria-hidden="true" /> Resume
                          </Button>
                          <Button variant="secondary" onClick={speech.stop}>
                            <Square size={14} aria-hidden="true" /> Stop
                          </Button>
                        </>
                      ) : (
                        <Button variant="secondary" onClick={() => speech.speak(turn.id, { status: 'answered', answer: turn.reply.answer })}>
                          <Volume2 size={14} aria-hidden="true" /> Listen
                        </Button>
                      )}
                    </div>
                  )}
                </div>
                {isCurrent && speech?.errorMessage && <p role="status" className="student-note">{speech.errorMessage}</p>}
                <p className="student-preline">{turn.reply.answer}</p>

                {turn.reply.missionElements.length > 0 && (
                  <div className="student-subbox">
                    <h4>Mission Elements — What to Bring &amp; What to Use</h4>
                    {turn.reply.missionElements.map((el) => (
                      <div key={el.element_id} className="student-element-item">
                        <strong>{el.name}</strong>
                        <p>
                          <strong>Bring:</strong> {el.what_to_bring}
                        </p>
                        <p>
                          <strong>Use for:</strong> {el.what_to_use_it_for}
                        </p>
                        <p className="student-note">{el.exclusions}</p>
                      </div>
                    ))}
                    <div className="actions">
                      <Button variant="secondary" onClick={() => onOpenMission(turn.reply.simulation)}>
                        Open interactive simulation controls
                      </Button>
                    </div>
                  </div>
                )}

                {turn.reply.learningCards.length > 0 && (
                  <div className="student-subbox">
                    <h4>Related Learning Cards</h4>
                    {turn.reply.learningCards.map((card) => (
                      <div key={card.card_id} className="student-element-item">
                        <strong>{card.question}</strong>
                        <p>{card.answer}</p>
                      </div>
                    ))}
                  </div>
                )}

                {turn.reply.navigationGuides.length > 0 && (
                  <div className="student-subbox">
                    <h4>UI Navigation Guides</h4>
                    {turn.reply.navigationGuides.map((guide) => (
                      <div key={guide.guide_id} className="student-element-item">
                        <strong>{guide.title}</strong>
                        <ol>
                          {guide.steps.map((step) => (
                            <li key={step}>{step}</li>
                          ))}
                        </ol>
                      </div>
                    ))}
                  </div>
                )}

                {turn.reply.followUps.length > 0 && (
                  <div>
                    <p className="student-note">Suggested next steps:</p>
                    <ul className="student-followups">
                      {turn.reply.followUps.map((nextPrompt) => (
                        <li key={nextPrompt}>
                          <button type="button" onClick={() => onFollowUp(nextPrompt)}>
                            {nextPrompt}
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}

            {turn.state === 'cancelled' && <p className="student-note">Request cancelled.</p>}
            {turn.state === 'error' &&
              (turn === latest ? (
                <ErrorState message={turn.error} onRetry={onRetry} />
              ) : (
                <p className="student-note">{turn.error}</p>
              ))}
          </article>
        );
      })}
      {latest.state === 'pending' && (
        <div>
          <LoadingState message="Checking Learning Cards and Mission Simulation records…" />
          <Button variant="secondary" onClick={onCancel}>
            Cancel request
          </Button>
        </div>
      )}
    </section>
  );
}

function resolveStudentCompanionState(latestState, speechStatus, answeredPulse) {
  if (latestState === 'pending') return 'thinking';
  if (speechStatus === 'starting') return 'starting';
  if (speechStatus === 'speaking') return 'speaking';
  if (speechStatus === 'paused') return 'paused';
  if (latestState === 'error' || speechStatus === 'error') return 'error';
  if (answeredPulse) return 'answered';
  return 'idle';
}

export default function StudentChatbot() {
  const audio = useAudio();
  const { play } = audio;
  const speech = useCompanionSpeech({ audio });
  const [overview, setOverview] = useState(null);
  const [loadError, setLoadError] = useState('');
  const [loadingOverview, setLoadingOverview] = useState(true);
  const [retryCount, setRetryCount] = useState(0);
  const [tab, setTab] = useState('chat');
  const [answeredPulse, setAnsweredPulse] = useState(false);

  const [params] = useSearchParams();
  const [draft, setDraft] = useState(() => {
    const values = params.getAll('question');
    return values.length === 1 && questionLength(values[0]) <= questionLimit ? values[0].trim() : '';
  });
  const [turns, setTurns] = useState([]);
  const [selectedCardId, setSelectedCardId] = useState(null);
  const [cardQuery, setCardQuery] = useState('');

  const [missionState, setMissionState] = useState({
    scenario_id: 'lunar_base_30d',
    crewmembers: 4,
    duration_days: 30,
    water_profile: 'water_brief_reference',
    food_profile: 'bvad_nominal_iva',
    eva_crewmember_hours: 12.0,
    reserve_fraction: 0.0,
    selected_elements: [
      'breathable_oxygen',
      'co2_scrubbing_air_control',
      'drinking_rehydration_water',
      'crew_food_rations',
      'pressurized_lunar_habitat',
    ],
  });
  const [simulationResult, setSimulationResult] = useState(null);
  const [simulationBusy, setSimulationBusy] = useState(false);
  const [simulationError, setSimulationError] = useState('');

  const composer = useRef(null);
  const activeChat = useRef(null);
  const activeSim = useRef(null);
  const nextTurn = useRef(0);
  const pulseTimeout = useRef(null);
  const searchInputId = useId();

  useEffect(() => {
    const controller = new AbortController();
    fetchStudentOverview(controller.signal)
      .then((data) => {
        setOverview(data);
        if (data.scenarios.length) {
          const first = data.scenarios[0];
          setMissionState({
            ...first.default_inputs,
            scenario_id: first.scenario_id,
            selected_elements: [...(first.required_elements || [])],
          });
        }
        setLoadingOverview(false);
      })
      .catch((error) => {
        if (!controller.signal.aborted) {
          setLoadError(error.message);
          setLoadingOverview(false);
        }
      });
    return () => controller.abort();
  }, [retryCount]);

  useLayoutEffect(
    () => () => {
      clearTimeout(pulseTimeout.current);
      activeChat.current?.controller.abort();
      activeSim.current?.abort();
    },
    [],
  );

  useEffect(() => {
    if (!answeredPulse) return undefined;
    clearTimeout(pulseTimeout.current);
    pulseTimeout.current = setTimeout(() => setAnsweredPulse(false), 1800);
    return () => clearTimeout(pulseTimeout.current);
  }, [answeredPulse]);

  const length = questionLength(draft);
  const latest = turns.at(-1);
  const pendingChat = latest?.state === 'pending';

  async function sendQuestion(question, retryId, explicitCardId) {
    const size = questionLength(question);
    if (activeChat.current || !size || size > questionLimit) return;
    speech.prepareAnswer();
    setAnsweredPulse(false);
    const id = retryId ?? ++nextTurn.current;
    const controller = new AbortController();
    const request = { id, controller };
    activeChat.current = request;
    if (retryId) {
      setTurns((curr) => curr.map((t) => (t.id === id ? { ...t, state: 'pending', error: '' } : t)));
    } else {
      setTurns((curr) => [...curr, { id, question, state: 'pending' }]);
    }
    try {
      const history = turns
        .filter((t) => t.id < id && t.state === 'complete')
        .map((t) => t.question);
      const reply = await askStudentQuestion(question, controller.signal, {
        history,
        missionState,
        cardId: explicitCardId ?? selectedCardId,
      });
      if (activeChat.current !== request || controller.signal.aborted) return;
      setTurns((curr) => curr.map((t) => (t.id === id ? { ...t, state: 'complete', reply } : t)));
      if (reply.simulation) {
        setSimulationResult(reply.simulation);
      }
      play(audioEvents.success);
      setAnsweredPulse(true);
      setDraft((curr) => (curr.trim() === question ? '' : curr));
      if (reply.answer) {
        speech.autoSpeak(id, { status: 'answered', answer: reply.answer });
      }
    } catch (error) {
      if (activeChat.current === request && !controller.signal.aborted) {
        setTurns((curr) => curr.map((t) => (t.id === id ? { ...t, state: 'error', error: error.message } : t)));
        play(audioEvents.warning);
      }
    } finally {
      if (activeChat.current === request) activeChat.current = null;
    }
  }

  function cancelChat() {
    const req = activeChat.current;
    if (!req) return;
    activeChat.current = null;
    req.controller.abort();
    setTurns((curr) => curr.map((t) => (t.id === req.id ? { ...t, state: 'cancelled' } : t)));
    composer.current?.focus();
  }

  async function triggerSimulation(customState) {
    activeSim.current?.abort();
    const controller = new AbortController();
    activeSim.current = controller;
    setSimulationBusy(true);
    setSimulationError('');
    try {
      const result = await runStudentSimulation(customState || missionState, controller.signal);
      if (!controller.signal.aborted) {
        setSimulationResult(result);
      }
    } catch (error) {
      if (!controller.signal.aborted) {
        setSimulationError(error.message);
      }
    } finally {
      if (activeSim.current === controller) setSimulationBusy(false);
    }
  }

  const activeCard = overview?.cards.find((c) => c.card_id === selectedCardId) || null;
  const filteredCards = (overview?.cards || []).filter((c) => {
    const q = cardQuery.trim().toLowerCase();
    if (!q) return true;
    return (
      c.question.toLowerCase().includes(q)
      || c.answer.toLowerCase().includes(q)
      || (c.entry_terms || []).some((term) => term.toLowerCase().includes(q))
    );
  });

  const activeCitations = [];
  const seenCit = new Set();
  for (const cit of [...(latest?.reply?.citations || []), ...(simulationResult?.citations || []), ...(activeCard?.citations || [])]) {
    if (!seenCit.has(cit.passageId)) {
      seenCit.add(cit.passageId);
      activeCitations.push(cit);
    }
  }

  if (loadingOverview) {
    return <LoadingState message="Loading Student Learning Cards and Space Mission Simulator…" />;
  }
  if (loadError) {
    return (
      <ErrorState
        message={loadError}
        onRetry={() => {
          setLoadingOverview(true);
          setLoadError('');
          setRetryCount((n) => n + 1);
        }}
      />
    );
  }

  const companionState = resolveStudentCompanionState(latest?.state, speech.status, answeredPulse);
  const latestCompleted = [...turns].reverse().find((t) => t.state === 'complete' && t.reply?.answer);

  return (
    <div className="student-workspace" data-destination="research">
      <header className="student-intro">
        <div className="student-intro-copy">
          <nav aria-label="Breadcrumb">
            <Link to="/research">Research Center</Link>
            <span aria-hidden="true"> / </span>
            <span>Student Cards &amp; Mission Simulator</span>
          </nav>
          <h1>Learn space concepts and pack for a Moon mission.</h1>
          <p>
            Explore a learning card, ask about a space concept or check which supplies your simulated mission needs.
            Browse supporting sources in the <Link to="/research/literature">reference library</Link>.
          </p>
          <div className="student-scope-pill">
            <GraduationCap size={18} aria-hidden="true" />
            <span>{overview.cards.length} Learning Cards · {overview.elements.length} Mission Elements · {overview.glossary.length} Glossary Terms</span>
          </div>

          <div className="student-voice-bar" aria-label="Companion voice playback controls" data-own-audio="">
            <label className="student-autoread-toggle">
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
                      onClick={() => speech.speak(latestCompleted.id, { status: 'answered', answer: latestCompleted.reply.answer })}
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
            {speech.supported && (
              <div className="student-voice-settings">
                <label className="student-voice-choice">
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
                <label className="student-voice-speed">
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
                  <span className="student-voice-speed-val">{speech.rate.toFixed(2)}×</span>
                </label>
                {speech.voices.length > 1 && (
                  <label className="student-voice-choice">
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
            {speech.errorMessage && (
              <p role="status" className="student-note">{speech.errorMessage}</p>
            )}
          </div>
        </div>
        <CompanionAvatar compact state={companionState} speechLevel={speech.speechLevel} voiceStyle={speech.voiceStyle} />
      </header>

      <div className="student-mode-tabs" role="tablist" aria-label="Student learning modes">
        <Button
          role="tab"
          aria-selected={tab === 'chat'}
          variant={tab === 'chat' ? 'primary' : 'secondary'}
          onClick={() => setTab('chat')}
        >
          <GraduationCap size={16} aria-hidden="true" /> Student Chatbot
        </Button>
        <Button
          role="tab"
          aria-selected={tab === 'simulation'}
          variant={tab === 'simulation' ? 'primary' : 'secondary'}
          onClick={() => setTab('simulation')}
        >
          <Rocket size={16} aria-hidden="true" /> Space Mission Reality Simulator
        </Button>
      </div>

      <div className="student-grid">
        {tab === 'simulation' ? (
          <MissionRealityPanel
            scenarios={overview.scenarios}
            elements={overview.elements}
            nonAdditiveRules={overview.nonAdditiveRules}
            missionState={missionState}
            onChangeState={(next) => {
              if (next.scenario_id !== missionState.scenario_id || next.water_profile !== missionState.water_profile ||
                  next.food_profile !== missionState.food_profile || next.eva_crewmember_hours !== missionState.eva_crewmember_hours) {
                activeSim.current?.abort();
                setSimulationResult(null);
                setSimulationBusy(false);
              }
              setMissionState(next);
            }}
            simulationResult={simulationResult}
            simulationBusy={simulationBusy}
            simulationError={simulationError}
            onRunSimulation={() => void triggerSimulation()}
            onAskAboutMission={() => {
              setTab('chat');
              const prompt = `What elements should we bring and use for a ${missionState.crewmembers}-crew ${missionState.duration_days}-day lunar mission?`;
              setDraft(prompt);
              composer.current?.focus();
            }}
          />
        ) : (
          <div className="student-main">
            <section className="student-panel" aria-labelledby="student-compose-title">
              <div className="student-panel-title">
                <Compass size={20} aria-hidden="true" />
                <h2 id="student-compose-title">Ask the Student Chatbot</h2>
              </div>
              {activeCard && (
                <p className="student-note">
                  Focused Learning Card: <strong>{activeCard.question}</strong>{' '}
                  <button
                    type="button"
                    className="button button--secondary"
                    onClick={() => setSelectedCardId(null)}
                  >
                    Clear focus
                  </button>
                </p>
              )}

              <form
                className="student-form"
                onSubmit={(event) => {
                  event.preventDefault();
                  void sendQuestion(draft.trim());
                }}
              >
                <label htmlFor="student-question">Your question (concepts or mission elements)</label>
                <textarea
                  ref={composer}
                  id="student-question"
                  rows={4}
                  maxLength={questionLimit * 2}
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  placeholder="Ask what elements astronauts bring on a lunar mission, how much O2/water is needed, or ask about transits, light curves, or satellite bands…"
                />
                <div className="student-actions">
                  <div className="actions">
                    <Button type="submit" disabled={pendingChat || !length || length > questionLimit}>
                      <Send size={16} aria-hidden="true" /> Ask Student Chatbot
                    </Button>
                    <Button variant="secondary" disabled={!draft} onClick={() => setDraft('')}>
                      Clear draft
                    </Button>
                    <Button
                      variant="secondary"
                      disabled={!turns.length}
                      onClick={() => {
                        speech.stop();
                        cancelChat();
                        setTurns([]);
                      }}
                    >
                      Clear chat
                    </Button>
                  </div>
                  <span className="student-count">
                    {length.toLocaleString('en-US')} / {questionLimit.toLocaleString('en-US')} characters
                  </span>
                </div>
              </form>
            </section>

            <section className="student-panel student-prompts" aria-labelledby="student-prompts-title">
              <h2 id="student-prompts-title">Starter prompts</h2>
              <ul>
                {studentSuggestions.map((prompt) => (
                  <li key={prompt}>
                    <button
                      type="button"
                      onClick={() => {
                        setDraft(prompt);
                        composer.current?.focus();
                      }}
                    >
                      <span>{prompt}</span>
                      <ArrowUpRight size={16} aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ul>
            </section>

            <StudentConversation
              turns={turns}
              speech={speech}
              onCancel={cancelChat}
              onRetry={() => void sendQuestion(latest.question, latest.id)}
              onFollowUp={(nextPrompt) => void sendQuestion(nextPrompt)}
              onOpenMission={(sim) => {
                if (sim) setSimulationResult(sim);
                setTab('simulation');
              }}
            />
          </div>
        )}

        <aside className="student-sidebar">
          <section className="student-panel" aria-labelledby="learning-cards-title">
            <div className="student-panel-title">
              <GraduationCap size={20} aria-hidden="true" />
              <h2 id="learning-cards-title">Student Learning Cards</h2>
            </div>
            <div className="cards-filter">
              <label htmlFor={searchInputId}>Filter learning cards by topic or term</label>
              <input
                id={searchInputId}
                type="search"
                value={cardQuery}
                onChange={(event) => setCardQuery(event.target.value)}
                placeholder="Search transit, Kepler, false color, habitat, water…"
              />
            </div>
            <ul className="cards-list">
              {filteredCards.map((card) => {
                const selected = selectedCardId === card.card_id;
                return (
                  <li key={card.card_id} className={'card-flashcard' + (selected ? ' is-selected' : '')}>
                    <h3>{card.question}</h3>
                    <p>{card.answer}</p>
                    <div className="card-tags">
                      {(card.entry_terms || []).map((term) => (
                        <span key={term} className="student-badge">
                          {term}
                        </span>
                      ))}
                    </div>
                    <div className="actions">
                      <Button
                        variant="secondary"
                        onClick={() => {
                          setSelectedCardId(card.card_id);
                          setTab('chat');
                          void sendQuestion(card.question, undefined, card.card_id);
                        }}
                      >
                        Ask chatbot
                      </Button>
                    </div>
                  </li>
                );
              })}
            </ul>
          </section>

          <StudentEvidencePanel citations={activeCitations} />
        </aside>
      </div>
    </div>
  );
}
