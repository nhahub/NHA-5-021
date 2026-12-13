import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { MessageCircle, X } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth.js';
import './guide.css';

const GuideConversation = lazy(() => import('./GuideConversation.jsx'));

const labels = {
  en: {
    title: 'NVIP assistant', language: 'Language', close: 'Close assistant',
    verify: 'Verify your email in Account & Settings to use researcher tools.', account: 'Account & Settings',
    wait: 'Loading assistant…',
  },
  ar: {
    title: 'مساعد NVIP', language: 'اللغة', close: 'إغلاق المساعد',
    verify: 'أكد بريدك الإلكتروني في إعدادات الحساب لاستخدام أدوات الباحث.', account: 'إعدادات الحساب',
    wait: 'جارٍ تحميل المساعد…',
  },
};

export default function GuideLauncher() {
  const { session, checking } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const popup = useRef(null);
  const opener = useRef(null);
  const [manualOpen, setOpen] = useState(false);
  const [dismissedVisit, setDismissedVisit] = useState(null);
  const open = manualOpen || (Boolean(session && location.state?.openGuide) && dismissedVisit !== location.key);
  const [language, setLanguage] = useState(() => {
    try { return localStorage.getItem('nvip.assistant.language') === 'ar' ? 'ar' : 'en'; } catch { return 'en'; }
  });
  const currentPath = location.pathname + location.search + location.hash;
  const t = labels[language];
  function close() { setOpen(false); setDismissedVisit(location.key); }
  useEffect(() => {
    if (open && session && popup.current && !popup.current.open) popup.current.showModal();
    if ((!open || !session) && popup.current?.open) popup.current.close();
  }, [open, session, location.key]);
  function launch() {
    if (!session) {
      navigate('/login', { state: { from: currentPath, openGuide: true } });
    } else setOpen(true);
  }
  if (['/login', '/register', '/account/recover', '/account/verify'].includes(location.pathname)) return null;
  return <>
    <button className="guide-launch" type="button" ref={opener} onClick={launch} disabled={checking}
      aria-haspopup="dialog" aria-expanded={Boolean(open && session)} aria-label={t.title} title={t.title}>
      <MessageCircle size={24} aria-hidden="true" /></button>
    <dialog className="guide-dialog" ref={popup} aria-labelledby="nvip-guide-title" dir={language === 'ar' ? 'rtl' : 'ltr'} lang={language}
      onClose={() => { close(); opener.current?.focus(); }} onClick={(e) => { if (e.target === popup.current) close(); }}>
      {open && session && <div className="guide-content"><header><h2 id="nvip-guide-title">{t.title}</h2>
        <button type="button" aria-label={t.close} onClick={close}><X size={20} /></button></header>
        <label>{t.language} <select value={language} onChange={(e) => {
          setLanguage(e.target.value);
          try { localStorage.setItem('nvip.assistant.language', e.target.value); } catch { /* Optional preference. */ }
        }}><option value="en">English</option><option value="ar">العربية</option></select></label>
        {session.role === 'researcher' && session.email_verified === false
          ? <p>{t.verify} <Link to="/account" onClick={close}>{t.account}</Link></p>
          : <Suspense fallback={<p role="status">{t.wait}</p>}>
            <GuideConversation key={String(session.user_id || session.email) + session.role + language} role={session.role} language={language} close={close} />
          </Suspense>}
      </div>}
    </dialog>
  </>;
}
