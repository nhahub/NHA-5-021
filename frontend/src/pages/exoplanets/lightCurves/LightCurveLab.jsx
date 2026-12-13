import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import ReferenceLink from '../../../components/common/ReferenceLink.jsx';
import { ReferenceInfo } from '../../../components/common/ImageCredits.jsx';
import WorkspaceBanner from '../../../components/common/WorkspaceBanner.jsx';
import { Button, ScientificNotice } from '../../../components/common/primitives.jsx';
import { imagery } from '../../public/imagery.js';
import { candidatePath, missions, validIdentifier } from '../catalogApi.js';
import { useResearcherPresentation } from '../useResearcherPresentation.js';
import TransitSimulator from './TransitSimulator.jsx';
import UploadPhotometry from './UploadPhotometry.jsx';
import Sonification from './Sonification.jsx';
import SignalMetadata from './SignalMetadata.jsx';
import { useAudio } from '../../../features/audio/context.js';
import '../exoplanets.css';
import './lightCurves.css';

const modes = [
  ['observations', 'Scientific Observations'],
  ['upload', 'Upload Your Own Light Curve'],
  ['simulator', 'Transit Simulator'],
];

export default function LightCurveLab() {
  const [mode, setMode] = useState('observations');
  const { select } = useAudio();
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
      <WorkspaceBanner
        eyebrow="Exoplanet Explorer · Photometry Workspace"
        title="Light Curve Lab"
        description={researcher
          ? 'Inspect supplied time-series photometry, upload CSV or Parquet curves locally, apply phase folding, and explore interactive transit geometry.'
          : 'A light curve traces how a star’s brightness changes over time. Explore processed signals, upload CSV or Parquet measurements, or experiment with our Transit Simulator.'}
        image={imagery.analytics}
        motif="photometry"
      />
      {validContext && (
        <ScientificNotice>
          Candidate context: <Link to={candidatePath(id, mission)}>{id} · {mission}</Link>.
          This identifies the selected catalog entry. It does not identify an observation, and the lab will not associate your upload with it.
        </ScientificNotice>
      )}
      {hasContext && !validContext && <ScientificNotice>The candidate context was ignored because it requires one valid identifier and one supported mission.</ScientificNotice>}
      <div className="lc-modes workspace-tool-switch" role="group" aria-label="Laboratory mode" data-own-audio="">
        {modes.map(([key, label]) => <Button key={key} variant="secondary" aria-pressed={mode === key}
          onClick={() => { if (mode !== key) { setMode(key); void select(); } }}>{label}</Button>)}
      </div>
      {mode === 'observations' && (
        <section className="lc-panel" aria-labelledby="lc-observations-title">
          <h2 id="lc-observations-title">Scientific Observations</h2>
          <SignalMetadata key={validContext ? mission + id : 'all'} mission={validContext ? mission : null} candidate={validContext ? id : null} />
          <p>The table shows processed signal metadata. To plot individual brightness measurements, upload a time-series CSV below.</p>
          <div className="actions">
            <Button onClick={() => setMode('upload')}>Upload photometry</Button>
            <Button variant="secondary" onClick={() => setMode('simulator')}>Open Transit Simulator</Button>
          </div>
          <Sonification />
        </section>
      )}
      <div hidden={mode !== 'upload'}><UploadPhotometry researcher={researcher} active={mode === 'upload'} /></div>
      {mode === 'simulator' && <TransitSimulator />}
      <footer className="lc-panel">
        <details className="lc-guide">
          <summary>Reading the light of a star: transit signals, candidates, and confirmed worlds</summary>
          <p>Kepler and TESS measured stellar brightness over time. A planet crossing in front of its star blocks a small fraction of starlight, producing a periodic dip.</p>
          <p>A <strong>transit-like signal</strong> is an observed brightness pattern. A <strong>candidate</strong> is a plausible planet selected for vetting. A <strong>confirmed planet</strong> requires independent validation ruling out eclipsing binaries and instrumental false positives.</p>
          <ReferenceInfo label="Sources about the transit method">
            <ReferenceLink href="https://science.nasa.gov/mission/roman-space-telescope/transit-method/">Read about the transit method at NASA</ReferenceLink>
          </ReferenceInfo>
        </details>
        <p>Brightness dips can also arise from eclipsing stars, stellar variability, or instrumental effects. This laboratory does not confirm planets or classify curves. Plotted PNGs are exploratory exports and are incompatible with the canonical classifier input.</p>
        <Link to={aiLab}>Visit AI Analysis Lab</Link>
      </footer>
    </div>
  );
}
