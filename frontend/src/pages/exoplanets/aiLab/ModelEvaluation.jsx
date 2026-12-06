import { useState } from 'react';
import { Button, ErrorState, LoadingState } from '../../../components/common/primitives.jsx';
import { missions } from '../catalogApi.js';
import { useCatalogRequest } from '../useCatalogRequest.js';
import { analyzeError, loadHealth, loadMetrics } from './analysisApi.js';
import { classifierLimits, imageLimits, priorityLimits } from './contracts.js';
import { evaluationRow } from './validation.js';

const columns = [['accuracy', 'Accuracy'], ['balanced', 'Balanced accuracy'], ['precision', 'Precision'],
  ['recall', 'Recall'], ['f1', 'F1'], ['fpr', 'False-positive rate'], ['fnr', 'False-negative rate']];
const percent = (value) => value === null ? 'Unavailable' : `${(value * 100).toFixed(2)}%`;

function EvaluationTable({ title, model }) {
  const rows = [['Overall', model?.test], ...missions.map((mission) => [mission, model?.test_by_mission?.[mission]])]
    .flatMap(([label, value]) => {
      const row = evaluationRow(value);
      return row ? [{ label, ...row }] : [];
    });
  return (
    <section className="analysis-stack">
      <h3>{title}{typeof model?.method === 'string' && <> · <span className="exo-code">{model.method}</span></>}</h3>
      {rows.length === 0 ? <p>No valid evaluation rows are available for this model.</p> : (
        <div className="exo-table-scroll" tabIndex={0} role="region" aria-label={`Scrollable ${title} evaluation`}>
          <table className="exo-table analysis-eval">
            <caption>{title} held-out test results</caption>
            <thead><tr><th scope="col">Test set</th><th scope="col">Samples</th>
              {columns.map(([key, label]) => <th key={key} scope="col">{label}</th>)}
              <th scope="col">Confusion matrix<br /><small>TN, FP / FN, TP</small></th>
            </tr></thead>
            <tbody>{rows.map((row) => (
              <tr key={row.label}><th scope="row">{row.label}</th><td>{row.n.toLocaleString('en-US')}</td>
                {columns.map(([key]) => <td key={key}>{percent(row[key])}</td>)}
                <td>{row.matrix ? row.matrix.map((pair) => pair.join(', ')).join(' / ') : 'Unavailable'}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
      {title === 'Image classifier' && rows.some((row) => row.label === 'TESS' && row.matrix?.[0].every((count) => count === 0)) &&
        <p>The TESS image evaluation contains no negative reference examples. Its false-positive rate is unavailable.</p>}
    </section>
  );
}

export default function ModelEvaluation({ researcher }) {
  const [open, setOpen] = useState(false);
  const metrics = useCatalogRequest(loadMetrics, open ? 'metrics' : null);
  const health = useCatalogRequest(loadHealth, open ? 'health' : null);
  const manifest = metrics.data;
  const valid = typeof manifest?.version === 'string' && manifest.version.trim() && manifest.models &&
    typeof manifest.models === 'object' && !Array.isArray(manifest.models);
  const versionMismatch = valid && typeof health.data?.version === 'string' && health.data.version !== manifest.version;

  return (
    <section className="analysis-panel" aria-labelledby="analysis-evaluation">
      <h2 id="analysis-evaluation">Model Evaluation and Scientific Limitations</h2>
      <p>{classifierLimits} No prospective validation of unresolved candidates is established.</p>
      {researcher && <><p>{imageLimits}</p><p>{priorityLimits}</p></>}
      <Button variant="secondary" aria-expanded={open} aria-controls="analysis-metrics"
        onClick={() => setOpen(!open)}>{open ? 'Hide live evaluation' : 'Show live evaluation'}</Button>
      <div id="analysis-metrics" className="analysis-stack" hidden={!open}>
        {open && (
          <>
            {metrics.loading && <LoadingState message="Loading the release manifest…" />}
            {metrics.error && <ErrorState message={analyzeError(metrics.error)} onRetry={metrics.retry} />}
            {health.error && <ErrorState message="Live service availability could not be confirmed." onRetry={health.retry} />}
            {health.data && <p>Service release: <strong>{typeof health.data.version === 'string' ? health.data.version : 'Unavailable'}</strong>.
              {' '}Loaded classifiers: {(researcher ? ['tabular', 'visual'] : ['tabular']).filter((name) => Array.isArray(health.data.models) && health.data.models.includes(name)).join(', ') || 'Unavailable'}.</p>}
            {metrics.data !== undefined && !valid && <ErrorState message="Evaluation metadata is unavailable or malformed." onRetry={metrics.retry} />}
            {versionMismatch && <p role="alert">The service and evaluation manifest report different releases. Evaluation values are withheld.</p>}
            {valid && !versionMismatch && (
              <>
                <p>Evaluation source: live release manifest <span className="exo-code">{manifest.version}</span>. These results describe the released test sets.</p>
                {researcher && <p>F1 is calculated from precision and recall. Error rates use the supplied confusion counts. Metrics with unavailable denominators remain unavailable.</p>}
                <EvaluationTable title="Transit feature classifier" model={manifest.models.tabular} />
                {researcher && <EvaluationTable title="Image classifier" model={manifest.models.visual} />}
              </>
            )}
          </>
        )}
      </div>
    </section>
  );
}
