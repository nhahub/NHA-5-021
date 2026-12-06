import { Outlet, useLocation } from 'react-router-dom';
import Footer from '../components/navigation/Footer.jsx';
import PublicNavbar from '../components/navigation/PublicNavbar.jsx';
import WorkspaceNavigation, { WorkspaceBreadcrumbs } from '../components/navigation/WorkspaceNavigation.jsx';
import { workspaceForPath } from '../components/navigation/workspaceRoutes.js';
import WorkspaceAccessibility from '../features/accessibility/WorkspaceAccessibility.jsx';
import { useAuth } from '../hooks/useAuth.js';

function SkipLink() {
  return <a className="skip-link" href="#main-content">Skip to content</a>;
}

export function PublicLayout() {
  return <PublicFrame><Outlet /></PublicFrame>;
}

function PublicFrame({ children }) {
  const landing = useLocation().pathname === '/';
  return (
    <div className={landing ? 'site-layout landing-layout' : 'site-layout'}>
      <SkipLink />
      <PublicNavbar landing={landing} />
      <main id="main-content" tabIndex={-1}>{children}</main>
      <Footer landing={landing} />
    </div>
  );
}

export function ExplorationLayout() {
  return (
    <div className="site-layout">
      <SkipLink />
      <PublicNavbar />
      <main id="main-content" tabIndex={-1}><Outlet /></main>
      <Footer />
    </div>
  );
}

export function WorkspaceLayout() {
  return <WorkspaceFrame><Outlet /></WorkspaceFrame>;
}

export function MethodologyLayout() {
  const { session } = useAuth();
  const Frame = session ? WorkspaceFrame : PublicFrame;
  return <Frame><Outlet /></Frame>;
}

function WorkspaceFrame({ children }) {
  const { pathname } = useLocation();
  const workspace = workspaceForPath(pathname);
  return (
    <><SkipLink /><PublicNavbar /><div className={`workspace-full${workspace ? ' workspace-layout' : ''}`}>
      {workspace && <WorkspaceNavigation workspace={workspace} />}
      <div className="workspace-content">
        {pathname.replace(/\/$/, '') !== '/account' && <div className="workspace-bar"><WorkspaceAccessibility key={pathname} /></div>}
        <main id="main-content" tabIndex={-1} className="workspace-main"><WorkspaceBreadcrumbs />{children}</main>
      </div>
    </div></>
  );
}
