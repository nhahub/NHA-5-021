import { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import WorkspaceBanner from '../../components/common/WorkspaceBanner.jsx';
import { Button, LoadingState, ScientificNotice } from '../../components/common/primitives.jsx';
import ImageCredits from '../../components/common/ImageCredits.jsx';
import { imagery } from '../public/imagery.js';
import { useAuth } from '../../hooks/useAuth.js';
import { useCatalogRequest } from '../exoplanets/useCatalogRequest.js';
import ChangeResults from './ChangeResults.jsx';
import ImageComparison, { ObservationImage } from './ImageComparison.jsx';
import { comparisonError, getHealth, roles, runChange } from './changeApi.js';
import { referencePair } from './observations.js';
import { inputError, inspectFile, swapInputs } from './uploads.js';

const exampleInputs = { before: referencePair.before, after: referencePair.after };

function UploadSlot({ role, input, status, choose, remove, changeDate }) {
  const mask = role === 'valid_mask';
  return (
    <div className={`earth-upload ${mask ? 'earth-upload-mask' : ''}`} onDragOver={(event) => event.preventDefault()}
      onPaste={(event) => {
        const file = Array.from(event.clipboardData.files).find(item => item.type.startsWith('image/'));
        if (file) { event.preventDefault(); choose(role, file); }
      }} onDrop={(event) => { event.preventDefault(); choose(role, event.dataTransfer.files[0]); }}>
      <div className="earth-toolbar">
        <h3>{roles[role]}</h3>
        {input && <Button variant="secondary" onClick={() => remove(role)}>Clear {mask ? 'mask' : 'image'}</Button>}
      </div>
      {!mask && <div className="earth-image-stage"><ObservationImage image={input} label={roles[role]} /></div>}
      <label className="field">{input ? 'Replace' : 'Choose, drop or paste'} {roles[role].toLowerCase()}
        <input type="file" accept={mask ? '.png,image/png' : 'image/*,.heic,.heif,.jp2,.j2k,.tga,.pcx,.ppm,.pgm,.pbm,.tif,.tiff'}
          onChange={(event) => {
            const file = event.target.files[0];
            event.target.value = '';
            choose(role, file);
          }} />
      </label>
      {status?.loading && <p role="status">Decoding image…</p>}
      {status?.error && <p role="alert" className="earth-error">{status.error}</p>}
      {input && <p className="earth-note">{input.name} · {input.serverPreview ? 'Dimensions checked by the service' : [input.width,input.height].join(' × ') + ' px'} · {input.size.toLocaleString('en-US')} bytes</p>}
      {!mask && <label className="field">Observation date (optional)
        <input type="date" disabled={!input} value={input?.date ?? ''} onChange={(event) => changeDate(role, event.target.value)} />
      </label>}
    </div>
  );
}

async function loadReference(signal) {
  const entries = await Promise.all(Object.entries(exampleInputs).map(async ([role, image]) => {
    const response = await fetch(image.src, { signal });
    if (!response.ok) throw new Error('Reference imagery unavailable.');
    const blob = await response.blob();
    if (blob.size !== image.size) throw new Error('Reference imagery unavailable.');
    return [role, { ...image, blob, format: 'jpg' }];
  }));
  return Object.fromEntries(entries);
}

export function ComparisonWorkbench({ example, unknownPair = false, gallery = false }) {
  const [uploads, setUploads] = useState({});
  const [checking, setChecking] = useState({});
  const [aligned, setAligned] = useState(false);
  const [urban, setUrban] = useState(false);
  const [chosenModel, setChosenModel] = useState('');
  const [state, setState] = useState({});
  const current = useRef(null);
  const revisions = useRef({});
  const imageUrls = useRef(new Set());
  const health = useCatalogRequest(getHealth, 'satellite');
  const models = health.data?.satellite_models ?? [];
  const modelId = models.some((model) => model.id === chosenModel) ? chosenModel : health.data?.satellite_default_model || '';
  const { session } = useAuth();
  const researcher = (session?.role) === 'researcher';
  const shown = example ? exampleInputs : uploads;
  const disabled = health.data?.satellite_change === false;
  const validating = Object.values(checking).some((status) => status?.loading);

  useEffect(() => {
    const urls = imageUrls.current;
    const revisionsAtMount = revisions.current;
    return () => {
      current.current?.abort();
      for (const role of Object.keys(roles)) revisionsAtMount[role] = null;
      for (const url of urls) URL.revokeObjectURL(url);
      urls.clear();
    };
  }, []);

  function reset() {
    current.current?.abort();
    current.current = null;
    setState({});
  }

  function revoke(image) {
    if (image?.src) {
      URL.revokeObjectURL(image.src);
      imageUrls.current.delete(image.src);
    }
  }

  function remove(role) {
    reset();
    revisions.current[role] = null;
    revoke(uploads[role]);
    setUploads((previous) => ({ ...previous, [role]: null }));
    setChecking((previous) => ({ ...previous, [role]: null }));
    setAligned(false);
  }

  async function choose(role, file) {
    if (!file) return;
    remove(role);
    const token = Symbol(role);
    revisions.current[role] = token;
    setChecking((previous) => ({ ...previous, [role]: { loading: true } }));
    try {
      const image = await inspectFile(file, role);
      if (revisions.current[role] !== token) return;
      const src = URL.createObjectURL(file);
      imageUrls.current.add(src);
      setUploads((previous) => ({ ...previous, [role]: { ...image, src } }));
      setChecking((previous) => ({ ...previous, [role]: null }));
    } catch (error) {
      if (revisions.current[role] === token) setChecking((previous) => ({ ...previous, [role]: { error: error.message } }));
    }
  }

  function changeDate(role, date) {
    reset();
    setUploads((previous) => ({ ...previous, [role]: { ...previous[role], date } }));
  }

  function swap() {
    reset();
    setUploads(swapInputs);
    setAligned(false);
  }

  async function analyze(event) {
    event.preventDefault();
    if (current.current || disabled || validating) return;
    const invalid = inputError(shown, aligned, example);
    if (invalid) { setState({ error: invalid }); return; }
    const controller = new AbortController();
    current.current = controller;
    setState({ pending: true });
    try {
      const source = example ? await loadReference(controller.signal) : uploads;
      const result = await runChange(source, controller.signal, modelId, urban);
      if (current.current !== controller) return;
      const inputs = Object.fromEntries(Object.entries(source).flatMap(([role, value]) => value ? [[role, {
        name: value.name, size: value.size, width: value.width, height: value.height, date: value.date || null, format: value.format,
      }]] : []));
      const origin = example ? { kind: 'reference', pair_id: referencePair.id, source: referencePair.source,
        source_url: referencePair.sourceUrl, license: referencePair.license } : { kind: 'user-supplied', alignment_acknowledged: true };
      for (const role of ['before','after']) {
        [inputs[role].width, inputs[role].height] = result.input_geometry[role + '_dimensions'];
      }
      setState({ completed: { result, inputs, origin, shown, timestamp: new Date().toISOString() } });
    } catch (error) {
      if (current.current === controller) setState({ error: error.message === 'Reference imagery unavailable.' ? error.message : comparisonError(error) });
    } finally {
      if (current.current === controller) current.current = null;
    }
  }

  return (
    <div className="earth-page" data-destination="earth">
      {!gallery && <><WorkspaceBanner
        eyebrow="Earth Observation · Paired Raster Analysis"
        title="Compare images"
        description={researcher
          ? 'Compare aligned RGB satellite scenes and inspect directional vegetation, water, alignment diagnostics, and release provenance.'
          : 'Compare two satellite views of the same region to visualize estimated vegetation, water, and structural surface changes.'}
        image={imagery.earth}
        motif="scan"
      />
      <div className="actions workspace-tool-switch" aria-label="Analysis input source" role="group">
        <Button to={`?pair=${referencePair.id}`} variant={example ? 'primary' : 'secondary'}>Verified example</Button>
        <Button to="/earth/change-detection" variant={example ? 'secondary' : 'primary'}>Upload a pair</Button>
        <Link to="/earth/gallery">Satellite Gallery</Link>
      </div></>}
      {unknownPair && <ScientificNotice>The requested gallery pair is unavailable. Choose the verified example or upload your own aligned pair.</ScientificNotice>}
      {disabled && <ScientificNotice>Satellite comparison is disabled or the model is unavailable on this service. You can still inspect the imagery.</ScientificNotice>}
      {health.error && <div className="actions"><p>Service availability could not be confirmed.</p><Button onClick={health.retry} variant="secondary">Check service again</Button></div>}
      <form className="earth-panel earth-workbench" onSubmit={analyze}>
        <div className="earth-toolbar"><h2>{example ? referencePair.title : 'Prepare a comparison'}</h2>
          {!example && <Button variant="secondary" disabled={!uploads.before || !uploads.after || validating} onClick={swap}>Swap observations and dates</Button>}
        </div>
        {example ? (
          <>
            <div className="comparison-source">
              <p className="reference-note">Compressed RGB · No supplied quality mask.</p>
              <ImageCredits images={[{
                title: referencePair.title,
                source: referencePair.sourceUrl,
                credit: referencePair.source,
                license: { name: referencePair.license, url: 'https://creativecommons.org/licenses/by-sa/4.0/' },
              }]} />
            </div>
            <ImageComparison before={shown.before} after={shown.after} />
          </>
        ) : (
          <>
            <p>Upload a still raster up to 4,096 px per side. JPEG, PNG and WebP support local previews. TIFF, HEIC/HEIF and other supported raster formats use the service preview after analysis. Files share a budget of 16 MiB minus 8 KiB for multipart framing. Dates are optional labels and are kept with the analysis in this tab.</p>
            <div className="earth-pair">
              {['before', 'after'].map((role) => <UploadSlot key={role} role={role} input={uploads[role]} status={checking[role]}
                choose={choose} remove={remove} changeDate={changeDate} />)}
            </div>
            <p>Reversing the observations reverses the interpretation of gains and losses. If sizes differ, the service resizes the earlier image to the later raster grid. This does not perform geographic registration.</p>
            {uploads.before && uploads.after && <ImageComparison before={uploads.before} after={uploads.after} />}
            <details className="earth-evaluation"><summary>Optional joint quality mask</summary>
              <p>Use a black-and-white grayscale PNG matching either source raster. White (255) includes jointly usable coverage, black (0) excludes it. The service resizes the mask with nearest-neighbor sampling when needed. It excludes affected cells from metrics and display, but masked surroundings can still affect predictions.</p>
              <UploadSlot role="valid_mask" input={uploads.valid_mask} status={checking.valid_mask} choose={choose} remove={remove} />
            </details>
            <label className="earth-check"><input type="checkbox" checked={aligned}
              onChange={(event) => { reset(); setAligned(event.target.checked); }} />
              I verified the same geographic footprint, orientation and spatial alignment for both observations.</label>
          </>
        )}
        <div className="earth-analysis-controls">
          {models.length > 0 && <label className="field">Change detection model
            <select value={modelId} onChange={(event) => { reset(); setChosenModel(event.target.value); }}>
              {models.map((model) => <option key={model.id} value={model.id}>
                {model.label}{model.id === health.data.satellite_default_model ? ' (recommended)' : ''}
              </option>)}
            </select>
          </label>}
          {health.data?.urban_vegetation && <label className="field"><span><input type="checkbox" checked={urban}
            onChange={(event) => { reset(); setUrban(event.target.checked); }} /> Check urban vegetation</span>
            Use for aligned Sentinel-2 RGB images of a city. Other sensors and scales are unverified.</label>}
          <ScientificNotice>Analyze sends the selected images and optional mask to the configured scientific service. Clouds, shadows, season and sensor or viewing differences can affect the estimates.</ScientificNotice>
          <div className="actions">
            <Button type="submit" disabled={state.pending || disabled || validating}>{gallery ? 'Run model on this pair' : 'Run comparison'}</Button>
            {state.pending && <Button variant="secondary" onClick={reset}>Cancel request</Button>}
          </div>
          {state.pending && <LoadingState message="The scientific service is processing the pair…" />}
          {state.error && <p role="alert" className="earth-error">{state.error} You can retry with Run comparison.</p>}
        </div>
      </form>
      <p className="sr-only" role="status" aria-atomic="true">{state.completed &&
        `Comparison complete. ${state.completed.result.valid_pixels.toLocaleString()} comparable analysis cells. Review Estimated change for the results.`}</p>
      {state.completed && <ChangeResults completed={state.completed} researcher={researcher} />}
    </div>
  );
}

import './earth.css';

export default function ChangeDetectionLab() {
  const [params] = useSearchParams();
  const pairs = params.getAll('pair');
  const example = pairs.length === 1 && pairs[0] === referencePair.id;
  return <ComparisonWorkbench key={params.toString()} example={example} unknownPair={pairs.length > 0 && !example} />;
}
