import { useEffect, useRef, useState } from 'react';
import { Flame } from 'lucide-react';
import AnalyticsChart from './AnalyticsChart.jsx';
import { countSeries, number } from './analyticsData.js';
import { chartFont, chartSeries } from '../../features/accessibility/charts.js';
import { useAccessibility } from '../../features/accessibility/context.js';

function DonkiTimelinePlot({ events }) {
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
        const riseColor = chartSeries(token, 0, '--analytics').color;
        const decayColor = chartSeries(token, 1, '--celestial-blue').color;
        const labels = events.map((e) => `${e.classType} (${e.beginTime.slice(5, 16)})`);
        const rise = events.map((e) => e.riseTimeMin ?? 0);
        const decay = events.map((e) => Math.max(0, (e.durationMin ?? 0) - (e.riseTimeMin ?? 0)));

        const traces = [
          {
            name: 'Rise time (begin → peak)',
            type: 'bar',
            orientation: 'h',
            x: rise,
            y: labels,
            marker: { color: riseColor },
            hovertemplate: '%{y}<br>Rise: %{x} min<extra>Rise time</extra>',
          },
          {
            name: 'Decay time (peak → end)',
            type: 'bar',
            orientation: 'h',
            x: decay,
            y: labels,
            marker: { color: decayColor, pattern: { shape: '/', fgcolor: token('--midnight') } },
            hovertemplate: '%{y}<br>Decay: %{x} min<extra>Decay time</extra>',
          },
        ];

        const draw = plotly.newPlot(node, traces, {
          height: 340,
          margin: { l: 138, r: 18, t: 24, b: 54 },
          paper_bgcolor: token('--midnight'),
          plot_bgcolor: token('--midnight'),
          font: chartFont(token),
          barmode: 'stack',
          legend: { orientation: 'h', y: 1.12 },
          xaxis: { title: { text: 'Flare duration (minutes)' }, gridcolor: token('--orbital-border'), zeroline: false },
          yaxis: { autorange: 'reversed', type: 'category', automargin: true },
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
  }, [events, chart_palette, high_contrast, text_scale]);

  return (
    <figure className="analytics-chart">
      <figcaption><h3>Solar flare rise and decay durations (minutes)</h3></figcaption>
      <p>
        Compares rise time (begin to peak) against decay time (peak to end) for all {events.length} historical flare
        events recorded by GOES-P EXIS (1.0–8.0 Å).
      </p>
      {failed && <p>The duration chart is unavailable. Exact values appear in the event table.</p>}
      <div className="scientific-chart-scroll" role="region" tabIndex={0} aria-label="DONKI solar flare durations plot" hidden={failed}>
        <div className="analytics-plot" ref={graph} aria-hidden="true" />
      </div>
      <details className="analytics-chart-table">
        <summary>View all {events.length} DONKI flare events</summary>
        <div className="analytics-table-scroll" tabIndex={0} role="region" aria-label="DONKI flare event table">
          <table className="analytics-table">
            <caption>Historical cleaned DONKI solar flare events (n = {events.length})</caption>
            <thead>
              <tr>
                <th scope="col">Class</th>
                <th scope="col">Begin (UTC)</th>
                <th scope="col">Rise / Duration (min)</th>
                <th scope="col">Peak flux (W/m²)</th>
                <th scope="col">Location / AR</th>
                <th scope="col">Linked CME</th>
              </tr>
            </thead>
            <tbody>
              {events.map((ev) => (
                <tr key={ev.id}>
                  <th scope="row">{ev.classType}</th>
                  <td>{ev.beginTime}</td>
                  <td>{ev.riseTimeMin} / {ev.durationMin}</td>
                  <td>{ev.peakFluxWm2?.toExponential(1) ?? 'N/A'}</td>
                  <td>{ev.sourceLocation} {ev.activeRegion ? `· AR ${ev.activeRegion}` : ''}</td>
                  <td>{ev.hasCme ? 'Yes' : 'No'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}

export default function DonkiAnalytics({ donki, researcher }) {
  const classes = Object.keys(donki.classCounts);
  const counts = Object.values(donki.classCounts);

  return (
    <section className="analytics-section" id="donki-weather" aria-labelledby="donki-heading">
      <h2 id="donki-heading"><Flame aria-hidden="true" size={23} /> Space Weather — Solar Flares (NASA DONKI)</h2>
      <p>
        Cleaned historical sample of {number(donki.records)} solar flare events observed between{' '}
        {donki.dateRange.start} and {donki.dateRange.end}. Because this prepared dataset contains {donki.records} events,
        distributions reflect this small sample window rather than seasonal solar cycle rates.
      </p>

      <dl className="analytics-metrics">
        <div><dt>Prepared flare events</dt><dd>{number(donki.records)}</dd></div>
        <div><dt>CME-linked flares</dt><dd>{donki.cmeLinkedCount} / {donki.records}</dd></div>
        <div><dt>Distinct active regions</dt><dd>{number(donki.distinctActiveRegions)}</dd></div>
        <div><dt>Median duration (min)</dt><dd>{donki.durationMin.median ?? 'N/A'}</dd></div>
      </dl>

      <div className="analytics-route-grid">
        <DonkiTimelinePlot events={donki.events} />
        <AnalyticsChart
          title="Flare class distribution (GOES scale)"
          axis="Event count"
          series={[countSeries('DONKI sample', classes.map((c) => `Class ${c}`), counts, donki.records, '--warning')]}
          description={`GOES soft X-ray class breakdown across the ${donki.records} prepared DONKI flare records (${classes.map((c, i) => `Class ${c}: ${counts[i]}`).join(', ')}).`}
        />
      </div>

      {researcher && (
        <details className="analytics-provenance" open>
          <summary>Space-weather sample notes and instrument attribution</summary>
          <p>
            Duration range: {donki.durationMin.min}–{donki.durationMin.max} min (rise time {donki.riseTimeMin.min}–{donki.riseTimeMin.max} min).
            All {donki.records} records originate from GOES-P EXIS (1.0–8.0 Å) flare alerts curated in the cleaned DONKI table.
          </p>
        </details>
      )}
      <p className="analytics-source"><code>{donki.source.path}</code></p>
    </section>
  );
}
