import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { Button } from '../components/common/primitives.jsx';
import Footer from '../components/navigation/Footer.jsx';
import PublicNavbar from '../components/navigation/PublicNavbar.jsx';
import WorkspaceSidebar from '../components/navigation/WorkspaceSidebar.jsx';
import { roles } from '../context/auth.js';
import { useAuth } from '../hooks/useAuth.js';

function SkipLink() {
  return <a className="skip-link" href="#main-content">Skip to content</a>;
}

function PreviewBanner() {
  const { preview, endPreview } = useAuth();
  const navigate = useNavigate();
  if (!preview) return null;
  return (
    <aside className="preview-banner" aria-label="Preview mode">
      <span>Preview · {roles[preview.role].label}</span>
      <Button variant="secondary" onClick={() => { endPreview(); navigate('/login'); }}>Exit preview</Button>
    </aside>
  );
}

export function PublicLayout() {
  const landing = useLocation().pathname === '/';
  return (
    <div className={landing ? 'site-layout landing-layout' : 'site-layout'}>
      <SkipLink />
      <PublicNavbar landing={landing} />
      <main id="main-content" tabIndex={-1}><Outlet /></main>
      <Footer landing={landing} />
    </div>
  );
}

export function ExplorationLayout() {
  const hub = useLocation().pathname.replace(/\/+$/, '') === '/hub';
  const { session } = useAuth();
  return (
    <div className="site-layout">
      <SkipLink />
      <PublicNavbar exploration hub={hub} roleLabel={hub ? roles[session?.role]?.label : undefined} />
      <PreviewBanner />
      <main id="main-content" tabIndex={-1}><Outlet /></main>
      <Footer />
    </div>
  );
}

export function WorkspaceLayout() {
  return (
    <div className="workspace-layout">
      <SkipLink />
      <WorkspaceSidebar />
      <div className="workspace-content">
        <div className="workspace-bar"><Link to="/hub">Exploration Hub</Link></div>
        <PreviewBanner />
        <main id="main-content" tabIndex={-1} className="workspace-main"><Outlet /></main>
      </div>
    </div>
  );
}
