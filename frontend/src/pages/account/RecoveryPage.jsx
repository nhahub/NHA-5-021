import { useLayoutEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Button, FormField } from '../../components/common/primitives.jsx';
import { useAuth } from '../../hooks/useAuth.js';
import { submitWorkspace } from '../../services/workspace.js';

const neutralReceipt = 'If your account exists, check your email to reset your password';

export default function RecoveryPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const { capabilities, clearSession } = useAuth();
  const [link, setLink] = useState(() => {
    const params = new URLSearchParams(location.search);
    const value = new URLSearchParams(location.hash.slice(1)).get('token') || params.get('token');
    return { token: value && value.length <= 1000 ? value : '', invalid: params.has('error') || ((location.hash.includes('token=') || params.has('token')) && (!value || value.length > 1000)) };
  });
  const [receipt, setReceipt] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useLayoutEffect(() => {
    if (location.search || location.hash) navigate('/account/recover', { replace: true, state: location.state });
  }, [location.search, location.hash, location.state, navigate]);

  async function submit(event) {
    event.preventDefault();
    if (busy || !capabilities?.recovery) return;
    const values = new FormData(event.currentTarget);
    setError('');
    const password = values.get('password');
    if (link.token && (password.length < 12 || password.length > 128 || password !== values.get('confirm'))) {
      setError(password !== values.get('confirm') ? 'Passwords do not match.' : 'Use 12 to 128 characters.');
      return;
    }
    setBusy(true);
    try {
      if (link.token) {
        await submitWorkspace('/web/auth/reset-password', { token: link.token, new_password: password });
        clearSession();
        setLink({ token: '', invalid: false });
        setReceipt('Password updated. Sign in again.');
      } else {
        await submitWorkspace('/web/auth/forgot-password', { email: values.get('email').trim() });
        setReceipt(neutralReceipt);
      }
    } catch (failure) {
      if (link.token && failure.status === 400) {
        setLink({ token: '', invalid: true });
      } else {
        setError(failure.status === 429 ? 'Too many requests. Try again later.' : 'Account recovery is temporarily unavailable. Try again later.');
      }
    } finally { setBusy(false); }
  }

  return <section className="auth-content motion-enter" aria-labelledby="recovery-title">
    <header className="auth-heading"><h1 id="recovery-title">{link.token ? 'Choose a new password.' : 'Reset your password.'}</h1></header>
    {!capabilities && <p role="status">Checking account recovery…</p>}
    {capabilities && !capabilities.recovery && <p role="status">Email recovery is unavailable on this site.</p>}
    {capabilities?.recovery && (receipt ? <p role="status">{receipt}</p> :
      <form onSubmit={submit} aria-labelledby="recovery-title">
        {link.invalid && <p role="alert">This recovery link is invalid or has expired. Request a new link below.</p>}
        <fieldset className="auth-credentials" aria-label={link.token ? 'Choose and confirm a password' : 'Request a recovery link'} disabled={busy}>
          {link.token ? <>
            <FormField id="recovery-password" name="password" label="New password" type="password" autoComplete="new-password"
              minLength={12} maxLength={128} required hint="Use 12 to 128 characters." />
            <FormField id="recovery-confirm" name="confirm" label="Confirm new password" type="password" autoComplete="new-password" required maxLength={128} />
          </> : <FormField id="recovery-email" name="email" label="Email address" autoComplete="email" type="email" required maxLength={255} />}
        </fieldset>
        {error && <p role="alert">{error}</p>}
        <Button type="submit" className="auth-submit" disabled={busy}>{busy ? 'Sending…' : link.token ? 'Save new password' : 'Send reset link'}</Button>
      </form>)}
    <p className="auth-switch"><Link to="/login" state={location.state}>Back to sign in</Link></p>
  </section>;
}
