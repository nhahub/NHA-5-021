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
    const { user } = await submitWorkspace('/web/auth/' + action, fields);
    if (!verifiedUser(user)) throw new Error('The account service returned an invalid session.');
    restore.current?.abort();
    setChecking(false);
    setSession(user);
    return user;
  }
  async function signOut() {
    await submitWorkspace('/web/auth/logout', {});
    restore.current?.abort();
    setChecking(false);
    setSession(null);
  }
  function updateSessionUser(user) {
    setSession((current) => current && verifiedUser(user) && user.role === current.role ? user : current);
  }
  return (
    <AuthContext.Provider value={{ session, checking, authenticate, signOut, updateSessionUser }}>
      {children}
    </AuthContext.Provider>
  );
}
