import { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Check, Copy, KeyRound, Lock, MessageSquarePlus, MessagesSquare, Send, ShieldCheck, Telescope, UserPlus, Users } from 'lucide-react';
import WorkspaceBanner from '../../components/common/WorkspaceBanner.jsx';
import ImageCredits from '../../components/common/ImageCredits.jsx';
import { Button, FormField } from '../../components/common/primitives.jsx';
import { useAuth } from '../../hooks/useAuth.js';
import { apiFetch } from '../../services/api.js';
import { submitWorkspace, workspaceError } from '../../services/workspace.js';
import { imagery } from '../public/imagery.js';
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
          if ([401, 403].includes(reason.status)) { setMessages([]); after = '0'; }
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

  return (
    <section className="research-room" aria-label="Workspace conversation">
      <div className="room-heading">
        <div>
          <p className="room-kicker">{room.owner ? 'Room owner' : 'Invited member'}</p>
          <h2>{room.title}</h2>
        </div>
        {room.owner && (
          <Button variant="secondary" disabled={inviting} onClick={issueInvite}>
            <UserPlus size={16} aria-hidden="true" />
            {inviting ? 'Generating invite…' : 'Create invitation'}
          </Button>
        )}
      </div>
      {invite && (
        <div className="room-invite">
          <label>
            <span>Single-use 24-hour invitation code</span>
            <input readOnly value={invite} onFocus={e => e.target.select()} />
          </label>
          <Button variant="secondary" onClick={async () => {
            try { await navigator.clipboard.writeText(invite); setCopied(true); }
            catch { setError('Select and copy the invitation code.'); }
          }}>
            {copied ? <Check size={16} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />}
            {copied ? 'Copied' : 'Copy code'}
          </Button>
          <p className="room-invite-note">Share privately with one authorized researcher. The code expires after 24 hours or one claim.</p>
        </div>
      )}
      {readError && <p role="alert" className="room-alert">{readError}</p>}
      <div ref={scrollBox} className="room-history" role="log" aria-label="Messages" aria-live="polite"
        onScroll={e => { const el = e.currentTarget; atBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 32; }}>
        {!messages.length && !readError && (
          <div className="room-empty-thread">
            <MessagesSquare size={26} aria-hidden="true" />
            <p>{loaded ? 'No observations posted yet. Start the thread by sharing a finding, question, or HTTPS reference.' : 'Loading workspace messages…'}</p>
          </div>
        )}
        {messages.map(message => {
          const isSelf = message.author_id === user.user_id;
          const authorLabel = isSelf ? 'You' : (message.author_name || 'Researcher');
          return (
            <article key={message.message_id} className={`room-message${isSelf ? ' is-self' : ''}`}>
              <header>
                <strong>{authorLabel}</strong>
                <time dateTime={message.created_at}>{new Date(message.created_at).toLocaleString()}</time>
              </header>
              <p><MessageText text={message.body} /></p>
            </article>
          );
        })}
      </div>
      <form className="room-composer" onSubmit={post}>
        <label>
          <span>Message</span>
          <textarea value={draft} maxLength={2000} disabled={sending} rows={3}
            placeholder="Share an observation, catalog link, or HTTPS reference…" onChange={e => setDraft(e.target.value)} />
        </label>
        <div className="room-composer-actions">
          <span className="room-char-count">{draft.length.toLocaleString()} / 2,000</span>
          <Button type="submit" disabled={sending || !draft.trim()}>
            <Send size={16} aria-hidden="true" /> Send message
          </Button>
        </div>
      </form>
      {error && <p role="alert" className="room-alert">{error}</p>}
    </section>
  );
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
  return (
    <div className="rooms-layout">
      <aside className="room-chooser" aria-label="Workspace rooms">
        <div className="room-chooser-head">
          <h2>Your rooms</h2>
          {loaded && <span className="room-count">{rooms.length}</span>}
        </div>
        {!!rooms.length && (
          <>
            <label className="room-select-label">
              <span>Active workspace</span>
              <select value={selected} onChange={e => setSelected(e.target.value)}>
                {rooms.map(r => <option key={r.id} value={r.id}>{r.title}</option>)}
              </select>
            </label>
            <ul className="room-list">
              {rooms.map(r => (
                <li key={r.id}>
                  <button
                    type="button"
                    className={`room-list-item${r.id === selected ? ' is-active' : ''}`}
                    aria-pressed={r.id === selected}
                    onClick={() => setSelected(r.id)}
                  >
                    <strong>{r.title}</strong>
                    <small>{r.owner ? 'Owner' : 'Member'}</small>
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
        {!rooms.length && loaded && (
          <p className="room-empty-copy">No collaboration rooms yet. Create a room or join a colleague with a 24-hour invite code.</p>
        )}
        <div className="actions">
          <Button variant="secondary" disabled={!loaded || busy} onClick={() => { setError(''); setMode('create'); }}>
            <MessageSquarePlus size={16} aria-hidden="true" /> New workspace
          </Button>
          <Button variant="secondary" disabled={!loaded || busy} onClick={() => { setError(''); setMode('join'); }}>
            <KeyRound size={16} aria-hidden="true" /> Join workspace
          </Button>
        </div>
        {!loaded && !error && <p role="status" className="room-loading">Loading workspaces…</p>}
        {mode && (
          <form key={mode} className="room-mode-form" onSubmit={submit}>
            {mode === 'create'
              ? <FormField id="workspace-title" label="Workspace name" name="title" required maxLength={160} />
              : <FormField id="workspace-code" label="Invitation code" name="code" required maxLength={43} autoComplete="off" />}
            <div className="actions">
              <Button type="submit" disabled={busy}>{mode === 'create' ? 'Create workspace' : 'Join with code'}</Button>
              <Button variant="secondary" disabled={busy} onClick={() => setMode(null)}>Cancel</Button>
            </div>
          </form>
        )}
        {error && (
          <p role="alert" className="room-alert">
            {error} {!loaded && <Button variant="secondary" onClick={() => setRetry(r => r + 1)}>Retry</Button>}
          </p>
        )}
      </aside>
      <div className="room-thread-pane">
        {room ? <Thread key={room.id} room={room} user={user} /> : (
          <section className="research-room research-room--placeholder">
            <Telescope size={28} aria-hidden="true" />
            <h2>Select or create a workspace</h2>
            <p>Choose a room from the sidebar or start a new private collaboration room to discuss observations with colleagues.</p>
          </section>
        )}
      </div>
    </div>
  );
}

function RestrictedObservatory({ session, location }) {
  const image = imagery.jupiter;
  const signedInExplorer = Boolean(session && session.role !== 'researcher');

  return (
    <section className="workspaces-restricted" data-surface="dark-media" aria-labelledby="restricted-title">
      <img className="workspaces-restricted-bg" src={image.src} alt="" width={image.width} height={image.height} decoding="async" />
      <div className="workspaces-restricted-body">
        <p className="workspaces-restricted-kicker">
          <Lock size={15} aria-hidden="true" /> Researcher Collaboration Observatory
        </p>
        <h2 id="restricted-title">Discovery is better together.</h2>
        <p className="workspaces-restricted-lead">
          Research Workspaces give authorized investigators private, invite-only rooms to coordinate follow-up observations, share vetted references, and discuss model outputs.
        </p>

        <div className="workspaces-capabilities">
          <article>
            <Users size={20} aria-hidden="true" />
            <h3>Private research rooms</h3>
            <p>Create dedicated rooms for exoplanet candidates, light-curve triage, or satellite comparison studies.</p>
          </article>
          <article>
            <KeyRound size={20} aria-hidden="true" />
            <h3>Expiring 24-hour invites</h3>
            <p>Room owners generate cryptographic single-use invitation codes to admit colleagues securely.</p>
          </article>
          <article>
            <ShieldCheck size={20} aria-hidden="true" />
            <h3>Role-verified threads</h3>
            <p>Messages and membership are enforced server-side against authenticated SQL Researcher sessions.</p>
          </article>
        </div>

        {signedInExplorer ? (
          <div className="workspaces-access-box">
            <p className="workspaces-role-status">
              Signed in as <strong>{session.name}</strong> (Explorer). Private collaboration rooms require a Researcher account.
            </p>
            <div className="actions">
              <Button to="/research/assistant">Ask NVIP</Button>
              <Button to="/research/literature" variant="secondary">Open Scientific Literature</Button>
              <Link className="button button--secondary" to="/hub">Return to Exploration Hub</Link>
            </div>
          </div>
        ) : (
          <div className="workspaces-access-box">
            <p className="workspaces-role-status">
              Private conversations are available to signed-in Researchers.
            </p>
            <div className="actions">
              <Button to="/login" state={{ from: location }}>Sign in as a researcher</Button>
              <Button to="/register?role=researcher" state={{ from: location }} variant="secondary">Create researcher account</Button>
            </div>
          </div>
        )}
      </div>
      <div className="workspaces-restricted-credit"><ImageCredits images={[image]} /></div>
    </section>
  );
}

export default function ResearchWorkspaces() {
  const { session } = useAuth();
  const location = useLocation();
  const isResearcher = session?.role === 'researcher';

  return (
    <div className="research-workspaces-page" data-destination="research">
      <WorkspaceBanner
        eyebrow="Research Center · Private Collaboration"
        title="Research workspaces"
        description="Coordinate scientific investigations, share catalog and literature links, and collaborate in private invite-only rooms."
        image={imagery.jupiter}
        motif="orbital"
      />
      {isResearcher ? (
        <Rooms key={session.user_id} user={session} />
      ) : (
        <RestrictedObservatory session={session} location={location} />
      )}
    </div>
  );
}
