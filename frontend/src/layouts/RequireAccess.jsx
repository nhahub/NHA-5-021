import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth.js';

export default function RequireAccess() {
  const { session, checking } = useAuth();
  const location = useLocation();

  if (session) return <Outlet />;
  if (checking) return <p role="status">Checking session…</p>;
  return <Navigate to="/login" state={{ from: location }} replace />;
}
