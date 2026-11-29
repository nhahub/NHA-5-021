import { useParams } from 'react-router-dom';
import PageShell from '../../components/common/PageShell.jsx';
import { Button, EmptyState, ScientificNotice } from '../../components/common/primitives.jsx';
import { roles } from '../../context/auth.js';
import { useAuth } from '../../hooks/useAuth.js';

export function ToolPage({ destination, tool }) {
  const { id } = useParams();
  return (
    <PageShell title={tool.name} description={tool.description} destination={destination}>
      {id && <p className="metadata">Candidate reference <strong>{id}</strong></p>}
      <EmptyState title="Workspace in preparation" description="Scientific data and analysis services will be connected in a later release.">
        {tool.path === 'catalog' && (
          <Button to="preview-candidate" variant="secondary">Open candidate page shell</Button>
        )}
      </EmptyState>
    </PageShell>
  );
}

export function Account() {
  const { preview } = useAuth();
  return (
    <PageShell title="Account and Settings" description="Manage your NVIP account and preferences when account services become available.">
      <ScientificNotice>
        {preview ? `You are viewing the ${roles[preview.role].label} preview.` : 'Account services are pending integration.'}
      </ScientificNotice>
    </PageShell>
  );
}
