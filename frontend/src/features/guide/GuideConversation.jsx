import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAudio } from '../audio/context.js';
import { apiFetch } from '../../services/api.js';
import { useCompanionSpeech } from '../../pages/research/assistant/useCompanionSpeech.js';
import { safeSourceUrl } from '../../pages/research/assistant/assistantBoundary.js';
import { guidePath, optionsFor } from './routes.js';

const guideLabels = {
  en: {
    title: 'NVIP assistant', language: 'Language', navigate: 'Find a page', cards: 'Learning cards', mission: 'Lunar mission',
    papers: 'Find papers', research: 'Cited research Q&A', priority: 'Candidate follow-up', question: 'Your question', send: 'Ask',
    wait: 'Looking up evidence…', open: 'Open page', close: 'Close assistant', narrator: 'Turn on narrator', mute: 'Turn off narrator',
    on: 'Narrator’s on', voice: 'Narrator settings', style: 'Voice style', robot: 'Robot companion', natural: 'Natural voice',
    speed: 'Reading speed', preview: 'Preview voice', stop: 'Stop', replay: 'Read answer',
    fail: 'The assistant is unavailable. Try again.', denied: 'Sign in again to use this tool.',
    verify: 'Verify your email in Account & Settings to use researcher tools.', account: 'Account & Settings',
    ready: 'Answer ready.', sources: 'Sources', noVoice: 'No local voice is installed for this language.',
  },
  ar: {
    title: 'مساعد NVIP', language: 'اللغة', navigate: 'اعثر على صفحة', cards: 'بطاقات التعلم', mission: 'مهمة قمرية',
    papers: 'ابحث عن أبحاث', research: 'إجابة بمراجع', priority: 'متابعة المرشحين', question: 'سؤالك', send: 'اسأل',
    wait: 'جارٍ البحث…', open: 'افتح الصفحة', close: 'إغلاق المساعد', narrator: 'تشغيل الراوي', mute: 'إيقاف الراوي',
    on: 'الراوي يعمل', voice: 'إعدادات الراوي', style: 'نمط الصوت', robot: 'صوت الروبوت', natural: 'صوت طبيعي',
    speed: 'سرعة القراءة', preview: 'معاينة الصوت', stop: 'إيقاف', replay: 'قراءة الإجابة',
    fail: 'المساعد غير متاح الآن. حاول مجدداً.', denied: 'سجل الدخول مجدداً لاستخدام هذه الأداة.',
    verify: 'أكد بريدك الإلكتروني في إعدادات الحساب لاستخدام أدوات الباحث.', account: 'إعدادات الحساب',
    ready: 'الإجابة جاهزة.', sources: 'المصادر', noVoice: 'لا يوجد صوت محلي مثبت لهذه اللغة.',
  },
};

export default function GuideConversation({ role, language, close }) {
  const t = guideLabels[language];
  const [tool, setTool] = useState('navigate');
  const [question, setQuestion] = useState('');
  const [turns, setTurns] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const abort = useRef(null);
  const speech = useCompanionSpeech({
    audio: useAudio(),
    language,
    localOnly: true,
    autoReadKey: 'nvip.guide.narrator',
    defaultStyle: 'natural',
    voiceStyleKey: 'nvip.guide.voiceStyle',
  });
  useEffect(() => () => abort.current?.abort(), []);
  function choose(next) {
    abort.current?.abort();
    abort.current = null;
    speech.stop();
    setBusy(false); setTool(next); setTurns([]); setError('');
  }
  async function send(event) {
    event.preventDefault();
    const text = question.trim();
    if (!text || busy) return;
    const controller = new AbortController();
    abort.current = controller;
    setBusy(true); setError('');
    try {
      const reply = await apiFetch('/assistant/ask', {
        method: 'POST', signal: controller.signal,
        headers: { 'Content-Type': 'application/json', 'X-NVIP-Request': '1' },
        body: JSON.stringify({ tool, language, question: text, history: turns.slice(-6).map((x) => x.question) }),
      });
      if (controller.signal.aborted) return;
      if (!reply || typeof reply.answer !== 'string' || !reply.answer.trim()) throw new Error('Missing assistant reply.');
      const turn = { question: text, reply, id: crypto.randomUUID() };
      setTurns((older) => [...older.slice(-9), turn]); setQuestion('');
      speech.autoSpeak(turn.id, reply);
    } catch (e) {
      if (!controller.signal.aborted) setError(e.status === 401 || e.status === 403 ? t.denied : t.fail);
    } finally { if (abort.current === controller) setBusy(false); }
  }
  function narrator() {
    const next = !speech.autoRead;
    speech.setAutoRead(next);
    if (next) speech.speak('preview', { answer: t.on }); else speech.stop();
  }
  return <>
    <div className="guide-tools" role="group" aria-label={t.title}>
      {optionsFor(role).map((id) => <button key={id} type="button" aria-pressed={tool === id} onClick={() => choose(id)}>{t[id]}</button>)}
    </div>
    {turns.map(({ id, question: prompt, reply }) => <article key={id} className="guide-turn">
      <strong>{prompt}</strong><p dir="auto">{reply.answer}</p>
      {reply.citations?.length > 0 && <details><summary>{t.sources} ({reply.citations.length})</summary>
        <ul>{reply.citations.map((c, i) => <li key={c.passage_id || c.document_id || i}>
          {safeSourceUrl(c.source_url) ? <a href={c.source_url} target="_blank" rel="noreferrer">{c.title}</a> : c.title}
          {c.quote && <blockquote dir="auto">{c.quote}</blockquote>}{c.required_notice && <small dir="auto">{c.required_notice}</small>}
        </li>)}</ul></details>}
      {guidePath(reply.route_key) && <Link to={guidePath(reply.route_key)} onClick={close}>{t.open}</Link>}{' '}
      {speech.voices.length > 0 && <button data-own-audio="" type="button" onClick={() => speech.speak(id, reply)}>{t.replay}</button>}
    </article>)}
    <form onSubmit={send}>
      <label>{t.question}<textarea dir="auto" value={question} maxLength={2000} rows={2} onChange={(e) => setQuestion(e.target.value)} required /></label>
      <button type="submit" disabled={busy || !question.trim()}>{t.send}</button>
      <span role="status">{busy ? t.wait : error || (turns.length ? t.ready : '')}</span>
    </form>
    <details className="guide-speech"><summary>{t.voice}</summary>
      {speech.voices.length ? <>
        <label>{t.voice}<select value={speech.selectedVoiceUri} onChange={(e) => speech.setSelectedVoiceUri(e.target.value)}>
          {speech.voices.map((v) => <option key={v.voiceURI || v.name} value={v.voiceURI || v.name}>{v.name} · {v.lang}</option>)}
        </select></label>
        <label>{t.style}<select value={speech.voiceStyle} onChange={(e) => speech.setVoiceStyle(e.target.value)}>
          <option value="natural">{t.natural}</option>
          <option value="robot">{t.robot}</option>
        </select></label>
        <label>{t.speed} <input type="range" min=".65" max="1.35" step=".05" value={speech.rate} onChange={(e) => speech.setRate(e.target.value)} /> {speech.rate.toFixed(2)}×</label>
        <div className="guide-tools" data-own-audio="">
          <button type="button" aria-pressed={speech.autoRead} onClick={narrator}>{speech.autoRead ? t.mute : t.narrator}</button>
          <button type="button" onClick={() => speech.speak('preview', { answer: t.title })}>{t.preview}</button>
          <button type="button" onClick={speech.stop}>{t.stop}</button>
        </div>
      </> : <p>{t.noVoice}</p>}
      {speech.errorMessage && <p role="status">{speech.errorMessage}</p>}
    </details>
  </>;
}
