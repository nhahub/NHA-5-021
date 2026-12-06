import { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import PageShell from '../../components/common/PageShell.jsx';
import { Button, FormField } from '../../components/common/primitives.jsx';
import { useAuth } from '../../hooks/useAuth.js';
import { apiFetch } from '../../services/api.js';
import { submitWorkspace, workspaceError } from '../../services/workspace.js';
import './workspaces.css';

function MessageText({ text }) {
  return text.split(/(https:\/\/[^\s<>]+)/g).map((part, index) => {
    if (part.startsWith('https://')) {
      try {
        const url = new URL(part);
        if (!url.username && !url.password) return <a key={index} href={url.href} rel="noreferrer" target="_blank">{part}</a>;
      } catch { /* Display invalid links as text. */ }
    }
    return part;
  });
}

function Thread({ room, user }) {
  const path = '/workspaces/' + room.id + '/messages';
  const [messages, setMessages] = useState([]);
  const [readError, setReadError] = useState('');
  const [loaded, setLoaded] = useState(false);
  const [draft, setDraft] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');
  const [invite, setInvite] = useState('');
  const [inviting, setInviting] = useState(false);
  const [copied, setCopied] = useState(false);
  const receipt = useRef(null);
  const refresh = useRef(null);
  const scrollBox = useRef(null);
  const atBottom = useRef(true);

  useEffect(() => {
    const controller = new AbortController();
    let after = '0', pending = false, timer;
    async function poll() {
      if (pending || controller.signal.aborted || document.hidden) return;
      clearTimeout(timer);
      pending = true;
      let delay = 4000;
      try {
        const data = await apiFetch(path + '?after=' + after, { signal: AbortSignal.any([controller.signal, AbortSignal.timeout(15000)]) });
        if (controller.signal.aborted) return;
        const batch = data.messages;
        if (batch.length) {
          after = batch.at(-1).message_id;
          setMessages(previous => [...previous, ...batch]);
          if (batch.length === 100) delay = 0;
        }
        setLoaded(true);
        setReadError('');
      } catch (reason) {
        if (!controller.signal.aborted) {
          setReadError(workspaceError(reason));
          if ([401,403].includes(reason.status)) { setMessages([]); after = '0'; }
        }
      } finally {
        pending = false;
        if (!controller.signal.aborted) timer = setTimeout(poll, delay);
      }
    }
    refresh.current = poll;
    void poll();
    document.addEventListener('visibilitychange', poll);
    return () => { controller.abort(); clearTimeout(timer); refresh.current = null; document.removeEventListener('visibilitychange', poll); };
  }, [path]);

  useEffect(() => {
    if (atBottom.current && scrollBox.current) scrollBox.current.scrollTop = scrollBox.current.scrollHeight;
  }, [messages]);

  async function post(event) {
    event.preventDefault();
    const body = draft.trim();
    if (!body || sending) return;
    if (receipt.current?.body !== body) receipt.current = { client_id: crypto.randomUUID(), body };
    setSending(true); setError('');
    try {
      await submitWorkspace(path, receipt.current);
      receipt.current = null; setDraft(''); atBottom.current = true;
      void refresh.current?.();
    } catch (reason) { setError(workspaceError(reason)); }
    finally { setSending(false); }
  }

  async function issueInvite() {
    setInviting(true); setError(''); setCopied(false);
    try {
      const result = await submitWorkspace('/workspaces/invites', { workspace_id: room.id });
      setInvite(result.code);
    } catch (reason) { setError(workspaceError(reason)); }
    finally { setInviting(false); }
  }

  return <section className="research-room" aria-label="Workspace conversation">
    <div className="room-heading"><h2>{room.title}</h2>
      {room.owner && <Button variant="secondary" disabled={inviting} onClick={issueInvite}>Create invitation</Button>}
    </div>
    {invite && <div className="room-invite">
      <label>Invitation code<input readOnly value={invite} onFocus={e => e.target.select()} /></label>
      <Button variant="secondary" onClick={async () => { try { await navigator.clipboard.writeText(invite); setCopied(true); } catch { setError('Select and copy the invitation code.'); } }}>{copied ? 'Copied' : 'Copy code'}</Button>
      <p>Share privately with one researcher. The code expires in 24 hours.</p>
    </div>}
    {readError && <p role="alert">{readError}</p>}
    <div ref={scrollBox} className="room-history" role="log" aria-label="Messages" aria-live="polite"
      onScroll={e => { const el=e.currentTarget; atBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 32; }}>
      {!messages.length && !readError && <p>{loaded ? 'No messages yet. Share the first observation.' : 'Loading messages…'}</p>}
      {messages.map(message => <article key={message.message_id}>
        <strong>{message.author_id === user.user_id ? 'You' : (message.author_name || 'Researcher')}</strong>{' '}
        <time dateTime={message.created_at}>{new Date(message.created_at).toLocaleString()}</time>
        <p><MessageText text={message.body} /></p>
      </article>)}
    </div>
    <form onSubmit={post}>
      <label>Message<textarea value={draft} maxLength={2000} disabled={sending}
        placeholder="Share a finding or a link to your work" onChange={e => setDraft(e.target.value)} /></label>
      <Button type="submit" disabled={sending || !draft.trim()}>Send message</Button>
    </form>
    {error && <p role="alert">{error}</p>}
  </section>;
}

function Rooms({ user }) {
  const [rooms, setRooms] = useState([]);
  const [selected, setSelected] = useState('');
  const [mode, setMode] = useState(null);
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [retry, setRetry] = useState(0);
  const [error, setError] = useState('');
  useEffect(() => {
    const controller = new AbortController();
    apiFetch('/workspaces', { signal: controller.signal }).then(({ workspaces }) => {
      if (controller.signal.aborted) return;
      setRooms(workspaces); setSelected(id => id || workspaces[0]?.id || ''); setLoaded(true); setError('');
    }).catch(reason => { if (!controller.signal.aborted) setError(workspaceError(reason)); });
    return () => controller.abort();
  }, [retry]);
  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    setBusy(true); setError('');
    try {
      const { workspaces: [room] } = await submitWorkspace(mode === 'create' ? '/workspaces' : '/workspaces/join', fields);
      setRooms(current => [...current.filter(r => r.id !== room.id), room]);
      setSelected(room.id); setMode(null);
    } catch (reason) { setError(workspaceError(reason)); }
    finally { setBusy(false); }
  }
  const room = rooms.find(r => r.id === selected);
  return <>
    <div className="room-chooser">
      {!!rooms.length && <label>Workspace<select value={selected} onChange={e => setSelected(e.target.value)}>
        {rooms.map(r => <option key={r.id} value={r.id}>{r.title}</option>)}
      </select></label>}
      {!rooms.length && loaded && <p>Create a workspace or join a colleague with an invitation code.</p>}
      <div className="actions"><Button variant="secondary" disabled={!loaded || busy} onClick={() => { setError(''); setMode('create'); }}>New workspace</Button>
        <Button variant="secondary" disabled={!loaded || busy} onClick={() => { setError(''); setMode('join'); }}>Join workspace</Button></div>
      {!loaded && !error && <p role="status">Loading workspaces…</p>}
      {mode && <form key={mode} onSubmit={submit}>
        {mode === 'create' ? <FormField id="workspace-title" label="Workspace name" name="title" required maxLength={160} /> :
          <FormField id="workspace-code" label="Invitation code" name="code" required maxLength={43} autoComplete="off" />}
        <div className="actions"><Button type="submit" disabled={busy}>{mode === 'create' ? 'Create workspace' : 'Join with code'}</Button>
          <Button variant="secondary" disabled={busy} onClick={() => setMode(null)}>Cancel</Button></div>
      </form>}
      {error && <p role="alert">{error} {!loaded && <Button onClick={() => setRetry(r => r+1)}>Retry</Button>}</p>}
    </div>
    {room && <Thread key={room.id} room={room} user={user} />}
  </>;
}

export default function ResearchWorkspaces() {
  const { session } = useAuth();
  const location = useLocation();
  return <PageShell title="Research workspaces" description="Discuss findings and share work with invited colleagues.">
    {session?.role === 'researcher' ? <Rooms key={session.user_id} user={session} /> :
      <section className="room-chooser"><p>Private conversations are available to signed-in researchers.</p>
        <Link to="/login" state={{ from: location }}>Sign in as a researcher</Link>{' · '}
        <Link to="/register?role=researcher" state={{ from: location }}>Create researcher account</Link></section>}
  </PageShell>;
}
