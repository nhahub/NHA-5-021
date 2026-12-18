import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Accessibility, ArrowLeft, Compass, KeyRound, LogOut, Shield, Telescope, Trash2 } from 'lucide-react';
import PageShell from '../../components/common/PageShell.jsx';
import { Button, FormField, ScientificNotice } from '../../components/common/primitives.jsx';
import { initials } from '../../context/initials.js';
import { roles } from '../../context/auth.js';
import { useAuth } from '../../hooks/useAuth.js';
import { accountReturnTo } from '../../components/navigation/workspaceRoutes.js';
import { submitWorkspace } from '../../services/workspace.js';
import { ApiError } from '../../services/api.js';
import Authenticator from './Authenticator.jsx';
import './account.css';

function formatError(error, fallback) {
  if (error instanceof ApiError) {
    if ([404, 405, 501, 503].includes(error.status)) {
      return 'Account updates are temporarily unavailable. Try again later.';
    }
    if (error.payload?.error) return error.payload.error;
  }
  return fallback;
}

function DeleteAccount({ name, disabled }) {
  const dialog = useRef(null);
  const opener = useRef(null);
  const [available, setAvailable] = useState(false);
  useEffect(() => {
    let active = true;
    submitWorkspace('/web/auth/delete-check', {})
      .then(result => { if (active) setAvailable(result?.available === true); })
      .catch(() => { if (active) setAvailable(false); });
    return () => { active = false; };
  }, []);
  const [phrase, setPhrase] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  if (!available) return null;
  const expected = 'YES I WANT TO DELETE ' + name;
  const ready = phrase === expected && password.length > 0 && !busy && !disabled;

  function reset() {
    setPhrase('');
    setPassword('');
    setError('');
  }

  async function remove(event) {
    event.preventDefault();
    if (!ready) return;
    setBusy(true);
    setError('');
    try {
      const result = await submitWorkspace('/web/auth/delete', {
        confirmation: phrase, current_password: password,
      });
      if (result?.deleted !== true) throw new Error('Unconfirmed deletion');
      dialog.current?.close();
      // Discard all in-memory workspace and session state on confirmed deletion.
      window.location.replace('/');
    } catch (err) {
      setError(formatError(err, 'Could not confirm deletion. Check your account before trying again.'));
    } finally {
      setPassword('');
      setBusy(false);
    }
  }

  return (
    <section className="card account-removal" aria-labelledby="remove-title">
      <h2 id="remove-title">Delete account</h2>
      <p>Permanently remove your profile, saved account settings, messages and private workspaces.</p>
      <Button variant="destructive" disabled={disabled} onClick={event => { opener.current = event.currentTarget; dialog.current.showModal(); }}>
        <Trash2 size={16} aria-hidden="true" /> Delete account
      </Button>
      <dialog className="account-confirm" ref={dialog} aria-labelledby="confirm-delete-title"
        aria-describedby="delete-warning" onClose={() => { reset(); opener.current?.focus(); }} onCancel={event => { if (busy) event.preventDefault(); }}>
        <form className="account-form" onSubmit={remove}>
          <h2 id="confirm-delete-title">Delete your account?</h2>
          <p id="delete-warning">This cannot be undone. You’ll be signed out everywhere. Shared workspaces must have another owner.</p>
          <FormField id="delete-password" type="password" label="Current password" required maxLength={128}
            autoComplete="current-password" disabled={busy} value={password} onChange={e => setPassword(e.target.value)} />
          <FormField id="delete-phrase" label="Type the following text to confirm" hint={<bdi>{expected}</bdi>}
            required autoComplete="off" autoCapitalize="off" spellCheck={false} disabled={busy}
            value={phrase} onChange={e => setPhrase(e.target.value)} />
          {error && <p className="account-feedback is-error" role="alert">{error}</p>}
          <div className="actions">
            <Button variant="secondary" disabled={busy} onClick={() => dialog.current.close()}>Cancel</Button>
            <Button variant="destructive" type="submit" disabled={!ready} aria-busy={busy}>
              {busy ? 'Deleting…' : 'Permanently delete account'}
            </Button>
          </div>
        </form>
      </dialog>
    </section>
  );
}

function AccountWorkspace({ session, signOut, updateSessionUser }) {
  const { state } = useLocation();
  const { capabilities } = useAuth();
  const [verification, setVerification] = useState('idle');
  const verificationMethod = capabilities?.verificationMode;
  async function resendVerification() {
    if (verification === 'sending') return;
    setVerification('sending');
    try {
      await submitWorkspace('/web/auth/send-verification', {});
      setVerification('sent');
    } catch { setVerification('error'); }
  }
  const navigate = useNavigate();
  const returnTo = accountReturnTo(state?.returnTo);
  const roleKey = session?.role === 'researcher' ? 'researcher' : 'explorer';
  const roleMeta = roles[roleKey];
  const RoleIcon = roleKey === 'researcher' ? Telescope : Compass;

  const [name, setName] = useState(session?.name ?? '');
  const [profileStatus, setProfileStatus] = useState({ type: '', message: '' });
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [passwordStatus, setPasswordStatus] = useState({ type: '', message: '' });
  const [savingPassword, setSavingPassword] = useState(false);

  const [signOutError, setSignOutError] = useState('');

  async function leaveAccount() {
    setSignOutError('');
    try {
      await signOut();
      navigate('/', { replace: true });
    } catch {
      setSignOutError('Could not sign out. Please retry.');
    }
  }

  async function handleProfileSubmit(event) {
    event.preventDefault();
    setProfileStatus({ type: '', message: '' });
    const cleanName = name.trim();
    if (!cleanName) {
      setProfileStatus({ type: 'error', message: 'Enter your full name.' });
      return;
    }
    setSavingProfile(true);
    try {
      const { user } = await submitWorkspace('/web/auth/profile', { name: cleanName }, 'PATCH');
      updateSessionUser?.(user);
      setName(user?.name ?? cleanName);
      setProfileStatus({ type: 'success', message: 'Account profile updated.' });
    } catch (error) {
      setProfileStatus({ type: 'error', message: formatError(error, 'Could not update your profile right now.') });
    } finally {
      setSavingProfile(false);
    }
  }

  async function handlePasswordSubmit(event) {
    event.preventDefault();
    setPasswordStatus({ type: '', message: '' });
    if (!currentPassword) {
      setPasswordStatus({ type: 'error', message: 'Enter your current password.' });
      return;
    }
    if (newPassword.length < 12 || newPassword.length > 128) {
      setPasswordStatus({ type: 'error', message: 'Use a new password between 12 and 128 characters.' });
      return;
    }
    if (newPassword !== confirmPassword) {
      setPasswordStatus({ type: 'error', message: 'New password and confirmation do not match.' });
      return;
    }
    setSavingPassword(true);
    try {
      const { user } = await submitWorkspace('/web/auth/password', {
        current_password: currentPassword,
        new_password: newPassword,
      });
      updateSessionUser?.(user);
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      setPasswordStatus({ type: 'success', message: 'Password updated and session security rotated.' });
    } catch (error) {
      setPasswordStatus({ type: 'error', message: formatError(error, 'Could not update your password right now.') });
    } finally {
      setSavingPassword(false);
    }
  }

  return (
    <PageShell
      title="Account & Settings"
      description="View your signed-in identity, role permissions, profile information, and password security."
    >
      <div className="account-page">
        <div className="actions account-actions">
          <Button to={returnTo} variant="secondary">
            <ArrowLeft size={16} aria-hidden="true" />
            {returnTo === '/hub' ? 'Back to Exploration Hub' : 'Back to previous page'}
          </Button>
          {session && (
            <Button variant="secondary" className="sign-out" onClick={leaveAccount} disabled={savingProfile || savingPassword}>
              <LogOut size={16} aria-hidden="true" /> Sign out
            </Button>
          )}
        </div>
        {signOutError && <p role="alert" className="account-feedback is-error">{signOutError}</p>}

        <section className="account-identity-card" aria-labelledby="account-identity-title">
          <div className="account-identity-head">
            <div className="account-avatar" aria-hidden="true">
              <bdi>{initials(session?.name)}</bdi>
            </div>
            <div>
              <p className="account-kicker">Signed in</p>
              <h2 id="account-identity-title">{session?.name ?? 'Signed-in account'}</h2>
              <p className="account-email">
                {session?.email || 'Email address unavailable.'}
              </p>
            </div>
            <span className="account-role-pill" data-role={roleKey}>
              <RoleIcon size={15} aria-hidden="true" />
              {roleMeta?.label ?? 'Student'}
            </span>
          </div>
          {verificationMethod && session?.email_verified === false && (
            <div className="account-role-note">
              <div>
                <p>Verify your account email.</p>
                <Button variant="secondary" onClick={resendVerification} disabled={verification === 'sending'}>
                  {verification === 'sending' ? 'Sending…' : verificationMethod === 'code' ? 'Send verification code' : 'Send verification link'}
                </Button>
                {verificationMethod === 'code' && <p><Link to="/account/verify" state={{ verificationEmail: session.email }}>Enter verification code</Link></p>}
                <p role="status">{verification === 'sent' ? (verificationMethod === 'code' ? 'Check your email for a verification code.' : 'Check your email for a verification link.')
                  : verification === 'error' ? 'Verification email is unavailable. Try again later.' : ''}</p>
              </div>
            </div>
          )}
          <p className="account-role-note">
            <Shield size={15} aria-hidden="true" />
            {roleMeta.description} Account roles are fixed at registration.
          </p>
        </section>

        <div className="account-grid">
          <section className="card account-card" aria-labelledby="account-profile-title">
            <h2 id="account-profile-title">Profile information</h2>
            <p className="account-card-copy">
              Update your display name. Email changes are currently unavailable.
            </p>
            <form className="account-form" onSubmit={handleProfileSubmit} noValidate>
              <FormField
                id="account-name"
                label="Full name"
                type="text"
                autoComplete="name"
                maxLength={200}
                value={name}
                onChange={(event) => setName(event.target.value)}
              />
              {profileStatus.message && (
                <p
                  role={profileStatus.type === 'error' ? 'alert' : 'status'}
                  className={`account-feedback is-${profileStatus.type}`}
                >
                  {profileStatus.message}
                </p>
              )}
              <Button type="submit" disabled={savingProfile || savingPassword} aria-busy={savingProfile}>
                {savingProfile ? 'Saving profile…' : 'Save profile changes'}
              </Button>
            </form>
          </section>

          <section className="card account-card" aria-labelledby="account-password-title">
            <h2 id="account-password-title"><KeyRound size={19} aria-hidden="true" /> Password &amp; security</h2>
            <p className="account-card-copy">
              Changing your password verifies your current credentials, rotates your session cookie, and revokes earlier sessions.
            </p>
            <form className="account-form" onSubmit={handlePasswordSubmit} noValidate>
              <FormField
                id="account-current-password"
                label="Current password"
                type="password"
                autoComplete="current-password"
                value={currentPassword}
                onChange={(event) => setCurrentPassword(event.target.value)}
              />
              <FormField
                id="account-new-password"
                label="New password"
                type="password"
                autoComplete="new-password"
                hint="Use 12 to 128 characters."
                value={newPassword}
                onChange={(event) => setNewPassword(event.target.value)}
              />
              <FormField
                id="account-confirm-password"
                label="Confirm new password"
                type="password"
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)}
              />
              {passwordStatus.message && (
                <p
                  role={passwordStatus.type === 'error' ? 'alert' : 'status'}
                  className={`account-feedback is-${passwordStatus.type}`}
                >
                  {passwordStatus.message}
                </p>
              )}
              <Button type="submit" disabled={savingProfile || savingPassword} aria-busy={savingPassword}>
                {savingPassword ? 'Updating password…' : 'Update password'}
              </Button>
            </form>
          </section>
        </div>

        {capabilities?.mfa && typeof session.mfa_enabled === 'boolean' &&
          <Authenticator key={session.user_id} session={session} updateSessionUser={updateSessionUser} />}
        <section className="card account-preferences-link" aria-labelledby="account-a11y-link">
          <div>
            <h2 id="account-a11y-link"><Accessibility size={19} aria-hidden="true" /> Accessibility &amp; Sound</h2>
            <p>Display theme, high contrast, text size, chart color palettes, reduced motion, ambient music, and interaction sound live in their own preferences workspace.</p>
          </div>
          <Link className="button button--secondary" to="/accessibility">Open Accessibility &amp; Sound</Link>
        </section>

        {session && <DeleteAccount key={session.name} name={session.name} disabled={savingProfile || savingPassword} />}

        <ScientificNotice>
          Account settings require sign-in. Private collaboration is available to Researcher accounts.
        </ScientificNotice>
      </div>
    </PageShell>
  );
}

export default function AccountPage() {
  const { session, signOut, updateSessionUser } = useAuth();
  return (
    <AccountWorkspace
      key={session?.user_id ?? 'anon'}
      session={session}
      signOut={signOut}
      updateSessionUser={updateSessionUser}
    />
  );
}
