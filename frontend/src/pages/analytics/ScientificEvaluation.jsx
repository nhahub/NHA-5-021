import { number, percent } from './analyticsData.js';

export function SatelliteReleases({ releases }) {
  return <div className="analytics-release">
    <h3>Current release evaluations</h3>
    <p>Offline test results documented on <time dateTime={releases.report.releaseDate}>{releases.report.releaseDate}</time>. The repository’s recommended release is <code>{releases.default}</code>. Water thresholds were selected on validation locations. Earlier project experiments had already used these test locations.</p>
    <ul className="analytics-model-list">{releases.releases.map(({ id, label, source, evaluation }) => <li key={id}>
      <h4>{label} · <code>{id}</code></h4>
      {evaluation ? <>
        <p>{evaluation.dataset} test split · {evaluation.pairs} pairs · {evaluation.locations} locations. RGB input {evaluation.input} × {evaluation.input}, output grid {evaluation.grid} × {evaluation.grid}. Water threshold {evaluation.waterThreshold}.</p>
        <dl><div><dt>Mean change IoU</dt><dd>{percent(evaluation.meanIou, 1)}</dd></div>
          <div><dt>Directional water precision</dt><dd>{percent(evaluation.waterPrecision, 1)}</dd></div>
          <div><dt>Directional water recall</dt><dd>{percent(evaluation.waterRecall, 1)}</dd></div>
          <div><dt>Dry-ground water false-alarm rate</dt><dd>{percent(evaluation.dryFalseAlarm, 1)}</dd></div></dl>
      </> : <p>No verified evaluation available for this release.</p>}
      <p className="analytics-source"><code>{source.path}</code></p>
    </li>)}</ul>
    <details className="analytics-provenance">
      <summary>Evaluation definitions and limits</summary>
      <p>Mean IoU averages spatial intersection over union across four change directions. Precision divides correctly located and directed water flags by all water flags. Recall divides correctly located and directed flags by labeled water changes. Dry-ground false alarms use cells labeled dry on both dates. Masks exclude invalid pixels. The reference has no atmospheric quality raster. Results describe this test set and cannot establish the accuracy of a new upload.</p>
      <p className="analytics-source"><code>{releases.evidence.path}</code></p>
    </details>
  </div>;
}

export function ClassifierEvidence({ release }) {
  return <div className="analytics-release">
    <h3>Offline exoplanet classifier evaluation</h3>
    <p>Artifact <code>{release.version}</code> · held-out mission-and-star split from the Bronze labeled catalog. The tabular classifier uses transit features with missing or invalid inputs excluded. The visual classifier uses normalized, phase-folded light-curve plots from the historical sample. Their evaluated cohorts differ.</p>
    <ul className="analytics-model-list">{release.models.map(({ id, method, evaluation }) => <li key={id}>
      <h4>{id === 'tabular' ? 'Transit features' : 'Light-curve images'}</h4>
      {evaluation ? <p><code>{method}</code> · {number(evaluation.n)} signals from {number(evaluation.stars)} stars · Accuracy {percent(evaluation.accuracy, 1)} · Balanced accuracy {percent(evaluation.balancedAccuracy, 1)}.</p>
        : <p>No verified evaluation available for this release.</p>}
    </li>)}</ul>
    <p>Accuracy is the fraction of reference labels matched. Balanced accuracy averages class recalls. The visual TESS test has two positive examples and zero negative examples. The manifest supplies no evaluation date.</p>
    <p className="analytics-source"><code>{release.source.path}</code></p>
  </div>;
}
