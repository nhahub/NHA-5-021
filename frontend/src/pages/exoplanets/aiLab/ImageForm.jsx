import { useEffect, useRef, useState } from 'react';
import { Button, LoadingState } from '../../../components/common/primitives.jsx';
import { inspectImage } from './canonicalImage.js';
import { useAnalysis } from './useAnalysis.js';
import AnalysisResult from './AnalysisResult.jsx';
import planet from './examples/planet.png';
import negativeB from './examples/not_planet.png';
import negativeC from './examples/negative_correct.png';

const examples = [
  { name: 'Planet A', id: 'K00752.01', reference: 'planet', url: planet },
  { name: 'False positive B', id: 'K01173.01', reference: 'not_planet', url: negativeB },
  { name: 'False positive C', id: 'K01171.01', reference: 'not_planet', url: negativeC },
];

export default function ImageForm() {
  const [selection, setSelection] = useState({});
  const [confirmed, setConfirmed] = useState(false);
  const generation = useRef(0);
  const file = useRef(null);
  const analysis = useAnalysis('image');
  useEffect(() => () => { generation.current++; }, []);

  function clear() {
    generation.current++;
    analysis.reset();
    setSelection({});
    setConfirmed(false);
    if (file.current) file.current.value = '';
  }

  async function choose(blobPromise, name, example) {
    clear();
    const revision = generation.current;
    setSelection({ loading: true });
    try {
      const info = await inspectImage(await blobPromise, name);
      if (revision === generation.current) setSelection({ info, example });
    } catch (error) {
      if (revision === generation.current) setSelection({ error: error.message || 'The image could not be inspected.' });
    }
  }

  function pick(blob) {
    if (blob) choose(blob, blob.name);
  }

  function run(event) {
    event.preventDefault();
    if (!selection.info || (!selection.example && !confirmed)) return;
    const { image, ...input } = selection.info;
    const { example } = selection;
    analysis.submit({ image }, {
      input, origin: example ? 'verified-reference-example' : 'manual',
      candidate: example ? { id: example.id, mission: 'Kepler', reference_label: example.reference,
        source: 'nvip-exoplanet-demo-v1 held-out visual examples' } : null,
    });
  }

  return (
    <div className="analysis-workbench">
      <section className="analysis-panel" data-destination="research">
        <h2>Light Curve Image Classification</h2>
        <p>Use a canonical phase-folded transit plot with a sparse dark trace on white. Upload an opaque 8-bit grayscale PNG, 96 × 64 pixels, up to 1,000,000 bytes. Photographs, simulator images and ordinary Plotly exports are unsupported.</p>
        <p>The frontend checks format, size and decoded pixels. Canonical preprocessing requires known provenance. Analyze sends the original PNG to the configured scientific service.</p>
        <div className="actions" aria-label="Held-out Kepler examples">
          {examples.map((example) => <Button key={example.id} variant="secondary" onClick={() =>
            choose(fetch(example.url).then((response) => {
              if (!response.ok) throw new Error('The reference image is unavailable.');
              return response.blob();
            }), `${example.id}.png`, example)}>{example.name}</Button>)}
        </div>
        <p>Held-out Kepler reference examples from the released demo. Reference labels do not guarantee agreement with model predictions.</p>
        <form onSubmit={run} className="analysis-stack">
          <div className="analysis-file" onDragOver={(event) => event.preventDefault()} onDrop={(event) => {
            event.preventDefault(); pick(event.dataTransfer.files[0]);
          }}>
            <label className="field">Choose or drop a canonical PNG
              <input ref={file} type="file" accept="image/png,.png" onChange={(event) => pick(event.target.files[0])} />
            </label>
          </div>
          {selection.loading && <LoadingState message="Inspecting PNG locally…" />}
          {selection.error && <p role="alert" className="analysis-error">{selection.error}</p>}
          {selection.info && (
            <figure className="analysis-image">
              <img src={`data:image/png;base64,${selection.info.image}`} width={96} height={64} alt="Selected transit plot for image classification" />
              <figcaption>{selection.info.name} · 96 × 64 · {selection.info.format} · {selection.info.bytes.toLocaleString()} bytes
                {selection.example && <> · Kepler {selection.example.id} · Reference label: {selection.example.reference}</>}
              </figcaption>
            </figure>
          )}
          {selection.info && !selection.example && <label className="analysis-check">
            <input type="checkbox" checked={confirmed} onChange={(event) => { setConfirmed(event.target.checked); analysis.reset(); }} />
            I verified that this file came from the compatible canonical transit renderer.
          </label>}
          <div className="actions">
            <Button type="submit" disabled={analysis.pending || !selection.info || (!selection.example && !confirmed)}>Analyze image</Button>
            <Button variant="secondary" onClick={clear} disabled={!selection.info && !selection.loading && !selection.error}>Clear image</Button>
            {analysis.pending && <Button variant="secondary" onClick={analysis.reset}>Cancel request</Button>}
          </div>
        </form>
      </section>
      <AnalysisResult analysis={analysis} />
    </div>
  );
}
