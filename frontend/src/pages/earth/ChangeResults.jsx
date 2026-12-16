import { useState } from 'react';
import { Button, ScientificNotice } from '../../components/common/primitives.jsx';
import ImageComparison, { ObservationImage } from './ImageComparison.jsx';
import { assessedCover, limitations } from './changeApi.js';
import { download, resultCsv, resultExport } from './exports.js';

const count = (value) => value.toLocaleString('en-US');
const signed = (value) => `${value > 0 ? '+' : ''}${value.toFixed(2)}`;

function Evaluation({ benchmark, model }) {
  if (['change-registered-v3', 'change-registered-v3-1'].includes(model) && benchmark?.vegetation) {
    const v = benchmark.vegetation;
    return <details className="earth-evaluation"><summary>Model evaluation and scientific limitations</summary>
      <p>On 120 pairs from 10 locations, {(100*v.precision).toFixed(1)}% of vegetation flags matched the reference direction and {(100*v.recall).toFixed(1)}% of reference changes were found.</p>
    </details>;
  }
  const valid = Number.isInteger(benchmark?.test_pairs) && benchmark.test_pairs > 0 &&
    typeof benchmark.dataset === 'string' && Number.isFinite(benchmark.change_miou) &&
    benchmark.change_miou >= 0 && benchmark.change_miou <= 1;
  if (!valid) return <p>Verified evaluation metadata was not returned for this result.</p>;
  return (
    <details className="earth-evaluation">
      <summary>Model evaluation and scientific limitations</summary>
      <div className="earth-stack">
        <p>{model} · {benchmark.dataset} · {benchmark.test_pairs} held-out pairs
          {Number.isInteger(benchmark.test_locations) && ` across ${benchmark.test_locations} locations`}.</p>
        <dl className="earth-metadata">
          <div><dt>Mean change-mask IoU</dt><dd>{(benchmark.change_miou * 100).toFixed(2)}%</dd></div>
          {Number.isFinite(benchmark.water_precision) && <div><dt>Water-change precision</dt><dd>{(100 * benchmark.water_precision).toFixed(1)}%</dd></div>}
          {Number.isFinite(benchmark.water_recall) && <div><dt>Water-change recall</dt><dd>{(100 * benchmark.water_recall).toFixed(1)}%</dd></div>}
          {Number.isFinite(benchmark.dry_land_false_alarm_rate) && <div><dt>Dry ground flagged as water change</dt><dd>{(100 * benchmark.dry_land_false_alarm_rate).toFixed(2)}%</dd></div>}
          {['vegetation', 'water'].map((key) => {
            const correct = benchmark.direction_correct?.[key];
            return Number.isInteger(correct) && correct >= 0 && correct <= benchmark.test_pairs
              ? <div key={key}><dt>Correct net {key} direction</dt><dd>{correct} of {benchmark.test_pairs}</dd></div> : null;
          })}
        </dl>
        <p>IoU measures overlap with benchmark masks. Low overlap limits how precisely the model localizes change. Correct direction alone establishes neither correct magnitude nor location. The benchmark does not measure certainty for this pair.</p>
        <p>On a separate test of 36 Landsat pairs from Xinjiang, each of the three released models found fewer than 1% of labeled water changes. A blank overlay can miss real change. <a href="https://github.com/HassanG04/AI_in_Space/blob/main/docs/research/hassan-gebril/water-change-benchmark.md">Read the regional results</a>.</p>
        {!benchmark.class_iou && <p>Class-specific IoU is unavailable in the returned release benchmark.</p>}
      </div>
    </details>
  );
}

export default function ChangeResults({ completed, researcher }) {
  const { result, shown, inputs, origin } = completed;
  const [view, setView] = useState(result.urban_vegetation ? 'urban' : result.structural_change ? 'structural' : 'original');
  const [opacity, setOpacity] = useState(68);
  const [width, height] = result.source_dimensions;
  const urban = result.urban_vegetation;
  if (result.inconclusive_reason) {
    return <section className="earth-panel earth-results" aria-labelledby="earth-result-title">
      <h2 id="earth-result-title">Comparison inconclusive</h2>
      <p>{({
        grid_translation: 'A shift explains the difference between these images.',
        global_color_transform: 'A uniform color adjustment explains the difference.',
        spatial_lighting: 'A spatial lighting adjustment explains the difference.',
        local_warp_and_lighting: 'Local displacement and lighting explain the difference.',
        insufficient_alignment_evidence: 'Too few corresponding features could be verified.',
        unreliable_alignment: 'The alignment residual or displacement is too large.',
        smooth_exposure: 'A smooth change in exposure explains the difference between the images.',
        translation_below_confidence: 'A shift was detected, but alignment confidence was too low to estimate land-cover change.',
      })[result.inconclusive_reason] || 'Too little evidence to estimate change.'}</p>
      <p>Water change: inconclusive.</p>
      <Button variant="secondary" onClick={() => download('nvip-change.json', JSON.stringify(result, null, 2), 'application/json')}>Download comparison details</Button>
    </section>;
  }
  const total = result.grid_size ** 2;
  const excluded = total - result.valid_pixels;
  const { layers, transitions } = assessedCover(result);
  const scale = Math.max(1, ...layers.map((key) => Math.abs(result.net[key].percentage_points)));
  const gainLossScale = Math.max(1, ...transitions.map(([key]) => result.changes[key].percent));

  return (
    <section className="earth-panel earth-results motion-enter" aria-labelledby="earth-result-title">
      <div className="earth-toolbar">
        <div><p className="earth-label">Model output · {origin.kind === 'reference' ? 'Verified example pair' : 'User-supplied pair'}</p><h2 id="earth-result-title">Estimated change</h2></div>
        <span className="earth-code">{result.model_id}</span>
      </div>
      {result.water_assessment === 'inconclusive' && <p>Water change: inconclusive. These RGB models cannot reliably distinguish water from dry ground across locations.</p>}
      {result.structural_change && <p><strong>{result.structural_change.percent.toFixed(2)}%</strong> of comparable cells show a visible difference in color or structure. Shadows, season and misalignment can also cause differences.</p>}
      {view === 'urban' && urban && <section aria-label="Urban vegetation estimates"><h3>Urban vegetation</h3>
        {urban.valid_pixels ? <p>Estimated gain <strong>{(100 * urban.gain_pixels / urban.valid_pixels).toFixed(2)}%</strong> ·
          Estimated loss <strong>{(100 * urban.loss_pixels / urban.valid_pixels).toFixed(2)}%</strong> of {count(urban.valid_pixels)} comparable cells.</p>
          : <p>{{
              global_color_transform: 'Vegetation change is inconclusive. One uniform color adjustment explains every comparable pixel. Check how the two dates were processed.',
              grid_translation: 'Vegetation change is inconclusive. The overlapping images match after a small shift. Check their alignment and the scene edges.',
            }[urban.assessment] || 'Too little usable coverage to estimate vegetation change.'}</p>}
        <p>{{
          'urban-vegetation-v1': 'On 20 held-out cities, 68% of flagged vegetation changes matched the reference, and 34% of reference changes were found.',
          'urban-vegetation-v2': 'On 20 held-out cities, 60% of flagged vegetation changes matched the reference, and 54% of reference changes were found.',
          'urban-vegetation-v3': 'On 20 held-out cities, 70% of flagged vegetation changes matched the reference direction, and 54% of reference changes were found.',
        }[urban.model_id]} Unmarked cells may contain change.</p>
      </section>}
      {view === 'overlay' && <><ScientificNotice>Vegetation gain and loss can be reversed near boundaries. Check both original images before interpreting these labels.</ScientificNotice>
      <div className="earth-net">
        {layers.map((key) => {
          const net = result.net[key];
          const size = Math.abs(net.percentage_points) / scale * 50;
          return <article key={key}><h3>Net {key} model flags</h3><strong>{signed(net.percentage_points)} <small>pp</small></strong>
            <p>{net.direction === 'stable' ? 'No net change resolved' : `Estimated ${net.direction}`} · percentage points</p>
            <div className="earth-diverging" aria-hidden="true"><span style={{ width: `${size}%`,
              left: `${net.percentage_points < 0 ? 50 - size : 50}%` }} /></div></article>;
        })}
      </div>
      <p className="earth-note">Net change is gain share minus loss share. The centered bars share a ±{scale.toFixed(2)} percentage-point scale.</p></>}
      <div className="actions earth-view" role="group" aria-label="Result imagery">
        {[...(urban ? [['urban', 'Urban vegetation']] : []), ...(result.structural_change ? [['structural', 'Visible differences']] : []), ['overlay', 'Experimental land-cover overlay'], ['original', 'Original inputs'], ['prepared', 'Service previews']].map(([key, label]) =>
          <Button key={key} variant="secondary" aria-pressed={view === key} onClick={() => setView(key)}>{label}</Button>)}
      </div>
      {view === 'original' && <ImageComparison before={shown.before} after={shown.after} />}
      {view === 'prepared' && <ImageComparison title="Prepared JPEG previews"
        before={{ src: result.previews.before, width, height, date: inputs.before.date }}
        after={{ src: result.previews.after, width, height, date: inputs.after.date }} />}
      {(['urban', 'structural', 'overlay'].includes(view)) && (
        <div className="earth-overlay-layout">
          <figure>
            <div className="earth-image-stage earth-overlay-stage" style={{ aspectRatio: width / height }}>
              <ObservationImage image={{ src: result.previews.after }} label="Service preview of the later observation" />
              <img src={view === 'urban' ? urban.overlay_png : view === 'structural' ? result.structural_overlay_png : result.overlay_png} alt={view === 'urban' ? 'Estimated urban vegetation gain in green and loss in orange' : view === 'structural' ? 'Yellow marks visible differences between the dates' : layers.length === 1 ? 'Vegetation gain in green and loss in orange' : 'Experimental vegetation and water transitions'}
                style={{ opacity: opacity / 100 }} />
            </div>
            <figcaption>Returned overlay on the later service preview{inputs.after.date ? ` · ${inputs.after.date}` : ''}.</figcaption>
          </figure>
          <div className="earth-stack">
            <label className="field">Overlay opacity <span aria-hidden="true">{opacity}%</span>
              <input type="range" min="0" max="100" value={opacity} aria-valuetext={opacity + '%'}
                onChange={(event) => setOpacity(Number(event.target.value))} />
            </label>
            <ul className="earth-legend">
              {view === 'structural' ? <li><i style={{ backgroundColor: '#facc15' }} aria-hidden="true" />Visible difference</li> : transitions.filter(([key]) => view !== 'urban' || key.startsWith('vegetation')).map(([key, { label, color }]) =>
                <li key={key}><i style={{ backgroundColor: color }} aria-hidden="true" />{label}</li>)}
              <li><i className="earth-excluded" aria-hidden="true" />Excluded coverage</li>
            </ul>
            <p className="earth-note">This comparison does not identify new or demolished buildings.</p>
            <p className="earth-note">{view === 'structural' ? 'Yellow marks visible differences. Shadows and changes in lighting can also produce these marks.' : 'Clear areas have no predicted change. Small or narrow changes can be missed.'}</p>
          </div>
        </div>
      )}
      {view === 'overlay' && <section className="earth-stack">
        <h3>Experimental directional transitions</h3>
        <p>Shares use the same {count(result.valid_pixels)} comparable cells. Unmarked cells can still contain real change.</p>
        <div className="earth-bars">
          {transitions.map(([key, { label, color }]) => (
            <div key={key}><span>{label}</span><strong>{result.changes[key].percent.toFixed(2)}%</strong>
              <span className="earth-track" aria-hidden="true"><i style={{ width: `${result.changes[key].percent / gainLossScale * 100}%`, background: color }} /></span>
              <small>{count(result.changes[key].pixels)} cells</small></div>
          ))}
        </div>
        <p className="earth-note">Bars share a 0–{gainLossScale.toFixed(2)}% display scale.</p>
      </section>}
      <dl className="earth-metadata">
        <div><dt>Comparable</dt><dd>{count(result.valid_pixels)} of {count(total)} cells</dd></div>
        <div><dt>Excluded</dt><dd>{count(excluded)} cells</dd></div>
        <div><dt>Joint mask</dt><dd>{result.quality_mask_applied
          ? inputs.valid_mask?.name ?? 'Applied' : 'Not supplied'}</dd></div>
        <div><dt>Earlier raster</dt><dd>{inputs.before.name} · {result.input_geometry.before_dimensions.join(' × ')} px{inputs.before.date && ` · ${inputs.before.date}`}</dd></div>
        <div><dt>Later raster</dt><dd>{inputs.after.name} · {result.input_geometry.after_dimensions.join(' × ')} px{inputs.after.date && ` · ${inputs.after.date}`}</dd></div>
      </dl>
      <div className="earth-track" aria-hidden="true"><i style={{ width: `${result.valid_pixels / total * 100}%`, background: 'var(--accent)' }} /></div>
      <p className="earth-note">Comparable coverage is {(result.valid_pixels / total * 100).toFixed(2)}% of the analysis grid.</p>
      <p>{result.input_geometry.earlier_resized
        ? `The service resized the earlier raster to ${width} × ${height} px${result.input_geometry.aspect_ratio_adjusted ? ' and changed its aspect ratio' : ''}. This does not establish geographic registration.`
        : 'The service retained the earlier raster dimensions. Equal sizes do not verify geographic registration.'}</p>
      {researcher && <details className="earth-evaluation"><summary>Model artifact provenance</summary>
        <p className="earth-code">Source SHA-256 {result.model_sha256}<br />Runtime SHA-256 {result.runtime_artifact_sha256}</p></details>}
      <ScientificNotice>{limitations} Absolute earlier and later class coverage is unavailable in this response.</ScientificNotice>
      <Evaluation benchmark={result.benchmark} model={result.model_id} />
      <div className="actions">
        <Button variant="secondary" onClick={() => download('nvip-change.json', JSON.stringify(resultExport(completed), null, 2), 'application/json')}>Download JSON</Button>
        <Button variant="secondary" onClick={() => download('nvip-change.csv', resultCsv(result), 'text/csv')}>Download CSV summary</Button>
        <Button variant="secondary" onClick={() => download('nvip-change-overlay.png', result.overlay_png)}>Download land-cover overlay PNG</Button>
        {urban && <Button variant="secondary" onClick={() => download('urban-vegetation.png', urban.overlay_png)}>Download vegetation overlay PNG</Button>}
        {result.structural_overlay_png && <Button variant="secondary" onClick={() => download('visible-differences.png', result.structural_overlay_png)}>Download visible differences PNG</Button>}
        <Button variant="secondary" onClick={() => download('nvip-change-bitmask.png', result.mask_png)}>Download bitmask PNG</Button>
      </div>
      <p className="earth-note">Bitmask values use 1 for vegetation gain and 2 for vegetation loss.{layers.length > 1 && ' Water gain uses 4 and water loss uses 8. Codes can combine.'} 0 means no predicted transition and 255 means excluded.</p>
    </section>
  );
}
