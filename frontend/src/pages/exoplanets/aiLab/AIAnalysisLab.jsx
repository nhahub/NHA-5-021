import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Button, ErrorState, LoadingState, ScientificNotice } from '../../../components/common/primitives.jsx';
import { candidatePath, missions, validIdentifier } from '../catalogApi.js';
import { useCatalogRequest } from '../useCatalogRequest.js';
import { useResearcherPresentation } from '../useResearcherPresentation.js';
import { analyzeError, loadCandidate } from './analysisApi.js';
import ImageForm from './ImageForm.jsx';
import MeasurementForm from './MeasurementForm.jsx';
import ModelEvaluation from './ModelEvaluation.jsx';
import './aiLab.css';

const modes = [
  ['tabular', 'Transit Feature Classification', 'exoplanets'],
  ['image', 'Light Curve Image Classification', 'research'],
  ['priority', 'Research Prioritization', 'analytics'],
];

export default function AIAnalysisLab() {
  const [mode, setMode] = useState('tabular');
  const [params] = useSearchParams();
  const researcher = useResearcherPresentation();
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
      <header className="exo-heading">
        <nav aria-label="Breadcrumb"><Link to="/exoplanets">Exoplanet Explorer</Link></nav>
        <p className="exo-label">Model-assisted investigation</p>
        <h1>AI Analysis Lab</h1>
        <p>{researcher ? 'Review measurement provenance, model output and held-out evaluation before interpreting results.'
          : 'Compare transit measurements with model predictions, or use a separate rubric to explore which measurements support follow-up.'}</p>
      </header>
      {valid && <ScientificNotice>
        Selected catalog context: <Link to={candidatePath(id, mission)}>{mission} {id}</Link>.
        {record && <> Source disposition: <strong>{record.disposition ?? 'Unavailable'}</strong>.</>}
        {' '}Image analysis uses the selected image and its own provenance.
      </ScientificNotice>}
      {hasContext && !valid && <ScientificNotice>Candidate context requires exactly one supported mission and one valid identifier. Manual analysis is available.</ScientificNotice>}
      {candidate.loading && <LoadingState message="Resolving exact catalog measurements…" />}
      {candidate.error && <ErrorState message={`${analyzeError(candidate.error)} Manual analysis is available.`} onRetry={candidate.retry} />}
      {candidate.data && !record && <ScientificNotice>The bounded catalog lookup did not resolve a unique exact match. Manual analysis is available.</ScientificNotice>}
      <div className="actions analysis-modes" role="group" aria-label="Analysis mode">
        {modes.map(([key, label, accent]) => <Button key={key} variant="secondary" data-destination={accent}
          aria-pressed={mode === key} onClick={() => setMode(key)}>{label}</Button>)}
      </div>
      {mode === 'image' ? <ImageForm key={query} /> : (
        !candidate.loading && <MeasurementForm key={`${mode}:${query}:${record?.id ?? 'manual'}`} mode={mode} record={record} researcher={researcher} />
      )}
      <ModelEvaluation researcher={researcher} />
      <Link to={lightCurveLink}>Open Light Curve Lab</Link>
    </div>
  );
}
