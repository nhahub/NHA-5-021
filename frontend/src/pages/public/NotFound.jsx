import PageShell from '../../components/common/PageShell.jsx';
import { Button } from '../../components/common/primitives.jsx';
import { useAuth } from '../../hooks/useAuth.js';

export default function NotFound() {
  const { session } = useAuth();
  return (
    <div className="frame auth-page">
      <PageShell title="Page not found" description="This NVIP address does not match an available page.">
        <div className="actions">
          <Button to="/">Go to the landing page</Button>
          {(session) && <Button to="/hub" variant="secondary">Go to Exploration Hub</Button>}
        </div>
      </PageShell>
    </div>
  );
}
