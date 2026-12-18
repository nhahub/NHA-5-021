import { scrollSection, scrollToHeader } from './hooks/scrollSection.js';
import { lazy, Suspense, useEffect, useLayoutEffect, useRef } from 'react';
import { createBrowserRouter, createRoutesFromElements, matchPath, Navigate, Outlet, Route, RouterProvider, useLocation, useNavigationType } from 'react-router-dom';
import AuthProvider from './context/AuthProvider.jsx';
import { useAuth } from './hooks/useAuth.js';
import AudioProvider from './features/audio/AudioProvider.jsx';
import AccessibilityProvider from './features/accessibility/AccessibilityProvider.jsx';
import { destinations } from './destinations.js';
import { ExplorationLayout, MethodologyLayout, PublicLayout, WorkspaceLayout } from './layouts/Layouts.jsx';
import RequireAccess from './layouts/RequireAccess.jsx';
import AccessProvider from './features/access/AccessProvider.jsx';
import RequirePermission from './layouts/RequirePermission.jsx';
import { permissionForPath } from './features/access/policy.js';
import GuideLauncher from './features/guide/GuideLauncher.jsx';

import { LoadingState } from './components/common/primitives.jsx';
import RouteTransition from './components/navigation/RouteTransition.jsx';
import SpaceChrome from './features/ambient/SpaceChrome.jsx';

const RecoveryPage = lazy(() => import('./pages/account/RecoveryPage.jsx'));
const VerificationPage = lazy(() => import('./pages/account/VerificationPage.jsx'));
const loadAuthEntry = () => import('./pages/account/AuthEntry.jsx');
const AuthLayout = lazy(() => loadAuthEntry().then((m) => ({ default: m.AuthLayout })));
const AuthPage = lazy(() => loadAuthEntry().then((m) => ({ default: m.AuthPage })));
const RegistrationEntry = lazy(() => loadAuthEntry().then((m) => ({ default: m.RegistrationEntry })));
const Landing = lazy(() => import('./pages/public/Landing.jsx'));
const NotFound = lazy(() => import('./pages/public/NotFound.jsx'));

function RoutePending(props) {
  return <div data-route-pending><LoadingState {...props} /></div>;
}

function StudentEntry() {
  const { session } = useAuth();
  const { search } = useLocation();
  if (session.role === 'researcher') return <Navigate replace to={{ pathname: '/research/assistant', search }} />;
  return <Suspense fallback={<RoutePending />}><StudentChatbot /></Suspense>;
}

function workspaceAccess(path, element) {
  const permission = permissionForPath(path);
  return permission ? <RequirePermission permission={permission}>{element}</RequirePermission> : element;
}

const LightCurveLab = lazy(() => import('./pages/exoplanets/lightCurves/LightCurveLab.jsx'));
const CandidateObservatory = lazy(() => import('./pages/exoplanets/CandidateObservatory.jsx'));
const ExoplanetCatalog = lazy(() => import('./pages/exoplanets/ExoplanetCatalog.jsx'));
const Hub = lazy(() => import('./pages/exploration/Hub.jsx'));
const PreferencesPage = lazy(() => import('./features/accessibility/PreferencesPage.jsx'));
const Account = lazy(() => import('./pages/account/AccountPage.jsx'));
const ToolPage = lazy(() => import('./pages/workspace/WorkspacePages.jsx').then(({ ToolPage }) => ({ default: ToolPage })));

const AIAnalysisLab = lazy(() => import('./pages/exoplanets/aiLab/AIAnalysisLab.jsx'));

const SatelliteGallery = lazy(() => import('./pages/earth/SatelliteGallery.jsx'));
const ChangeDetectionLab = lazy(() => import('./pages/earth/ChangeDetectionLab.jsx'));

const ResearchDiscovery = lazy(() => import('./pages/research/ResearchDiscovery.jsx'));
const StudentChatbot = lazy(() => import('./pages/research/student/StudentChatbot.jsx'));
const ResearchWorkspaces = lazy(() => import('./pages/research/ResearchWorkspaces.jsx'));
const AskNvip = lazy(() => import('./pages/research/assistant/AskNvip.jsx'));
const ScientificLiterature = lazy(() => import('./pages/research/literature/ScientificLiterature.jsx'));
const ScientificAnalytics = lazy(() => import('./pages/analytics/ScientificAnalytics.jsx'));
const DashboardBuilder = lazy(() => import('./pages/analytics/DashboardBuilder.jsx'));
const Methodology = lazy(() => import('./pages/exploration/ExplorationPages.jsx'));
const pageTitles = [
  ['/catalog', 'Public Exoplanet Catalog'], ['/', 'NASA Visual Intelligence Platform'], ['/accessibility', 'Accessibility and sound'],
  ['/login', 'Sign in'], ['/register', 'Create an account'], ['/account/recover', 'Reset password'], ['/account/verify', 'Verify email'], ['/hub', 'Exploration Hub'],
  ['/methodology', 'Behind the Science'], ['/account', 'Account and Settings'],
  ...destinations.flatMap(({ path, name, tools }) => [[path, name], ...tools.map((tool) => [path + '/' + tool.path, tool.name])]),
];

const searchOrigin = 'https://ai-in-space.azurewebsites.net';
const siteInfo = {
  '@context': 'https://schema.org',
  '@type': 'WebSite',
  name: 'NVIP',
  alternateName: 'NASA Visual Intelligence Platform',
  url: searchOrigin + '/',
};

function SearchMetadata({ pathname }) {
  if (pathname !== '/' && pathname !== '/methodology') return null;
  return <>
    <link rel="canonical" href={searchOrigin + pathname} />
    {pathname === '/' && <script type="application/ld+json">{JSON.stringify(siteInfo)}</script>}
  </>;
}

const defaultDescription = document.querySelector('meta[name="description"]')?.content;

function AppFrame() {
  const { pathname, hash, key } = useLocation();
  const navigationType = useNavigationType();
  useEffect(() => {
    function followAnchor(event) {
      if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      const link = event.target.closest?.('a[href^="#"]');
      if (!link || link.target || link.hasAttribute('download')) return;
      const target = document.getElementById(link.hash.slice(1));
      if (!target) return;
      event.preventDefault();
      if (target.tabIndex < 0 && !target.hasAttribute('tabindex')) target.tabIndex = -1;
      if (window.location.hash !== link.hash) window.history.pushState(window.history.state, '', link.hash);
      scrollSection(target);
    }
    document.addEventListener('click', followAnchor);
    return () => document.removeEventListener('click', followAnchor);
  }, []);
  const previousRoute = useRef({ pathname, key });

  useEffect(() => {
    const title = pageTitles.find(([pattern]) => matchPath(pattern, pathname))?.[1] ?? 'Page not found';
    document.title = pathname === '/' ? 'NVIP | Space Website for Students and Researchers' : title + ' | NVIP';
    const description = document.querySelector('meta[name="description"]');
    if (description && defaultDescription) {
      description.content = pathname === '/methodology'
        ? 'See how NVIP processes Kepler and TESS observations, compares satellite imagery and evaluates AI models for scientific research.'
        : defaultDescription;
    }
  }, [pathname]);

  useLayoutEffect(() => {
    const changedPage = previousRoute.current.pathname !== pathname;
    const selectedHome = pathname === '/' && previousRoute.current.key !== key;
    if (!hash && (changedPage || selectedHome)) {
      if (navigationType !== 'POP') {
        if (changedPage) window.scrollTo({ top: 0, behavior: 'instant' });
        else scrollToHeader();
      }
      document.getElementById('main-content')?.focus({ preventScroll: true });
    }
    previousRoute.current = { pathname, key };
  }, [pathname, hash, key, navigationType]);

  return (
    <RouteTransition>
      {document.documentElement.dataset.nvipSite === 'test'
        ? <aside className="test-site-badge">NVIP · Test site · Fictional data only</aside>
        : <SearchMetadata pathname={pathname} />}
      <SpaceChrome />
      <AccessProvider><Outlet /><GuideLauncher /></AccessProvider>
    </RouteTransition>
  );
}

const router = createBrowserRouter(createRoutesFromElements(
    <Route element={<AccessibilityProvider><AudioProvider><AuthProvider><AppFrame /></AuthProvider></AudioProvider></AccessibilityProvider>}>
      <Route element={<PublicLayout />}>
        <Route index element={<Suspense fallback={<RoutePending />}><Landing /></Suspense>} />
        <Route path="catalog" element={<Suspense fallback={<RoutePending />}><ExoplanetCatalog snapshot /></Suspense>} />
        <Route path="accessibility" element={<Suspense fallback={<RoutePending />}><PreferencesPage /></Suspense>} />
        <Route path="*" element={<Suspense fallback={<RoutePending />}><NotFound /></Suspense>} />
      </Route>
      <Route element={<MethodologyLayout />}>
        <Route path="methodology" element={<Suspense fallback={<RoutePending />}><Methodology /></Suspense>} />
      </Route>
      <Route element={<Suspense fallback={<RoutePending />}><AuthLayout /></Suspense>}>
        <Route path="login" element={<Suspense fallback={<RoutePending />}><AuthPage key="login" /></Suspense>} />
        <Route path="register" element={<Suspense fallback={<RoutePending />}><RegistrationEntry /></Suspense>} />
        <Route path="account/recover" element={<Suspense fallback={<RoutePending />}><RecoveryPage /></Suspense>} />
        <Route path="account/verify" element={<Suspense fallback={<RoutePending />}><VerificationPage /></Suspense>} />
      </Route>
      <Route element={<RequireAccess />}>
        <Route element={<ExplorationLayout />}>
          <Route path="hub" element={<Suspense fallback={<RoutePending />}><Hub /></Suspense>} />
        </Route>
        <Route element={<WorkspaceLayout />}>
          <Route path="exoplanets" element={<Navigate to="/exoplanets/catalog" replace />} />
          <Route path="earth" element={<Navigate to="/earth/gallery" replace />} />
          <Route path="research" element={<Suspense fallback={<RoutePending />}><ResearchDiscovery /></Suspense>} />
          <Route path="analytics" element={workspaceAccess('/analytics', <Navigate to="/analytics/scientific" replace />)} />
          <Route path="analytics/*" element={workspaceAccess('/analytics', <Suspense fallback={<RoutePending />}><NotFound /></Suspense>)} />
          {destinations.flatMap((destination) => (destination.tools ?? []).map((tool) => {
            const path = `${destination.path}/${tool.path}`;
            if (path === '/exoplanets/catalog') return <Route key={path} path={path} element={<Suspense fallback={<RoutePending />}><ExoplanetCatalog /></Suspense>} />;
            if (path === '/exoplanets/catalog/:id') return <Route key={path} path={path} element={<Suspense fallback={<RoutePending />}><CandidateObservatory /></Suspense>} />;
            if (path === '/exoplanets/light-curves') {
              return <Route key={path} path={path} element={workspaceAccess(path,
                <Suspense fallback={<RoutePending message="Loading Light Curve Lab…" />}><LightCurveLab /></Suspense>
              )} />;
            }
            if (path === '/exoplanets/ai-lab') {
              return <Route key={path} path={path} element={
                <Suspense fallback={<RoutePending message="Loading AI Analysis Lab…" />}><AIAnalysisLab /></Suspense>
              } />;
            }
            if (path === '/earth/gallery') return <Route key={path} path={path} element={<Suspense fallback={<RoutePending />}><SatelliteGallery /></Suspense>} />;
            if (path === '/earth/change-detection') return <Route key={path} path={path} element={<Suspense fallback={<RoutePending />}><ChangeDetectionLab /></Suspense>} />;
            if (path === '/research/student') return <Route key={path} path={path} element={<StudentEntry />} />;
            if (path === '/research/assistant') return <Route key={path} path={path} element={<Suspense fallback={<RoutePending />}><AskNvip /></Suspense>} />;
            if (path === '/research/workspaces') return <Route key={path} path={path} element={workspaceAccess(path, <Suspense fallback={<RoutePending />}><ResearchWorkspaces /></Suspense>)} />;
            if (path === '/research/literature') return <Route key={path} path={path} element={<Suspense fallback={<RoutePending />}><ScientificLiterature /></Suspense>} />;
            if (path === '/analytics/scientific') return <Route key={path} path={path} element={workspaceAccess(path, <Suspense fallback={<RoutePending />}><ScientificAnalytics /></Suspense>)} />;
            if (path === '/analytics/builder') return <Route key={path} path={path} element={workspaceAccess(path, <Suspense key={path} fallback={<RoutePending />}><DashboardBuilder /></Suspense>)} />;
            return <Route key={path} path={path} element={workspaceAccess(path, <Suspense fallback={<RoutePending />}><ToolPage destination={destination} tool={tool} /></Suspense>)} />;
          }))}
          <Route path="account" element={<Suspense fallback={<RoutePending />}><Account /></Suspense>} />
        </Route>
      </Route>
    </Route>
));

export default function App() {
  return <RouterProvider router={router} />;
}
