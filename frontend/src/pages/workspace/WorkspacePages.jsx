import { useParams } from 'react-router-dom';
import PageShell from '../../components/common/PageShell.jsx';
import { EmptyState } from '../../components/common/primitives.jsx';
export { default as Account } from '../account/AccountPage.jsx';

export function ToolPage({ destination, tool }) {
  const { id } = useParams();
  return (
    <PageShell title={tool.name} description={tool.description} destination={destination}>
      {id && <p className="metadata">Candidate reference <strong>{id}</strong></p>}
      <EmptyState title="Scientific tool unavailable" description="Select an active scientific tool from the workspace navigation to begin." />
    </PageShell>
  );
}
