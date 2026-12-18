import { RoleDetails } from '../../components/common/RoleDetails.jsx';
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ConnectionTimeout, prepareLogin } from '../../services/loginReadiness.js';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { AlertCircle, Compass, Eye, EyeOff, Telescope } from 'lucide-react';
import { Button } from '../../components/common/primitives.jsx';
import { roles } from '../../context/auth.js';
import { useAuthPortal } from '../../context/authPortal.js';
import { useAuth } from '../../hooks/useAuth.js';
import { useAudio } from '../../features/audio/context.js';
import { audioEvents } from '../../features/audio/tones.js';
import { ApiError } from '../../services/api.js';
import { beginAuthVerificationPull } from './accretionExit.js';

const registrationRejected = 'Could not create your account. Check your details and try again.';

const rolePresentation = {
  explorer: {
    accent: 'exoplanets',
    Icon: Compass,
  },
  researcher: {
    accent: 'research',
    Icon: Telescope,
  },
};

function RoleChoice({ selectedRole, onChange, paused }) {
  function selectAdjacent(event) {
    const direction = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
    if (!direction || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const radios = Array.from(event.currentTarget.form.elements.namedItem('role')).filter(radio => !radio.disabled);
    const index = radios.indexOf(event.currentTarget);
    const next = radios[(index + direction + radios.length) % radios.length];
    event.preventDefault();
    next.focus();
    onChange(next.value);
  }

  return (
    <fieldset className="auth-role-group">
      <legend>Choose an account type</legend>
      <div className="auth-role-options">
        {Object.entries(roles).map(([key, { label, description }]) => {
          const { accent, Icon } = rolePresentation[key];
          return (
            <div key={key} className="role-choice" data-destination={accent}>
              <label className="auth-role">
                <input type="radio" name="role" value={key} checked={selectedRole === key} disabled={paused && key === 'researcher'}
                  aria-labelledby={`role-${key}-label`} aria-describedby={`role-${key}-description`}
                  onKeyDown={selectAdjacent} onChange={() => onChange(key)} />
                <span className="auth-role-icon"><Icon size={21} aria-hidden="true" /></span>
                <span className="auth-role-label" id={`role-${key}-label`}>{label}</span>
                <span className="auth-role-description" id={`role-${key}-description`}>{paused && key === 'researcher' ? 'New Researcher accounts are paused until email verification is available.' : description}</span>
              </label>
              {!(paused && key === 'researcher') && <RoleDetails role={key} description={description} action={`Choose ${label}`} onSelect={() => onChange(key)} />}
            </div>
          );
        })}
      </div>
    </fieldset>
  );
}

function CredentialField({ id, label, type = 'text', error, hint, ...props }) {
  const password = type === 'password';
  const [visible, setVisible] = useState(false);
  const input = useRef(null);
  const describedBy = [error && `${id}-error`, hint && `${id}-hint`].filter(Boolean).join(' ');
  const control = <input {...props} id={id} ref={input} type={visible ? 'text' : type}
    aria-invalid={error ? 'true' : undefined} aria-describedby={describedBy || undefined} />;

  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {password ? <div className="auth-password-control">
        {control}
        <button type="button" className="auth-password-toggle" aria-controls={id}
          aria-label={`${visible ? 'Hide' : 'Show'} ${label.toLowerCase()}`}
          onMouseDown={(event) => {
            if (event.button === 0 && document.activeElement === input.current) event.preventDefault();
          }} onClick={() => setVisible(value => !value)}>
          {visible ? <EyeOff size={20} aria-hidden="true" /> : <Eye size={20} aria-hidden="true" />}
        </button>
      </div> : control}
      {error && <small className="field-error" id={`${id}-error`}>{error}</small>}
      {hint && <small id={`${id}-hint`}>{hint}</small>}
    </div>
  );
}

function validateCredentials(form, register) {
  const { name, email, password, confirm } = form.elements;
  const errors = {};
  if (register && !name.value.trim()) errors.name = 'Enter your full name.';

  const address = email.value.trim();
  if (!address) errors.email = 'Enter your email address.';
  else if (email.validity.typeMismatch || /[^\x21-\x7E]/.test(address) || !address.split('@')[1]?.includes('.')) {
    errors.email = 'Enter a valid email address.';
  }

  // The account service counts Unicode code points for passwords.
  const length = Array.from(password.value).length;
  if (!length) errors.password = 'Enter your password.';
  else if (register && length < 12) errors.password = 'Use at least 12 characters.';
  else if (length > 128) errors.password = 'Use no more than 128 characters.';

  if (register && !confirm.value) errors.confirm = 'Confirm your password.';
  else if (register && password.value && password.value !== confirm.value) errors.confirm = 'Passwords do not match.';
  return errors;
}

const credentialsRejected = 'Username or password is incorrect';

function accountError(reason, register) {
  if (reason instanceof ConnectionTimeout) return 'The database is still starting. Please try again shortly.';
  if (reason instanceof ApiError && reason.status === undefined) {
    return 'Could not connect. Check your internet connection and try again.';
  }
  if (reason?.status === 429) return 'Too many attempts. Try again shortly.';
  if (!register && reason?.status === 401) return credentialsRejected;
  if (register && reason?.status === 403) return 'Researcher registration is paused until email verification is available.';
  if (register && reason?.status === 409) return registrationRejected;
  if (register && reason?.status === 400) return 'Check your name, email address and password, then try again.';
  if (reason?.status === 400) return 'Check your email address and password, then try again.';
  return 'The account service is unavailable. Try again shortly.';
}

export default function AuthPage({ register = false, onRegistering }) {
  const [params, setParams] = useSearchParams();
  const { state } = useLocation();
  const navigate = useNavigate();
  const { authenticate, capabilities } = useAuth();
  const authPortal = useAuthPortal();
  const audio = useAudio();
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState('');
  const [recoveryEmail, setRecoveryEmail] = useState('');
  const [fieldErrors, setFieldErrors] = useState({});
  const [factor, setFactor] = useState(false);
  const testSite = document.documentElement.dataset.nvipSite === 'test';
  const suspended = document.documentElement.dataset.nvipSite === 'paused';
  const paused = capabilities?.researcherRegistration === false;
  const [verificationEmail, setVerificationEmail] = useState('');
  const focusError = useRef(null);
  const pending = useRef(false);
  const [slow, setSlow] = useState(false);
  const connection = useRef(null);
  useEffect(() => {
    const controller = new AbortController();
    const state = { signal: controller.signal };
    connection.current = state;
    return () => {
      controller.abort();
      state.dispose?.();
    };
  }, [register]);
  const roleKey = params.get('role');
  const selectedRole = Object.hasOwn(roles, roleKey) ? roleKey : 'explorer';
  const title = register ? 'Create your account.' : 'Sign in.';
  const showRegistrationRecovery = register && formError === registrationRejected;
  const showLoginRecovery = !register && formError === credentialsRejected;
  const signInPrompt = <>Already have an account? <Link to="/login" state={recoveryEmail
    ? { ...state, signInEmail: recoveryEmail } : state}>Sign in</Link></>;
  const createAccount = <>New to NVIP? <Link to="/register" state={state}>Create an account</Link></>;

  useLayoutEffect(() => {
    focusError.current?.focus();
    focusError.current = null;
  }, [fieldErrors]);

  function editCredentials(event) {
    const current = connection.current;
    if ((!register || testSite) && current && !current.initial && !pending.current && !current.signal.aborted) {
      current.initial = prepareLogin(current.signal);
    }
    if (formError) setFormError('');
    if (verificationEmail) setVerificationEmail('');
    if (recoveryEmail) setRecoveryEmail('');
    if (Object.keys(fieldErrors).length) setFieldErrors(validateCredentials(event.currentTarget.form, register));
  }

  async function submit(event) {
    event.preventDefault();
    if (pending.current) return;
    if (suspended || (register && paused && selectedRole === 'researcher')) return;
    const form = event.currentTarget;
    const errors = validateCredentials(form, register);
    if (testSite && !errors.email && !form.elements.email.value.trim().toLowerCase().endsWith('@example.test')) {
      errors.email = 'Use a fictional email ending in @example.test on this test site.';
    }
    const firstError = Object.keys(errors)[0];
    setFormError('');
    setFieldErrors(errors);
    if (firstError) {
      focusError.current = form.elements.namedItem(firstError);
      return;
    }
    const fields = Object.fromEntries(new FormData(form));
    pending.current = true;
    onRegistering?.(true);
    setBusy(true);
    const start = performance.now();
    const destination = state?.from || '/hub';
    if (destination === '/hub') void import('../exploration/Hub.jsx').catch(() => {});
    const current = connection.current;
    let pull, minPullDelay;
    function onReady() {
      if (pull) return;
      pull = beginAuthVerificationPull(authPortal?.layoutRef?.current, authPortal?.diskRef?.current);
      minPullDelay = document.documentElement.dataset.reducedMotion === 'true'
        ? Promise.resolve() : new Promise(resolve => window.setTimeout(resolve, 1300));
    }
    const showProgress = window.setTimeout(() => setSlow(true), 2000);
    current.dispose = () => {
      clearTimeout(showProgress);
      if (pull) void pull.revert();
    };
    const readiness = { signal: current.signal, initial: current.initial, onReady, onWaiting: () => setSlow(true) };
    current.initial = undefined;
    if (register && !testSite) onReady();
    try {
      const result = await authenticate(register ? 'register' : 'login', register
        ? { name: fields.name, role: selectedRole, email: fields.email, password: fields.password }
        : { email: fields.email, password: fields.password, code: fields.code?.trim() }, readiness);
      clearTimeout(showProgress);
      setSlow(false);
      await minPullDelay;
      if (current.signal.aborted) return;
      if (result.factorRequired) {
        await pull.revert();
        setFactor(true);
        return;
      }
      if (result.verificationRequired) {
        await pull.revert();
        setVerificationEmail(fields.email.trim());
        return;
      }
      const exitStart = performance.now();
      audio?.infall?.(680);
      await pull.suckIn();
      if (current.signal.aborted) return;
      performance.measure('nvip:login-exit', { start: exitStart });
      performance.measure('nvip:login-to-navigation', { start });
      navigate(state?.from || '/hub', { replace: true, state: { openGuide: state?.openGuide === true } });
    } catch (reason) {
      if (current.signal.aborted) return;
      clearTimeout(showProgress);
      setSlow(false);
      await pull?.revert();
      audio?.play?.(audioEvents.warning);
      if (register && reason?.status === 409) setRecoveryEmail(fields.email.trim());
      setFormError(factor && reason.status === 401 ? 'Check your password and authenticator code.' : accountError(reason, register));
    } finally {
      clearTimeout(showProgress);
      current.dispose = undefined;
      pending.current = false;
      onRegistering?.(false);
      setSlow(false);
      setBusy(false);
    }
  }

  function selectRole(role) {
    setFormError('');
    setRecoveryEmail('');
    const next = new URLSearchParams(params);
    next.set('role', role);
    setParams(next, { replace: true, preventScrollReset: true, state });
  }

  if (suspended) return (
    <section className="auth-content motion-enter" aria-labelledby="pause-title">
      <header className="auth-heading">
        <p className="auth-kicker">NVIP · Account services</p>
        <h1 id="pause-title">Accounts are paused.</h1>
        <p>Sign-in and registration are unavailable until the database allowance renews on January 1, 2027. Your existing account stays on this site.</p>
      </header>
      <Button to="/catalog" className="auth-submit">Browse the public catalog</Button>
    </section>
  );

  return (
    <section className="auth-content motion-enter" aria-labelledby="auth-title"
      data-destination={register ? rolePresentation[selectedRole].accent : undefined}>
      <header className="auth-heading">
        <p className="auth-kicker">{register ? 'Join NVIP' : 'Welcome back'}</p>
        <h1 id="auth-title">{title}</h1>
        {testSite && <p role="note">Test site only. Use a fictional name, a unique address such as orbit42@example.test and a new test password. Never enter real credentials or private research. Test data may be cleared.</p>}
        <p>{register ? 'Choose how you want to explore the universe.' : 'Your next discovery awaits.'}</p>
      </header>
      <form aria-labelledby="auth-title" onSubmit={submit} noValidate>
        {register && <RoleChoice paused={paused} selectedRole={selectedRole} onChange={selectRole} />}
        <fieldset className="auth-credentials" aria-label="Account credentials" onChange={editCredentials} disabled={busy}>
          {register && <CredentialField id="name" name="name" label="Full name" autoComplete={testSite ? 'off' : 'name'} required maxLength={100} error={fieldErrors.name} />}
          <CredentialField id="email" name="email" label="Email address" type="email" autoComplete={testSite ? 'off' : register ? 'email' : 'username'}
            required maxLength={255} error={fieldErrors.email} defaultValue={!register && typeof state?.signInEmail === 'string'
              ? state.signInEmail : undefined} />
          <CredentialField id="password" name="password" label="Password" type="password" required
            hint={register ? 'Use 12 to 128 characters.' : undefined} autoCapitalize="none" spellCheck={false}
            autoComplete={register || testSite ? 'new-password' : 'current-password'} error={fieldErrors.password} />
          {!register && factor && <CredentialField id="factor" name="code" label="Authenticator or backup code" type="text"
            hint="A single-use backup code turns off two-step sign-in. Set it up again after recovery."
            autoComplete="one-time-code" autoFocus required maxLength={32} />}
          {register && <CredentialField id="confirm-password" name="confirm" label="Confirm password" type="password"
            autoComplete="new-password" autoCapitalize="none" spellCheck={false} required error={fieldErrors.confirm} />}
        </fieldset>
        {formError && <div className="auth-availability">
          <AlertCircle size={18} aria-hidden="true" />
          <div>
            <p role="alert">{formError}</p>
            {showRegistrationRecovery && <p className="auth-recovery">{signInPrompt}</p>}
            {showLoginRecovery && <p className="auth-recovery">{createAccount}</p>}
          </div>
        </div>}
        {verificationEmail && <div className="auth-recovery">
          <p role="status">{capabilities?.verificationMode === 'code' ? 'Check your email for a verification code.' : 'Check your email for a verification link, then sign in.'}</p>
          {capabilities?.verificationMode === 'code' && <Link to="/account/verify" state={{ ...state, verificationEmail }}>Enter verification code</Link>}
        </div>}
        {!register && !verificationEmail && capabilities?.verificationMode === 'code' &&
          <p className="auth-recovery"><Link to="/account/verify" state={state}>Enter verification code</Link></p>}
        {!register && capabilities?.recovery && <p className="auth-recovery"><Link to="/account/recover" state={state}>Forgot password?</Link></p>}
        {slow && createPortal(
          <div className="auth-connecting">
            <p role="status">{register ? 'Creating your account…' : 'Connecting to the database…'}</p>
            <p>Please keep this page open.</p>
            <progress aria-label="Connecting" />
          </div>, document.body,
        )}
        <Button className="auth-submit" type="submit" disabled={busy || (register && paused && selectedRole === 'researcher')}>
          {register ? `Create ${roles[selectedRole].label} account` : 'Sign in'}
        </Button>
      </form>
      {!showRegistrationRecovery && !showLoginRecovery && <p className="auth-switch">
        {register ? signInPrompt : createAccount}
      </p>}
    </section>
  );
}
