import { magneticCard } from '../../components/common/magneticCard.js';
import { RoleDetails } from '../../components/common/RoleDetails.jsx';
import { useLayoutEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { AlertCircle, Compass, Eye, EyeOff, Telescope } from 'lucide-react';
import { Button } from '../../components/common/primitives.jsx';
import { roles } from '../../context/auth.js';
import { useAuth } from '../../hooks/useAuth.js';
import { ApiError } from '../../services/api.js';

const registrationRejected = 'Could not create your account. Check your details and try again.';

const rolePresentation = {
  explorer: {
    accent: 'exoplanets',
    Icon: Compass,
    description: 'Explore science through interactive learning and accessible explanations.',
  },
  researcher: {
    accent: 'research',
    Icon: Telescope,
    description: 'Investigate in depth with scientific analysis and broader planned literature access.',
  },
};

function RoleChoice({ selectedRole, onChange }) {
  return (
    <fieldset className="auth-role-group">
      <legend>Choose an account type</legend>
      <div className="auth-role-options">
        {Object.entries(roles).map(([key, { label }]) => {
          const { accent, description, Icon } = rolePresentation[key];
          return (
            <div key={key} className="role-choice" data-destination={accent} onPointerMove={magneticCard}><label className="auth-role" data-destination={accent}>
              <input type="radio" name="role" value={key} checked={selectedRole === key}
                aria-labelledby={`role-${key}-label`} aria-describedby={`role-${key}-description`}
                onClick={event => event.currentTarget.closest(".role-choice").querySelector(".role-details-trigger").click()} onChange={() => onChange(key)} />
              <span className="auth-role-label" id={`role-${key}-label`}>
                <Icon size={18} aria-hidden="true" /> {label}
              </span>
              <span className="auth-role-description" id={`role-${key}-description`}>{description}</span>
            </label><RoleDetails role={key} description={description}><button type="button" className="button" onClick={event => {
              onChange(key); event.currentTarget.closest('dialog').close();
            }}>Choose {label}</button></RoleDetails></div>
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

function accountError(reason, register) {
  if (reason instanceof ApiError && reason.status === undefined) return 'Could not connect. Check your internet connection and try again.';
  if (reason?.status === 429) return 'Too many attempts. Try again shortly.';
  if (!register && reason?.status === 401) return 'Incorrect email or password. Please try again.';
  if (register && [400, 401, 409].includes(reason?.status)) return registrationRejected;
  if (reason?.status === 400) return 'Check your email address and password, then try again.';
  return 'The account service is unavailable. Try again shortly.';
}

export default function AuthPage({ register = false }) {
  const [params, setParams] = useSearchParams();
  const { state } = useLocation();
  const navigate = useNavigate();
  const { authenticate } = useAuth();
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState('');
  const [fieldErrors, setFieldErrors] = useState({});
  const focusError = useRef(null);
  const roleKey = params.get('role');
  const selectedRole = Object.hasOwn(roles, roleKey) ? roleKey : 'explorer';
  const title = register ? 'Create your account.' : 'Sign in.';
  const showRegistrationRecovery = register && formError === registrationRejected;
  const signInPrompt = <>Already have an account? <Link to="/login" state={state}>Sign in</Link></>;

  useLayoutEffect(() => {
    focusError.current?.focus();
    focusError.current = null;
  }, [fieldErrors]);

  function editCredentials(event) {
    if (formError) setFormError('');
    if (Object.keys(fieldErrors).length) setFieldErrors(validateCredentials(event.currentTarget.form, register));
  }

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    const errors = validateCredentials(form, register);
    const firstError = Object.keys(errors)[0];
    setFormError('');
    setFieldErrors(errors);
    if (firstError) {
      focusError.current = form.elements.namedItem(firstError);
      return;
    }
    const fields = Object.fromEntries(new FormData(form));
    setBusy(true);
    try {
      await authenticate(register ? 'register' : 'login', register
        ? { name: fields.name, role: selectedRole, email: fields.email, password: fields.password }
        : { email: fields.email, password: fields.password });
      navigate(state?.from || '/hub', { replace: true });
    } catch (reason) {
      setFormError(accountError(reason, register));
    } finally { setBusy(false); }
  }

  function selectRole(role) {
    setFormError('');
    const next = new URLSearchParams(params);
    next.set('role', role);
    setParams(next, { replace: true, preventScrollReset: true, state });
  }

  return (
    <section className="auth-content motion-enter" aria-labelledby="auth-title"
      data-destination={register ? rolePresentation[selectedRole].accent : undefined}>
      <header className="auth-heading">
        <p className="auth-kicker">{register ? 'Join NVIP' : 'Welcome back'}</p>
        <h1 id="auth-title">{title}</h1>
        <p>{register ? 'Choose how you want to explore the universe.' : 'Your next discovery awaits.'}</p>
      </header>
      <form aria-labelledby="auth-title" onSubmit={submit} noValidate>
        {register && <RoleChoice selectedRole={selectedRole} onChange={selectRole} />}
        <fieldset className="auth-credentials" aria-label="Account credentials" onChange={editCredentials} disabled={busy}>
          {register && <CredentialField id="name" name="name" label="Full name" autoComplete="name" required maxLength={100} error={fieldErrors.name} />}
          <CredentialField id="email" name="email" label="Email address" type="email" autoComplete={register ? 'email' : 'username'}
            required maxLength={255} error={fieldErrors.email} />
          <CredentialField id="password" name="password" label="Password" type="password" required
            hint={register ? 'Use 12 to 128 characters.' : undefined} autoCapitalize="none" spellCheck={false}
            autoComplete={register ? 'new-password' : 'current-password'} error={fieldErrors.password} />
          {register && <CredentialField id="confirm-password" name="confirm" label="Confirm password" type="password"
            autoComplete="new-password" autoCapitalize="none" spellCheck={false} required error={fieldErrors.confirm} />}
        </fieldset>
        {formError && <div className="auth-availability">
          <AlertCircle size={18} aria-hidden="true" />
          <div>
            <p role="alert">{formError}</p>
            {showRegistrationRecovery && <p className="auth-recovery">{signInPrompt}</p>}
          </div>
        </div>}
        <Button className="auth-submit" type="submit" disabled={busy}>
          {register ? `Create ${roles[selectedRole].label} account` : 'Sign in'}
        </Button>
      </form>
      {!showRegistrationRecovery && <p className="auth-switch">
        {register ? signInPrompt : <>New to NVIP? <Link to="/register" state={state}>Create an account</Link></>}
      </p>}
    </section>
  );
}
