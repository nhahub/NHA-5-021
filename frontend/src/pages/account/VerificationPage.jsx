import { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Button, FormField } from '../../components/common/primitives.jsx';
import { useAuth } from '../../hooks/useAuth.js';
import { apiFetch } from '../../services/api.js';
import { submitWorkspace } from '../../services/workspace.js';

export default function VerificationPage() {
  const { capabilities, session, updateSessionUser } = useAuth();
  const { state } = useLocation();
  const [busy, setBusy] = useState(false);
  const [sending, setSending] = useState(false);
  const [notice, setNotice] = useState('');
  const [verified, setVerified] = useState(false);
  const [error, setError] = useState('');
  const email = typeof state?.verificationEmail === 'string' ? state.verificationEmail : session?.email || '';

  async function resend(event) {
    const form = event.currentTarget.form;
    const address = form.elements.namedItem('email');
    if (busy || sending || !address.reportValidity()) return;
    setSending(true);
    setNotice('');
    setError('');
    try {
      await submitWorkspace('/web/auth/send-verification', { email: address.value.trim() });
      setNotice('If the account is eligible, check your inbox and spam folder. Use the most recent code. Allow two minutes between requests.');
    } catch (reason) {
      setError(reason.status === 429 ? 'Too many requests. Try again later.' : 'Unable to request a code. Try again later.');
    } finally { setSending(false); }
  }

  async function verify(event) {
    event.preventDefault();
    if (busy || sending || capabilities?.verificationMode !== 'code') return;
    const form = event.currentTarget;
    const fields = new FormData(form);
    const address = fields.get('email').trim();
    const code = fields.get('code').trim();
    if (!code) { setError('Enter the code from your email.'); return; }
    setNotice('');
    setBusy(true);
    setError('');
    try {
      await submitWorkspace('/web/auth/verify-email', { email: address, code });
      form.reset();
      setVerified(true);
      if (session) {
        try {
          const { user } = await apiFetch('/web/auth/me', { signal: AbortSignal.timeout(8000) });
          if (user?.user_id === session.user_id) updateSessionUser(user);
        } catch { /* The account page refreshes session state on reload. */ }
      }
    } catch (reason) {
      setError(reason.status === 429 ? 'Too many attempts. Try again later.'
        : [400, 401, 403].includes(reason.status) ? 'That verification code is invalid or has expired.'
        : 'Email verification is unavailable. Try again later.');
    } finally { setBusy(false); }
  }

  return <section className="auth-content motion-enter" aria-labelledby="verify-title">
    <header className="auth-heading"><h1 id="verify-title">Verify your email.</h1></header>
    {!capabilities && <p role="status">Checking email verification…</p>}
    {capabilities && capabilities.verificationMode !== 'code' && <p role="status">
      {capabilities.verificationMode === 'link' ? 'Open the verification link sent to your email.' : 'Email verification is unavailable on this site.'}
    </p>}
    {verified ? <p role="status">Your email has been verified.</p> : capabilities?.verificationMode === 'code' &&
      <form onSubmit={verify} aria-labelledby="verify-title">
        <fieldset className="auth-credentials" disabled={busy || sending} aria-label="Email and verification code">
          <FormField label="Email address" id="verify-email" name="email" type="email" autoComplete="email" maxLength={255} required defaultValue={email} />
          <FormField label="Verification code" id="verify-code" name="code" type="text" inputMode="numeric" autoComplete="one-time-code"
            autoCapitalize="none" spellCheck={false} maxLength={32} required hint={capabilities.resendVerification ? 'Codes expire after 15 minutes.' : 'Enter the code from your email.'} />
        </fieldset>
        {error && <p role="alert">{error}</p>}
        {notice && <p role="status">{notice}</p>}
        <Button className="auth-submit" type="submit" disabled={busy || sending}>{busy ? 'Verifying…' : 'Verify email'}</Button>
        {capabilities.resendVerification && <Button type="button" variant="secondary" onClick={resend} disabled={busy || sending}>
          {sending ? 'Requesting code…' : 'Resend code'}
        </Button>}
      </form>}
    <p className="auth-switch">{session ? <Link to="/account">Back to account</Link>
      : <Link to="/login" state={{ from: state?.from, openGuide: state?.openGuide === true }}>Back to sign in</Link>}</p>
  </section>;
}
