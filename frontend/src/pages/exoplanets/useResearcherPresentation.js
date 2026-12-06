import { useAuth } from '../../hooks/useAuth.js';

export function useResearcherPresentation() {
  const { session } = useAuth();
  return (session?.role) === 'researcher';
}
