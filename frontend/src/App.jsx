import { scrollSection } from './hooks/scrollSection.js';
import { lazy, Suspense, useEffect, useLayoutEffect, useRef } from 'react';
import { createBrowserRouter, createRoutesFromElements, matchPath, Outlet, Route, RouterProvider, useLocation, useNavigationType } from 'react-router-dom';
import AuthProvider from './context/AuthProvider.jsx';
import AudioProvider from './features/audio/AudioProvider.jsx';
import AccessibilityProvider from './features/accessibility/AccessibilityProvider.jsx';
import { destinations } from './destinations.js';
import { ExplorationLayout, MethodologyLayout, PublicLayout, WorkspaceLayout } from './layouts/Layouts.jsx';
import AuthLayout from './layouts/AuthLayout.jsx';
import RequireAccess from './layouts/RequireAccess.jsx';
import AuthPage from './pages/account/AuthPage.jsx';
import './pages/exoplanets/exoplanets.css';
import Landing from './pages/public/Landing.jsx';
import NotFound from './pages/public/NotFound.jsx';

import { LoadingState } from './components/common/primitives.jsx';

const LightCurveLab = lazy(() => import('./pages/exoplanets/lightCurves/LightCurveLab.jsx'));
const CandidateObservatory = lazy(() => import('./pages/exoplanets/CandidateObservatory.jsx'));
const ExoplanetCatalog = lazy(() => import('./pages/exoplanets/ExoplanetCatalog.jsx'));
const ExoplanetDiscovery = lazy(() => import('./pages/exoplanets/ExoplanetDiscovery.jsx'));
const Hub = lazy(() => import('./pages/exploration/Hub.jsx'));
const PreferencesPage = lazy(() => import('./features/accessibility/PreferencesPage.jsx'));
const Account = lazy(() => import('./pages/workspace/WorkspacePages.jsx').then(({ Account }) => ({ default: Account })));
const ToolPage = lazy(() => import('./pages/workspace/WorkspacePages.jsx').then(({ ToolPage }) => ({ default: ToolPage })));

const AIAnalysisLab = lazy(() => import('./pages/exoplanets/aiLab/AIAnalysisLab.jsx'));

const EarthDiscovery = lazy(() => import('./pages/earth/EarthDiscovery.jsx'));
const SatelliteGallery = lazy(() => import('./pages/earth/SatelliteGallery.jsx'));
const ChangeDetectionLab = lazy(() => import('./pages/earth/ChangeDetectionLab.jsx'));

const ResearchDiscovery = lazy(() => import('./pages/research/ResearchDiscovery.jsx'));
const ResearchWorkspaces = lazy(() => import('./pages/research/ResearchWorkspaces.jsx'));
const AskNvip = lazy(() => import('./pages/research/assistant/AskNvip.jsx'));
const ScientificLiterature = lazy(() => import('./pages/research/literature/ScientificLiterature.jsx'));
const AnalyticsDiscovery = lazy(() => import('./pages/analytics/AnalyticsDiscovery.jsx'));
const ScientificAnalytics = lazy(() => import('./pages/analytics/ScientificAnalytics.jsx'));
const DashboardBuilder = lazy(() => import('./pages/analytics/DashboardBuilder.jsx'));
const Methodology = lazy(() => import('./pages/exploration/ExplorationPages.jsx'));
const pageTitles = [
  ['/', 'NASA Visual Intelligence Platform'], ['/accessibility', 'Accessibility and sound'],
  ['/login', 'Sign in'], ['/register', 'Create an account'], ['/hub', 'Exploration Hub'],
  ['/methodology', 'Behind the Science'], ['/account', 'Account and Settings'],
  ...destinations.flatMap(({ path, name, tools }) => [[path, name], ...tools.map((tool) => [path + '/' + tool.path, tool.name])]),
];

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
    document.title = title + ' | NVIP';
  }, [pathname]);

  useLayoutEffect(() => {
    const changedPage = previousRoute.current.pathname !== pathname;
    const selectedHome = pathname === '/' && previousRoute.current.key !== key;
    if (!hash && (changedPage || selectedHome)) {
      if (navigationType !== 'POP') window.scrollTo({ top: 0, behavior: 'instant' });
      document.getElementById('main-content')?.focus({ preventScroll: true });
    }
    previousRoute.current = { pathname, key };
  }, [pathname, hash, key, navigationType]);

  return <Outlet />;
}

const router = createBrowserRouter(createRoutesFromElements(
    <Route element={<AccessibilityProvider><AudioProvider><AuthProvider><AppFrame /></AuthProvider></AudioProvider></AccessibilityProvider>}>
      <Route element={<PublicLayout />}>
        <Route index element={<Landing />} />
        <Route path="accessibility" element={<Suspense fallback={<LoadingState />}><PreferencesPage /></Suspense>} />
        <Route path="*" element={<NotFound />} />
      </Route>
      <Route element={<MethodologyLayout />}>
        <Route path="methodology" element={<Suspense fallback={<LoadingState />}><Methodology /></Suspense>} />
      </Route>
      <Route element={<AuthLayout />}>
        <Route path="login" element={<AuthPage key="login" />} />
        <Route path="register" element={<AuthPage key="register" register />} />
      </Route>
      <Route element={<RequireAccess />}>
        <Route element={<ExplorationLayout />}>
          <Route path="hub" element={<Suspense fallback={<LoadingState />}><Hub /></Suspense>} />
        </Route>
        <Route element={<WorkspaceLayout />}>
          <Route path="exoplanets" element={<Suspense fallback={<LoadingState />}><ExoplanetDiscovery /></Suspense>} />
          <Route path="earth" element={<Suspense fallback={<LoadingState />}><EarthDiscovery /></Suspense>} />
          <Route path="research" element={<Suspense fallback={<LoadingState />}><ResearchDiscovery /></Suspense>} />
          <Route path="analytics" element={<Suspense fallback={<LoadingState />}><AnalyticsDiscovery /></Suspense>} />
          {destinations.flatMap((destination) => (destination.tools ?? []).map((tool) => {
            const path = `${destination.path}/${tool.path}`;
            if (path === '/exoplanets/catalog') return <Route key={path} path={path} element={<Suspense fallback={<LoadingState />}><ExoplanetCatalog /></Suspense>} />;
            if (path === '/exoplanets/catalog/:id') return <Route key={path} path={path} element={<Suspense fallback={<LoadingState />}><CandidateObservatory /></Suspense>} />;
            if (path === '/exoplanets/light-curves') {
              return <Route key={path} path={path} element={
                <Suspense fallback={<LoadingState message="Loading Light Curve Lab…" />}><LightCurveLab /></Suspense>
              } />;
            }
            if (path === '/exoplanets/ai-lab') {
              return <Route key={path} path={path} element={
                <Suspense fallback={<LoadingState message="Loading AI Analysis Lab…" />}><AIAnalysisLab /></Suspense>
              } />;
            }
            if (path === '/earth/gallery') return <Route key={path} path={path} element={<Suspense fallback={<LoadingState />}><SatelliteGallery /></Suspense>} />;
            if (path === '/earth/change-detection') return <Route key={path} path={path} element={<Suspense fallback={<LoadingState />}><ChangeDetectionLab /></Suspense>} />;
            if (path === '/research/assistant') return <Route key={path} path={path} element={<Suspense fallback={<LoadingState />}><AskNvip /></Suspense>} />;
            if (path === '/research/workspaces') return <Route key={path} path={path} element={<Suspense fallback={<LoadingState />}><ResearchWorkspaces /></Suspense>} />;
            if (path === '/research/literature') return <Route key={path} path={path} element={<Suspense fallback={<LoadingState />}><ScientificLiterature /></Suspense>} />;
            if (path === '/analytics/scientific') return <Route key={path} path={path} element={<Suspense fallback={<LoadingState />}><ScientificAnalytics /></Suspense>} />;
            if (path === '/analytics/builder') return <Route key={path} path={path} element={<Suspense key={path} fallback={<LoadingState />}><DashboardBuilder /></Suspense>} />;
            return <Route key={path} path={path} element={<Suspense fallback={<LoadingState />}><ToolPage destination={destination} tool={tool} /></Suspense>} />;
          }))}
          <Route path="account" element={<Suspense fallback={<LoadingState />}><Account /></Suspense>} />
        </Route>
      </Route>
    </Route>
));

export default function App() {
  return <RouterProvider router={router} />;
}
