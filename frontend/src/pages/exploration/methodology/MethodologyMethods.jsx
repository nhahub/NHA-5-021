import { percent, number } from '../../analytics/analyticsData.js';
import { snapshot } from './evidence.js';

export function MethodologyMethods({ researcher }) {
  const { exoplanetModels, priority, earth } = snapshot;
  return <>
    <div className="methods-card-grid">
      <article className="methods-panel">
        <h3>Exoplanet classifiers</h3>
        <p>The transit-feature classifier accepts a mission, period in days, duration in hours and depth in ppm. It validates positive inputs, transforms the values and transit duty cycle, and uses a radial-basis SVM. The image classifier accepts a canonical 96 × 64 grayscale PNG of a normalized, phase-folded transit.</p>
        <p>Both return a transit class and an uncalibrated decision score. Astronomical confirmation requires separate evidence. The visual TESS test contains two positive examples and zero negatives.</p>
        <dl className="methods-values">
          <div><dt>Artifact</dt><dd><code>{exoplanetModels.version}</code></dd></div>
          {exoplanetModels.models.map(({ id, method, evaluation }) => <div key={id}>
            <dt>{id === 'tabular' ? 'Transit feature test' : 'Transit image test'}</dt>
            <dd>{evaluation ? <>{method} · {number(evaluation.n)} signals · {percent(evaluation.accuracy, 1)} accuracy</> : 'No verified evaluation available'}</dd>
          </div>)}
        </dl>
        {researcher && <p>Canonical image features use normalized flux by segment and binned flux near transit. The held-out split groups mission and star. The release manifest records artifact hashes.</p>}
      </article>
      <article className="methods-panel">
        <h3>Research follow-up rubric</h3>
        <p><code>{priority.method}</code> applies fixed weights to small radius ({percent(priority.weights.small_radius, 1)}), moderate irradiation ({percent(priority.weights.moderate_irradiation, 1)}), transit depth ({percent(priority.weights.transit_depth, 1)}) and host brightness ({percent(priority.weights.host_brightness, 1)}).</p>
        <p>The service returns a score, evidence coverage and a priority category. Radius and irradiation are required, with at least {percent(priority.minimumCoverage, 1)} of evidence weight. High priority starts at {priority.highThreshold} out of 100. The score is a triage rubric and carries no habitability probability.</p>
        {researcher && <p>Inputs include Earth radii, Earth-relative flux, ppm and mission-native magnitude. Coverage is summed available weight. The weights have no prospective validation against follow-up outcomes.</p>}
      </article>
      <article className="methods-panel">
        <h3>Research evidence and citations</h3>
        <p>The corpus preserves source identity, rights notes, page or paragraph locators, and SHA-256 checksums. Citation formatting requires attributable metadata while keeping draft questions separate from evidence passages.</p>
        <p>Ask NVIP supports multi-turn follow-up questions grounded in curated passages and speaks answers aloud when requested. Scientific Literature provides standalone reference search alongside live Crossref publication lookup.</p>
      </article>
      <article className="methods-panel">
        <h3>Deterministic browser &amp; snapshot analytics</h3>
        <p>Browser Web Workers decode user CSV and Apache Parquet files, apply measurement-specific filters, calculate descriptive statistics and pairwise Pearson correlation, and generate charts using explicit rules.</p>
        <p>Scientific Analytics displays precomputed multi-domain cohorts (Kepler, TESS, Confirmed Planets, NeoWs, DONKI, Earth, and Research) while keeping Dashboard Builder strictly local to your browser tab.</p>
      </article>
    </div>
    <article className="methods-panel methods-satellite">
      <h3>Satellite change detection</h3>
      <p>Choose two images of the same area in date order. The service can resize images and check alignment. You can mask unusable pixels. The model estimates vegetation gain and loss. Water change remains inconclusive, and visible differences alone cannot establish construction or demolition.</p>
      <p>Low offline overlap limits interpretation to exploratory inspection. Predicted masks require human review and independent evidence for scientific confirmation.</p>
      <div className="methods-table-wrap" tabIndex={0} role="region" aria-label="Scrollable satellite evaluation table">
        <table className="methods-table">
          <caption>Historical DynamicEarthNet test results by release</caption>
          <thead><tr><th scope="col">Release</th><th scope="col">Test pairs</th><th scope="col">Mean change IoU</th><th scope="col">Water threshold</th></tr></thead>
          <tbody>
            <tr><th scope="row">{earth.benchmark.model} · historical</th><td>{earth.benchmark.pairs}</td><td>{percent(earth.benchmark.meanIou, 1)}</td><td>Original rule</td></tr>
            {earth.modelReleases.releases.map(({ id, evaluation }) => <tr key={id}>
              <th scope="row">{id}{id === earth.modelReleases.default ? ' · historical default' : ''}</th>
              {evaluation ? <><td>{evaluation.pairs}</td><td>{percent(evaluation.meanIou, 1)}</td><td>{evaluation.waterThreshold}</td></>
                : <td colSpan={3}>No verified evaluation available for this release.</td>}
            </tr>)}
          </tbody>
        </table>
      </div>
      <p>Each displayed evaluation uses its own model release and a held-out pair cohort from ten locations. Mean IoU averages spatial overlap across four change directions. Offline results leave the performance of new uploads unverified.</p>
      {researcher && <p>See the release manifests for ONNX artifact identity and the evaluation report for validation selection, resize grids and invalid-pixel handling.</p>}
    </article>
  </>;
}
