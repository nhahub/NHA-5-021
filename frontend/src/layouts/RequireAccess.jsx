import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth.js';

export default function RequireAccess() {
  const { session, preview } = useAuth();
  const location = useLocation();

  if (session || preview) return <Outlet />;
  return <Navigate to="/login" state={{ from: location }} replace />;
}
