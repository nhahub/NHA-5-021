import { useState } from 'react';
import { Button, FormField } from '../../components/common/primitives.jsx';
import { submitWorkspace } from '../../services/workspace.js';

export default function Authenticator({ session, updateSessionUser }) {
  const [setup, setSetup] = useState(null);
  const [backup, setBackup] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const active = session.mfa_enabled;
  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    const fields = Object.fromEntries(new FormData(form));
    setBusy(true);
    setNotice('');
    try {
      const action = active ? 'disable' : setup ? 'enable' : 'start';
      const result = await submitWorkspace('/web/auth/factor/' + action, { ...fields, setup: setup?.setup });
      if (action === 'start') {
        setSetup(result);
      } else {
        form.reset();
        setBackup(result.backup || '');
        setSetup(null);
        updateSessionUser({ ...session, mfa_enabled: result.enabled });
        setNotice('Other sessions have been signed out.');
      }
    } catch (error) {
      setNotice(error.status === 429 ? 'Too many attempts. Try again later.'
        : error.status === 400 || error.status === 401 ? 'Check your password and code. Setup expires after ten minutes.'
        : 'Could not update two-step sign-in. Refresh and check your account before trying again.');
    } finally { setBusy(false); }
  }
  return <section className="card account-card" aria-labelledby="factor-title">
    <h2 id="factor-title">Two-step sign-in</h2>
    <p>{active ? 'Your authenticator is connected.' : 'Require a code from your authenticator app when you sign in.'}</p>
    {backup ? <div role="status">
      <p>Save this single-use backup code somewhere private. It will only appear once. If you lose your device, use it with your password to sign in and turn off two-step sign-in.</p>
      <code style={{ overflowWrap: 'anywhere' }}>{backup}</code>
      <Button onClick={() => setBackup('')}>I saved the code</Button>
    </div> : <form className="account-form" onSubmit={submit}>
      {setup && <div><p>In your authenticator, add NVIP with a time-based key. Enter this key manually within ten minutes.</p>
        <code style={{ overflowWrap: 'anywhere' }}>{setup.key}</code></div>}
      {(active || setup) && <>
        <FormField id="factor-password" type="password" name="current_password" autoComplete="current-password" required maxLength={128} label="Current password" />
        <FormField id="factor-code" name="code" type="text" autoComplete="one-time-code" required maxLength={32} label={active ? 'Authenticator or backup code' : 'Authenticator code'} />
      </>}
      <Button type="submit" disabled={busy}>{active ? 'Turn off two-step sign-in' : setup ? 'Verify and enable' : 'Set up authenticator'}</Button>
      {setup && <Button type="button" variant="secondary" disabled={busy} onClick={() => { setSetup(null); setNotice(''); }}>Cancel</Button>}
    </form>}
    <p role="status">{notice}</p>
  </section>;
}
