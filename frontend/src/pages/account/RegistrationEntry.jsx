import { useState } from 'react';
import { useLocation } from 'react-router-dom';
import { useAuth } from '../../hooks/useAuth.js';
import { accountReturnTo } from '../../components/navigation/workspaceRoutes.js';
import { Button } from '../../components/common/primitives.jsx';
import AuthPage from './AuthPage.jsx';

export default function RegistrationEntry() {
  const { session, checking, signOut } = useAuth();
  const { state } = useLocation();
  const [busy, setBusy] = useState(false);
  const [registering, setRegistering] = useState(false);
  const [error, setError] = useState('');

  async function confirmSignOut() {
    setBusy(true);
    setError('');
    try { await signOut(); }
    catch { setError('Could not sign out. Your current session is still active.'); }
    finally { setBusy(false); }
  }

  if (checking) return <p role="status">Checking session…</p>;
  // Publishing the new session must not unmount the active exit animation.
  if (!session || registering) return <AuthPage key="register" register onRegistering={setRegistering} />;

  return <section className="auth-content" aria-labelledby="auth-title">
    <header className="auth-heading">
      <h1 id="auth-title">Create a separate account.</h1>
      <p>You’re signed in. To register another account, confirm that you want to sign out first.</p>
    </header>
    <p>Registration requires an email address that isn’t already in use. Your existing account keeps its role.</p>
    {error && <p role="alert">{error}</p>}
    <div className="actions">
      <Button variant="secondary" className="sign-out" onClick={confirmSignOut} disabled={busy}>{busy ? 'Signing out…' : 'Sign out and continue'}</Button>
      <Button to={accountReturnTo(state?.returnTo)} variant="secondary">Keep my session</Button>
    </div>
  </section>;
}
