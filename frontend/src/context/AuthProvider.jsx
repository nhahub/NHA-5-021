import { useEffect, useRef, useState } from 'react';
import { AuthContext, roles } from './auth.js';
import { apiFetch } from '../services/api.js';
import { submitWorkspace } from '../services/workspace.js';

function verifiedUser(user) {
  return user && typeof user.role === 'string' && Object.hasOwn(roles, user.role) ? user : null;
}

export default function AuthProvider({ children }) {
  const [session, setSession] = useState(null);
  const [checking, setChecking] = useState(true);
  const restore = useRef(null);
  const [capabilities, setCapabilities] = useState(null);
  useEffect(() => {
    const controller = new AbortController();
    apiFetch('/pilot/capabilities', { signal: AbortSignal.any([controller.signal, AbortSignal.timeout(8000)]) })
      .then(data => {
        if (!controller.signal.aborted) setCapabilities({
          recovery: data?.recovery === true, paperFeed: data?.paper_feed === true,
          verificationMode: ['link', 'code'].includes(data?.verification_mode) ? data.verification_mode : null,
        });
      })
      .catch(() => { if (!controller.signal.aborted) setCapabilities({ recovery: false, paperFeed: false }); });
    return () => controller.abort();
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    restore.current = controller;
    apiFetch('/web/auth/me', { signal: AbortSignal.any([controller.signal, AbortSignal.timeout(12000)]) })
      .then(({ user }) => { if (!controller.signal.aborted) setSession(verifiedUser(user)); })
      .catch(() => {})
      .finally(() => { if (!controller.signal.aborted) setChecking(false); });
    return () => controller.abort();
  }, []);
  async function authenticate(action, fields) {
    const endpoint = '/web/auth/' + action;
    const started = performance.now();
    let result;
    try {
      result = await submitWorkspace(endpoint, fields);
    } catch (error) {
      // The server sends this code only before it reads or changes any account state.
      if (action !== 'login' || error?.status !== 503 || error.payload?.code !== 'login_not_started' || performance.now() - started > 13000) throw error;
      await new Promise(resolve => setTimeout(resolve, 1000));
      result = await submitWorkspace(endpoint, fields);
    }
    performance.measure('nvip:account-request', { start: started });
    const { user, verification_required } = result;
    if (verification_required === true && user === null) return { verificationRequired: true };
    if (!verifiedUser(user)) throw new Error('The account service returned an invalid session.');
    restore.current?.abort();
    setChecking(false);
    setSession(user);
    return { user };
  }
  function clearSession() {
    restore.current?.abort();
    setChecking(false);
    setSession(null);
  }
  async function signOut() {
    await submitWorkspace('/web/auth/logout', {});
    clearSession();
  }
  function updateSessionUser(user) {
    setSession((current) => current && verifiedUser(user) && user.role === current.role ? user : current);
  }
  return (
    <AuthContext.Provider value={{ session, checking, capabilities, authenticate, signOut, clearSession, updateSessionUser }}>
      {children}
    </AuthContext.Provider>
  );
}
