import { useCallback, useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ArrowRight, Lock } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth.js';
import CelestialDialog from '../../components/common/CelestialDialog.jsx';
import { Button } from '../../components/common/primitives.jsx';
import { AccessContext, permissionEvent } from './context.js';
import { canUse, features, permissionForPath } from './policy.js';
import './access.css';

export default function AccessProvider({ children }) {
  const { session } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { pathname } = location;
  const [request, setRequest] = useState(null);
  const role = session?.role;
  const isLocked = (permission) => role === 'explorer' && !canUse(role, permission);

  const showRestriction = useCallback((permission, fallback) => {
    if (role !== 'explorer' || !Object.hasOwn(features, permission)) return;
    setRequest({ permission, fallback, pathname });
  }, [role, pathname]);

  useEffect(() => {
    function denied(event) {
      if (role && Object.hasOwn(features, event.detail)) setRequest({ permission: event.detail, serverDenied: true, pathname });
    }
    window.addEventListener(permissionEvent, denied);
    return () => window.removeEventListener(permissionEvent, denied);
  }, [role, pathname]);

  function dismiss(event) {
    setRequest(null);
    if (!event?.nativeClose && request?.fallback) navigate(request.fallback, { replace: true });
  }

  function startRegistration(event) {
    event.currentTarget.closest('dialog').dataset.departing = 'true';
    setRequest(null);
  }

  const feature = request?.pathname === pathname ? features[request.permission] : null;
  return <AccessContext.Provider value={{ isLocked, showRestriction }}>
    <span id="researcher-only-hint" className="sr-only">Researcher account required. Opens access details.</span>
    {children}
    <CelestialDialog open={Boolean(feature && role && (role === 'explorer' || request.serverDenied))} role="researcher" Icon={Lock}
      eyebrow="Researcher exclusive" title="Go beyond exploration."
      description={feature ? `${feature.name} requires a Researcher account. ${feature.description}` : ''}
      onDismiss={dismiss} closeLabel="Close access details">
      <div className="role-dialog-actions access-dialog-actions">
        <Button className="role-dialog-primary" to="/register?role=researcher" onClick={startRegistration}
          state={{ returnTo: permissionForPath(location.pathname) ? undefined : location }}>
          Create a Researcher account <ArrowRight size={17} aria-hidden="true" />
        </Button>
        <Button className="role-dialog-secondary" variant="secondary" onClick={dismiss}>Continue exploring</Button>
      </div>
    </CelestialDialog>
  </AccessContext.Provider>;
}
