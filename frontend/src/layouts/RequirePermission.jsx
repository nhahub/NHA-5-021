import { useLayoutEffect } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth.js';
import { useAccess } from '../features/access/context.js';
import { canUse, features } from '../features/access/policy.js';

export default function RequirePermission({ permission, children }) {
  const { session } = useAuth();
  const { showRestriction } = useAccess();
  const allowed = canUse(session?.role, permission);

  useLayoutEffect(() => {
    if (!allowed) showRestriction(permission, '/hub');
  }, [allowed, permission, showRestriction]);

  if (allowed) return children;
  return <section className="card">
    <h1>{features[permission].name}</h1>
    <p>A Researcher account is required.</p>
    <Link to="/hub" replace>Return to Exploration Hub</Link>
  </section>;
}
