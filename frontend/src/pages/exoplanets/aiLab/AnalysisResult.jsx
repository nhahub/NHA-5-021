import { Button, LoadingState } from '../../../components/common/primitives.jsx';
import { ScientificValue } from '../ScientificValues.jsx';
import { analysisExport, classifierLimits, componentLabels, fieldsByMode, imageLimits, priorityLimits, referenceComparison } from './contracts.js';

function download(completed) {
  const contents = JSON.stringify(analysisExport(completed), null, 2);
  const url = URL.createObjectURL(new Blob([contents], { type: 'application/json' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = `nvip-${completed.mode}-analysis.json`;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export default function AnalysisResult({ analysis }) {
  const completed = analysis.completed;
  const outcome = completed && (completed.mode === 'priority' ? completed.result.priority : completed.result.classification);
  return (
    <>
      <p className="sr-only" role="status" aria-atomic="true">{!analysis.pending && !analysis.error && outcome ? 'Analysis complete. ' + outcome : ''}</p>
      <ResultContent analysis={analysis} />
    </>
  );
}

function ResultContent({ analysis }) {
  if (analysis.pending) return <LoadingState message="Waiting for the scientific service…" />;
  if (analysis.error) return <p role="alert" className="analysis-error">{analysis.error} Use the Analyze button to retry.</p>;
  const completed = analysis.completed;
  if (!completed) return <section className="analysis-panel analysis-result" aria-label="Analysis output">
    <h2>Analysis output</h2><p>Submit valid inputs to view the result and its source metadata here.</p>
  </section>;
  const { mode, input, origin, candidate, result } = completed;
  const priority = mode === 'priority';
  const comparison = referenceComparison(candidate?.reference_label, result.classification);

  return (
    <section className="analysis-panel analysis-result motion-enter" data-destination={priority ? 'analytics' : mode === 'image' ? 'research' : 'exoplanets'} aria-labelledby="analysis-result">
      <h2 id="analysis-result">Analysis result</h2>
      <p className="analysis-outcome">{priority ? result.priority : result.classification}</p>
      {result.review_reason && <p>{result.review_reason}</p>}
      <dl className="exo-measurements">
        {priority ? (
          <>
            <div><dt>Score</dt><dd><ScientificValue value={result.score} unit="/ 100" /></dd></div>
            <div><dt>Evidence coverage</dt><dd><ScientificValue value={result.evidence_coverage * 100} unit="%" /></dd></div>
            <div><dt>Method</dt><dd className="exo-code">{result.method}</dd></div>
          </>
        ) : (
          <>
            <div><dt>Decision margin</dt><dd className="exo-code">{result.decision_score}</dd></div>
            <div><dt>Score type</dt><dd>{result.score_type}</dd></div>
            <div><dt>Model returned by service</dt><dd className="exo-code">{result.model}</dd></div>
          </>
        )}
      </dl>
      {priority ? (
        <>
          <h3>Rubric components</h3>
          <dl className="exo-measurements">
            {Object.entries(componentLabels).map(([key, label]) => (
              <div key={key}><dt>{label}</dt><dd><ScientificValue value={result.components[key]} unit="/ 100" />
                {result.components[key] !== null && <meter min="0" max="100" value={result.components[key]} aria-label={label} />}</dd></div>
            ))}
          </dl>
          <p>{result.interpretation}</p>
          <p>{priorityLimits}</p>
        </>
      ) : <><p>{classifierLimits}</p>{mode === 'image' && <p>{imageLimits}</p>}</>}
      <h3>Submitted input</h3>
      <p>Input origin: <strong>{origin}</strong>{origin === 'catalog-modified' && '. These edited inputs do not represent the original candidate measurements.'}</p>
      {candidate && <p>Reference context: {candidate.mission} {candidate.id}
        {candidate.disposition && <> · Source disposition: <strong>{candidate.disposition}</strong></>}
        {candidate.reference_label && <> · Reference label: <strong>{candidate.reference_label}</strong></>}
        {comparison && <> · {comparison}. This is a reference comparison, rather than independent validation.</>}</p>}
      <dl className="exo-measurements">
        {input.mission && <div><dt>Mission</dt><dd>{input.mission}</dd></div>}
        {(fieldsByMode[mode] ?? []).map(({ key, label, unit, digits }) =>
          <div key={key}><dt>{label}</dt><dd><ScientificValue value={input[key]} unit={unit} digits={digits} /></dd></div>)}
        {mode === 'image' && <div><dt>Image</dt><dd>{input.name} · {input.width} × {input.height} · {input.format}</dd></div>}
      </dl>
      {!priority && (input.mission === 'TESS' || candidate?.mission === 'TESS') &&
        <p>The released tabular evaluation reports weaker TESS performance than Kepler. See Model Evaluation for mission-specific results.</p>}
      <div className="actions"><Button variant="secondary" onClick={() => download(completed)}>Download analysis JSON</Button></div>
    </section>
  );
}
