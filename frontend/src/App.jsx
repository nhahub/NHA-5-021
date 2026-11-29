import { lazy, Suspense, useEffect } from 'react';
import { Route, Routes, useLocation } from 'react-router-dom';
import { destinations } from './destinations.js';
import { ExplorationLayout, PublicLayout, WorkspaceLayout } from './layouts/Layouts.jsx';
import AuthLayout from './layouts/AuthLayout.jsx';
import RequireAccess from './layouts/RequireAccess.jsx';
import AuthPage from './pages/account/AuthPage.jsx';
import { Discovery, Methodology } from './pages/exploration/ExplorationPages.jsx';
import CandidateObservatory from './pages/exoplanets/CandidateObservatory.jsx';
import ExoplanetCatalog from './pages/exoplanets/ExoplanetCatalog.jsx';
import ExoplanetDiscovery from './pages/exoplanets/ExoplanetDiscovery.jsx';
import './pages/exoplanets/exoplanets.css';
import Hub from './pages/exploration/Hub.jsx';
import Landing from './pages/public/Landing.jsx';
import NotFound from './pages/public/NotFound.jsx';
import { Account, ToolPage } from './pages/workspace/WorkspacePages.jsx';

import { LoadingState } from './components/common/primitives.jsx';

const LightCurveLab = lazy(() => import('./pages/exoplanets/lightCurves/LightCurveLab.jsx'));

const AIAnalysisLab = lazy(() => import('./pages/exoplanets/aiLab/AIAnalysisLab.jsx'));

const EarthDiscovery = lazy(() => import('./pages/earth/EarthDiscovery.jsx'));
const SatelliteGallery = lazy(() => import('./pages/earth/SatelliteGallery.jsx'));
const ChangeDetectionLab = lazy(() => import('./pages/earth/ChangeDetectionLab.jsx'));

const ResearchDiscovery = lazy(() => import('./pages/research/ResearchDiscovery.jsx'));
const AskNvip = lazy(() => import('./pages/research/assistant/AskNvip.jsx'));
const ScientificLiterature = lazy(() => import('./pages/research/literature/ScientificLiterature.jsx'));

export default function App() {
  const { pathname, hash } = useLocation();

  useEffect(() => {
    if (!hash) {
      window.scrollTo(0, 0);
      document.getElementById('main-content')?.focus({ preventScroll: true });
    }
  }, [pathname, hash]);

  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route index element={<Landing />} />
        <Route path="methodology" element={<Methodology />} />
        <Route path="*" element={<NotFound />} />
      </Route>
      <Route element={<AuthLayout />}>
        <Route path="login" element={<AuthPage />} />
        <Route path="register" element={<AuthPage register />} />
      </Route>
      <Route element={<RequireAccess />}>
        <Route element={<ExplorationLayout />}>
          <Route path="hub" element={<Hub />} />
          {destinations.filter(({ key }) => key === 'analytics').map((destination) => (
            <Route key={destination.key} path={destination.path} element={<Discovery destination={destination} />} />
          ))}
        </Route>
        <Route element={<WorkspaceLayout />}>
          <Route path="exoplanets" element={<ExoplanetDiscovery />} />
          <Route path="earth" element={<Suspense fallback={<LoadingState />}><EarthDiscovery /></Suspense>} />
          <Route path="research" element={<Suspense fallback={<LoadingState />}><ResearchDiscovery /></Suspense>} />
          {destinations.flatMap((destination) => (destination.tools ?? []).map((tool) => {
            const path = `${destination.path}/${tool.path}`;
            if (path === '/exoplanets/catalog') return <Route key={path} path={path} element={<ExoplanetCatalog />} />;
            if (path === '/exoplanets/catalog/:id') return <Route key={path} path={path} element={<CandidateObservatory />} />;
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
            if (path === '/research/literature') return <Route key={path} path={path} element={<Suspense fallback={<LoadingState />}><ScientificLiterature /></Suspense>} />;
            return <Route key={path} path={path} element={<ToolPage destination={destination} tool={tool} />} />;
          }))}
          <Route path="account" element={<Account />} />
        </Route>
      </Route>
    </Routes>
  );
}
