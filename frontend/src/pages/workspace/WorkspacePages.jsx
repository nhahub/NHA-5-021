import { useState } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import PageShell from '../../components/common/PageShell.jsx';
import { Button, EmptyState, ScientificNotice } from '../../components/common/primitives.jsx';
import { useAuth } from '../../hooks/useAuth.js';
import SoundSettings from '../../features/audio/SoundSettings.jsx';
import AccessibilitySettings from '../../features/accessibility/AccessibilitySettings.jsx';
import { accountReturnTo } from '../../components/navigation/workspaceRoutes.js';

export function ToolPage({ destination, tool }) {
  const { id } = useParams();
  return (
    <PageShell title={tool.name} description={tool.description} destination={destination}>
      {id && <p className="metadata">Candidate reference <strong>{id}</strong></p>}
      <EmptyState title="Workspace in preparation" description="Scientific data and analysis services will be connected in a later release." />
    </PageShell>
  );
}

export function Account() {
  const { session, signOut } = useAuth();
  const { state } = useLocation();
  const navigate = useNavigate();
  const returnTo = accountReturnTo(state?.returnTo);
  const [error, setError] = useState('');
  async function leaveAccount() {
    try {
      await signOut();
      navigate('/', { replace: true });
    } catch {
      setError('Could not sign out. Please retry.');
    }
  }
  return (
    <PageShell title="Account and Settings" description="Manage your session and choose how NVIP displays information and plays sound on this browser.">
      <div className="actions account-actions">
        <Button to={returnTo} variant="secondary">{returnTo === '/hub' ? 'Back to Exploration Hub' : 'Back to previous page'}</Button>
        {session && <Button variant="tertiary" onClick={leaveAccount}>Sign out</Button>}
      </div>
      <ScientificNotice>
        {session ? `Signed in as ${session.name}.` : null}
      </ScientificNotice>
      {error && <p role="alert">{error}</p>}
      <AccessibilitySettings />
      <SoundSettings />
    </PageShell>
  );
}
