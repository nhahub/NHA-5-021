import { useEffect, useRef, useState } from 'react';
import { Orbit } from 'lucide-react';
import AnalyticsChart from './AnalyticsChart.jsx';
import { countSeries, number } from './analyticsData.js';
import { chartFont, chartSeries } from '../../features/accessibility/charts.js';
import { useAccessibility } from '../../features/accessibility/context.js';

function NeowsScatterPlot({ approaches }) {
  const graph = useRef(null);
  const [failed, setFailed] = useState(false);
  const { preferences: { chart_palette, high_contrast, text_scale } } = useAccessibility();

  useEffect(() => {
    const node = graph.current;
    let active = true;
    let cleanup;
    async function render() {
      try {
        const { default: plotly } = await import('plotly.js-basic-dist-min');
        if (!active) return;
        const style = getComputedStyle(node);
        const token = (key) => style.getPropertyValue(key).trim();
        const safeColor = chartSeries(token, 1, '--celestial-blue').color;
        const hazardColor = chart_palette === 'default' ? token('--error') : chartSeries(token, 0, '--error').color;

        const nonHaz = approaches.filter((a) => !a.hazardous);
        const haz = approaches.filter((a) => a.hazardous);
        const toTrace = (items, name, color, symbol) => ({
          name,
          type: 'scatter',
          mode: 'markers',
          x: items.map((i) => i.missLunar),
          y: items.map((i) => i.velocityKmS),
          text: items.map((i) => `${i.name} (${i.date})<br>Avg diameter: ${i.diameterAvgM.toFixed(1)} m<br>Miss: ${i.missLunar.toFixed(1)} LD · Speed: ${i.velocityKmS.toFixed(2)} km/s`),
          hovertemplate: '%{text}<extra>%{fullData.name}</extra>',
          marker: {
            color,
            symbol,
            size: items.map((i) => Math.max(8, Math.min(26, 6 + Math.sqrt(i.diameterAvgM) * 0.85))),
            line: { width: 1, color: token('--deep-space') },
          },
        });
        const traces = [
          toTrace(nonHaz, 'Non-hazardous approach', safeColor, 'circle'),
          ...(haz.length ? [toTrace(haz, 'Potentially hazardous', hazardColor, 'diamond')] : []),
        ];
        const draw = plotly.newPlot(node, traces, {
          height: 330,
          margin: { l: 58, r: 20, t: 16, b: 54 },
          paper_bgcolor: token('--midnight'),
          plot_bgcolor: token('--midnight'),
          font: chartFont(token),
          legend: { orientation: 'h', y: 1.12 },
          xaxis: { title: { text: 'Miss distance (lunar distances, LD)' }, gridcolor: token('--orbital-border'), zeroline: false },
          yaxis: { title: { text: 'Relative velocity (km/s)' }, gridcolor: token('--orbital-border'), zeroline: false },
        }, { staticPlot: false, displayModeBar: false, displaylogo: false, scrollZoom: false });
        const observer = typeof ResizeObserver === 'function' ? new ResizeObserver(() => {
          if (node.clientWidth) plotly.Plots.resize(node).catch(() => {});
        }) : null;
        cleanup = () => {
          observer?.disconnect();
          Promise.resolve(draw).catch(() => {}).then(() => plotly.purge(node));
        };
        await draw;
        if (active) {
          setFailed(false);
          observer?.observe(node);
        }
      } catch {
        if (active) setFailed(true);
      }
    }
    void render();
    return () => { active = false; cleanup?.(); };
  }, [approaches, chart_palette, high_contrast, text_scale]);

  return (
    <figure className="analytics-chart">
      <figcaption><h3>Close-approach miss distance vs. relative velocity</h3></figcaption>
      <p>
        Each marker represents one close-approach row ({approaches.length} rows). Marker size scales with
        estimated average diameter (meters); diamonds denote potentially hazardous classifications.
      </p>
      {failed && <p>The scatter plot is unavailable. Exact measurements appear in the table below.</p>}
      <div className="scientific-chart-scroll" role="region" tabIndex={0} aria-label="NeoWs miss distance vs velocity plot" hidden={failed}>
        <div className="analytics-plot" ref={graph} aria-hidden="true" />
      </div>
      <details className="analytics-chart-table">
        <summary>View all {approaches.length} NeoWs close-approach records</summary>
        <div className="analytics-table-scroll" tabIndex={0} role="region" aria-label="NeoWs close-approach records">
          <table className="analytics-table">
            <caption>Historical close-approach observations (each row is one Earth close approach)</caption>
            <thead>
              <tr>
                <th scope="col">Object</th>
                <th scope="col">NEO ID</th>
                <th scope="col">Approach date</th>
                <th scope="col">Avg diameter (m)</th>
                <th scope="col">Velocity (km/s)</th>
                <th scope="col">Miss distance (LD)</th>
                <th scope="col">Hazardous</th>
              </tr>
            </thead>
            <tbody>
              {approaches.map((row) => (
                <tr key={`${row.id}-${row.date}-${row.missKm}`}>
                  <th scope="row">{row.name}</th>
                  <td><code>{row.id}</code></td>
                  <td>{row.date}</td>
                  <td>{row.diameterAvgM.toFixed(1)}</td>
                  <td>{row.velocityKmS.toFixed(2)}</td>
                  <td>{row.missLunar.toFixed(1)}</td>
                  <td>{row.hazardous ? 'Yes' : 'No'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}

export default function NeowsAnalytics({ neows, researcher }) {
  const dates = Object.keys(neows.approachesByDate);
  const counts = Object.values(neows.approachesByDate);

  return (
    <section className="analytics-section" id="neows-objects" aria-labelledby="neows-heading">
      <h2 id="neows-heading"><Orbit aria-hidden="true" size={23} /> Near-Earth Objects (NASA NeoWs)</h2>
      <p>
        Cleaned 7-day historical close-approach sample ({neows.dateRange.start} to {neows.dateRange.end}).
        NeoWs rows represent individual close-approach events; a single asteroid identifier can appear across multiple rows.
      </p>

      <dl className="analytics-metrics">
        <div><dt>Close-approach rows</dt><dd>{number(neows.approachRecords)}</dd></div>
        <div><dt>Distinct NEO reference IDs</dt><dd>{number(neows.distinctNeoIds)}</dd></div>
        <div><dt>Potentially hazardous approaches</dt><dd>{number(neows.hazardousCount)}</dd></div>
        <div><dt>Sentry-flagged approaches</dt><dd>{number(neows.sentryCount)}</dd></div>
      </dl>

      <div className="analytics-route-grid">
        <NeowsScatterPlot approaches={neows.approaches} />
        <AnalyticsChart
          title="Close approaches per day"
          axis="Close-approach rows"
          series={[countSeries('NeoWs sample', dates, counts, neows.approachRecords, '--analytics')]}
          description={`Daily close-approach distribution across the ${dates.length}-day prepared sample (${neows.approachRecords} total rows).`}
        />
      </div>

      {researcher && (
        <details className="analytics-provenance" open>
          <summary>NeoWs sample range and unit notes</summary>
          <p>
            Estimated diameter (avg): {neows.diameterAvgM.min?.toFixed(1)} – {neows.diameterAvgM.max?.toFixed(1)} m
            (median {neows.diameterAvgM.median?.toFixed(1)} m). Relative velocity: {neows.velocityKmS.min?.toFixed(2)} –{' '}
            {neows.velocityKmS.max?.toFixed(2)} km/s. Miss distance: {neows.missLunar.min?.toFixed(1)} –{' '}
            {neows.missLunar.max?.toFixed(1)} lunar distances (1 LD ≈ 384,400 km). This is a historical snapshot, not a live feed.
          </p>
        </details>
      )}
      <p className="analytics-source"><code>{neows.source.path}</code></p>
    </section>
  );
}

