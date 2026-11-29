import { useAuth } from '../../hooks/useAuth.js';

export function useResearcherPresentation() {
  const { session, preview } = useAuth();
  return (session?.role ?? preview?.role) === 'researcher';
}
