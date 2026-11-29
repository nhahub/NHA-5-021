import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Button, ScientificNotice } from '../../../components/common/primitives.jsx';
import { candidatePath, missions, validIdentifier } from '../catalogApi.js';
import { useResearcherPresentation } from '../useResearcherPresentation.js';
import TransitSimulator from './TransitSimulator.jsx';
import UploadPhotometry from './UploadPhotometry.jsx';
import './lightCurves.css';

const modes = [
  ['observations', 'Scientific Observations'],
  ['upload', 'Upload Your Own Light Curve'],
  ['simulator', 'Transit Simulator'],
];

export default function LightCurveLab() {
  const [mode, setMode] = useState('observations');
  const [params] = useSearchParams();
  const researcher = useResearcherPresentation();
  const id = params.get('id');
  const mission = params.get('mission');
  const hasContext = params.has('id') || params.has('mission');
  const validContext = params.getAll('id').length === 1 && params.getAll('mission').length === 1 &&
    validIdentifier(id) && missions.includes(mission);
  const aiLab = '/exoplanets/ai-lab' + (validContext ? `?${new URLSearchParams({ id, mission })}` : '');

  return (
    <div className="exo-page lc-page" data-destination="exoplanets">
      <header className="exo-heading">
        <nav aria-label="Breadcrumb"><Link to="/exoplanets">Exoplanet Explorer</Link></nav>
        <p className="exo-label">Photometry workspace</p>
        <h1>Light Curve Lab</h1>
        <p>{researcher ? 'Inspect supplied time-series photometry, apply explicit transformations, and review provenance and uncertainty.'
          : 'A light curve shows how brightness changes over time. Explore a CSV of your own measurements or try an educational transit.'}</p>
      </header>
      {validContext && (
        <ScientificNotice>
          Candidate context: <Link to={candidatePath(id, mission)}>{id} · {mission}</Link>.
          This identifies the selected catalog entry. It does not identify an observation, and the lab will not associate your upload with it.
        </ScientificNotice>
      )}
      {hasContext && !validContext && <ScientificNotice>The candidate context was ignored because it requires one valid identifier and one supported mission.</ScientificNotice>}
      <div className="lc-modes" role="group" aria-label="Laboratory mode">
        {modes.map(([key, label]) => <Button key={key} variant="secondary" aria-pressed={mode === key}
          onClick={() => setMode(key)}>{label}</Button>)}
      </div>
      {mode === 'observations' && (
        <section className="lc-panel" aria-labelledby="lc-observations-title">
          <h2 id="lc-observations-title">Scientific Observations</h2>
          <ScientificNotice>The current service provides candidate catalog records. It has no observation retrieval endpoint or verified candidate-to-observation mapping.</ScientificNotice>
          <p>No project observation is available to plot in this workspace. Historical Kepler and TESS extracts exist, but observation product identifiers and complete provenance are not established for frontend distribution.</p>
          <p>Upload a CSV with known provenance to inspect your own measurements, or open the simulator for a separate synthetic example.</p>
          <div className="actions">
            <Button onClick={() => setMode('upload')}>Upload photometry</Button>
            <Button variant="secondary" onClick={() => setMode('simulator')}>Open Transit Simulator</Button>
          </div>
        </section>
      )}
      <div hidden={mode !== 'upload'}><UploadPhotometry researcher={researcher} /></div>
      {mode === 'simulator' && <TransitSimulator />}
      <footer className="lc-panel">
        <p>Brightness dips can also arise from eclipsing stars, stellar variability, or instrumental effects. This laboratory does not confirm planets or classify curves. Plotted PNGs are exploratory exports and are incompatible with the canonical classifier input.</p>
        <Link to={aiLab}>Visit AI Analysis Lab</Link>
      </footer>
    </div>
  );
}
