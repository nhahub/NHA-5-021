import { lazy, Suspense, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import WorkspaceBanner from '../../../components/common/WorkspaceBanner.jsx';
import { Button, ErrorState, LoadingState, ScientificNotice } from '../../../components/common/primitives.jsx';
import { imagery } from '../../public/imagery.js';
import { candidatePath, missions, validIdentifier } from '../catalogApi.js';
import { useCatalogRequest } from '../useCatalogRequest.js';
import { useResearcherPresentation } from '../useResearcherPresentation.js';
import { useAccess } from '../../../features/access/context.js';
import { analysisPermissions } from '../../../features/access/policy.js';
import AccessLink, { LockMark } from '../../../features/access/AccessLink.jsx';
import { analyzeError, loadCandidate } from './analysisApi.js';
import MeasurementForm from './MeasurementForm.jsx';
import ModelEvaluation from './ModelEvaluation.jsx';
import '../exoplanets.css';
import './aiLab.css';

const ImageForm = lazy(() => import('./ImageForm.jsx'));

const modes = [
  ['tabular', 'Transit Feature Classification', 'exoplanets'],
  ['image', 'Light Curve Image Classification', 'research'],
  ['priority', 'Research Prioritization', 'analytics'],
];

export default function AIAnalysisLab() {
  const [mode, setMode] = useState('tabular');
  const [params] = useSearchParams();
  const researcher = useResearcherPresentation();
  const { isLocked, showRestriction } = useAccess();
  const activeMode = isLocked(analysisPermissions[mode]) ? 'tabular' : mode;
  const id = params.get('id');
  const mission = params.get('mission');
  const hasContext = params.has('id') || params.has('mission');
  const valid = params.getAll('id').length === 1 && params.getAll('mission').length === 1 &&
    validIdentifier(id) && missions.includes(mission);
  const query = valid ? new URLSearchParams({ q: id, mission }).toString() : null;
  const candidate = useCatalogRequest(loadCandidate, query);
  const record = candidate.data?.state === 'found' ? candidate.data.row : null;
  const lightCurveLink = '/exoplanets/light-curves' + (valid ? `?${new URLSearchParams({ id, mission })}` : '');

  return (
    <div className="exo-page analysis-lab" data-destination="exoplanets">
      <WorkspaceBanner
        eyebrow="Exoplanet Explorer · Model-Assisted Investigation"
        title="AI Analysis Lab"
        description={researcher
          ? 'Review transit-feature and phase-folded image SVM predictions alongside held-out evaluation and evidence prioritization.'
          : 'Classify transit measurements with NVIP’s feature model and inspect the limits of its predictions.'}
        image={imagery.research}
        motif="grid"
      />
      {valid && <ScientificNotice>
        Selected catalog context: <Link to={candidatePath(id, mission)}>{mission} {id}</Link>.
        {record && <> Source disposition: <strong>{record.disposition ?? 'Unavailable'}</strong>.</>}
        {researcher && ' Image analysis uses the selected image and its own provenance.'}
      </ScientificNotice>}
      {hasContext && !valid && <ScientificNotice>Candidate context requires exactly one supported mission and one valid identifier. Manual analysis is available.</ScientificNotice>}
      {candidate.loading && <LoadingState message="Resolving exact catalog measurements…" />}
      {candidate.error && <ErrorState message={`${analyzeError(candidate.error)} Manual analysis is available.`} onRetry={candidate.retry} />}
      {candidate.data && !record && <ScientificNotice>The bounded catalog lookup did not resolve a unique exact match. Manual analysis is available.</ScientificNotice>}
      <div className="actions analysis-modes workspace-tool-switch" role="group" aria-label="Analysis mode">
        {modes.map(([key, label, accent]) => {
          const permission = analysisPermissions[key];
          const locked = isLocked(permission);
          return <Button key={key} variant="secondary" data-destination={accent} data-researcher-locked={locked || undefined}
            aria-pressed={activeMode === key} aria-haspopup={locked ? 'dialog' : undefined}
            aria-describedby={locked ? 'researcher-only-hint' : undefined}
            onClick={() => locked ? showRestriction(permission) : setMode(key)}>{label}{locked && <LockMark />}</Button>;
        })}
      </div>
      {activeMode === 'image' ? <Suspense fallback={<LoadingState />}><ImageForm key={query} /></Suspense> : (
        !candidate.loading && <MeasurementForm key={`${activeMode}:${query}:${record?.id ?? 'manual'}`} mode={activeMode} record={record} researcher={researcher} />
      )}
      <ModelEvaluation researcher={researcher} />
      <AccessLink to={lightCurveLink}>Open Light Curve Lab</AccessLink>
    </div>
  );
}
