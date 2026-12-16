import { useEffect, useRef, useState } from 'react';
import { ArrowUpRight, Send, Compass, BookOpen, Telescope, Moon, FileText, Orbit } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAudio } from '../audio/context.js';
import { apiFetch } from '../../services/api.js';
import { useCompanionSpeech } from '../../pages/research/assistant/useCompanionSpeech.js';
import { safeSourceUrl } from '../../pages/research/assistant/assistantBoundary.js';
import { guidePath, optionsFor } from './routes.js';

const icons = { navigate: Compass, cards: BookOpen, mission: Moon, papers: FileText, research: Telescope, priority: Orbit };
const prompts = {
  en: { navigate: 'Where can I compare satellite images?', mission: 'How much water for 4 crew over 30 days?', cards: 'What is a transit?', papers: 'Find papers about Kepler', research: 'How does TESS detect planets?', priority: 'How do I prioritize a candidate?' },
  ar: { navigate: 'أين أقارن صور الأقمار الصناعية؟', mission: 'كم يحتاج 4 أشخاص من الماء لمدة 30 يوماً؟', cards: 'ما هو العبور الفلكي؟', papers: 'ابحث عن أبحاث حول كبلر', research: 'كيف يكتشف تيس الكواكب؟', priority: 'كيف أحدد أولوية دراسة كوكب؟' },
};

const alternatives = {
  en: { navigate: 'How do I open my account settings?', mission: 'Is 500 kg of water enough for 4 astronauts, 30 days and 10% reserve?', cards: 'How do we read a light curve?', papers: 'Lunar water resources', research: 'What is a transit?', priority: 'Where can I review the follow-up rubric?' },
  ar: { navigate: 'كيف أفتح إعدادات الحساب؟', mission: 'هل تكفي 500 كجم مياه لعدد 4 رواد لمدة 30 يوم و10٪ احتياطي؟', cards: 'كيف نقرأ منحنى الضوء؟', papers: 'Kepler', research: 'ما هو العبور الفلكي؟', priority: 'أين أجد أسباب أولوية المتابعة؟' },
};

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
  const feed = useRef(null);
  const input = useRef(null);
  useEffect(() => {
    const el = feed.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [turns, busy]);
  useEffect(() => {
    const el = feed.current;
    if (document.documentElement.dataset.reducedMotion === 'true') return;
    el?.animate?.([{ opacity: 0.55 }, { opacity: 1 }], { duration: 185 });
  }, [language]);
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
    if (next === tool) return;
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
      setTurns((older) => [...older.slice(-9), turn]); setQuestion(value => value.trim() === text ? '' : value);
      speech.autoSpeak(turn.id, reply);
    } catch (e) {
      if (!controller.signal.aborted) setError(e.status === 401 || e.status === 403 ? 'denied' : 'fail');
    } finally { if (abort.current === controller) setBusy(false); }
  }
  function narrator() {
    const next = !speech.autoRead;
    speech.setAutoRead(next);
    if (next) speech.speak('preview', { answer: t.on }); else speech.stop();
  }
  return <>
    <div className="guide-feed" ref={feed} role="region" aria-label={t.title} tabIndex={0}>
    {!turns.length && <h3>{language === 'ar' ? 'كيف يمكنني مساعدتك؟' : 'How can I help you today?'}</h3>}
    <div className="guide-tools guide-choices" role="group" aria-label={t.title}>
      {optionsFor(role).map(id => {
        const Icon = icons[id];
        return <button key={id} type="button" aria-pressed={tool === id} onClick={() => choose(id)}>
          <Icon size={17} aria-hidden="true" />{t[id]}</button>;
      })}
    </div>
    {!turns.length && !busy && <div className="guide-starters">
      <small>{language === 'ar' ? 'أسئلة مقترحة' : 'Try a question'}</small>
      {[prompts, alternatives].map((items, index) => <button key={index} type="button" className="guide-suggest" onClick={() => {
        setQuestion(items[language][tool]); input.current?.focus();
      }}><span dir="auto">{items[language][tool]}</span><ArrowUpRight aria-hidden="true" size={18} /></button>)}
    </div>}
    {turns.map(({ id, question: prompt, reply }) => <article key={id} className="guide-turn">
      <strong dir="auto">{prompt}</strong><p dir="auto">{reply.answer}</p>
      {reply.citations?.length > 0 && <details><summary>{t.sources} ({reply.citations.length})</summary>
        <ul>{reply.citations.map((c, i) => <li key={c.passage_id || c.document_id || i}>
          {safeSourceUrl(c.source_url) ? <a href={c.source_url} target="_blank" rel="noreferrer">{c.title}</a> : c.title}
          {c.publicationDate && <small> · {c.publicationDate}</small>}
          {c.quote && <blockquote dir="auto">{c.quote}</blockquote>}{c.required_notice && <small dir="auto">{c.required_notice}</small>}
        </li>)}</ul></details>}
      {guidePath(reply.route_key) && <Link to={guidePath(reply.route_key)} onClick={close}>{t.open}</Link>}{' '}
      {speech.voices.length > 0 && <button data-own-audio="" type="button" onClick={() => speech.speak(id, reply)}>{t.replay}</button>}
    </article>)}
    {busy && <p className="guide-loading" aria-hidden="true">{t.wait}</p>}
    </div>
    <div className="guide-bottom">
    <form onSubmit={send}>
      <textarea ref={input} aria-label={t.question} placeholder={language === 'ar' ? 'اسأل مساعد NVIP…' : 'Ask NVIP…'} dir="auto"
        value={question} maxLength={2000} rows={2} onChange={(e) => setQuestion(e.target.value)} required />
      <button type="submit" aria-label={error === 'fail' ? (language === 'ar' ? 'حاول مجدداً' : 'Retry') : t.send}
        disabled={busy || !question.trim()}><Send size={19} aria-hidden="true" /></button>
    </form>
    <span role="status" className={error ? 'guide-error' : 'guide-sr'}>{busy ? t.wait : t[error] || (turns.length ? t.ready : '')}</span>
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
    </div>
  </>;
}
