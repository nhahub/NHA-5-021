import { useEffect, useRef, useState } from 'react';
import { barTrace, number, percent } from './analyticsData.js';
import { chartFont, chartSeries } from '../../features/accessibility/charts.js';
import { useAccessibility } from '../../features/accessibility/context.js';

export default function AnalyticsChart({ title, series, axis, asPercent = false, description }) {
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
        const traces = series.map((item, index) => {
          const { color, pattern } = chartSeries(token, index, item.color);
          const fill = chart_palette === 'default' ? token(item.color) : color;
          const trace = barTrace(item, asPercent, fill);
          trace.marker.pattern = { shape: pattern, fgcolor: token('--midnight') };
          return trace;
        });
        const longest = Math.max(...series[0].points.map(({ label }) => label.length));
        const draw = plotly.newPlot(node, traces, {
          height: Math.max(210, 70 + series[0].points.length * (series.length > 1 ? 37 : 25)),
          margin: { l: Math.max(62, longest * 6.5), r: 17, t: 12, b: 56 },
          paper_bgcolor: token('--midnight'), plot_bgcolor: token('--midnight'),
          font: chartFont(token),
          barmode: 'group', showlegend: false,
          xaxis: { title: { text: axis }, rangemode: 'tozero', gridcolor: token('--orbital-border'), fixedrange: true,
            ticksuffix: asPercent ? '%' : '', zeroline: false },
          yaxis: { autorange: 'reversed', type: 'category', fixedrange: true, automargin: true },
        }, { staticPlot: false, displayModeBar: false, displaylogo: false, scrollZoom: false });
        const observer = typeof ResizeObserver === 'function' ? new ResizeObserver(() => {
          if (node.clientWidth) plotly.Plots.resize(node).catch(() => {});
        }) : null;
        cleanup = () => {
          observer?.disconnect();
          Promise.resolve(draw).catch(() => {}).then(() => plotly.purge(node));
        };
        // Rendered SVG is supplementary. The table exposes every value and denominator.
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
  }, [series, axis, asPercent, chart_palette, high_contrast, text_scale]);

  return (
    <figure className="analytics-chart">
      <figcaption><h3>{title}</h3></figcaption>
      <p>{description ?? series.map(({ name, points }) => {
        const peak = Math.max(...points.map(({ count }) => count));
        const leading = points.filter(({ count }) => count === peak);
        return name + ' · ' + number(points[0].denominator) + ' source records. Largest displayed ' +
          (leading.length === 1 ? 'category: ' : 'categories: ') + leading.map(({ label }) => label).join(', ') +
          ' (' + number(peak) + ' each).';
      }).join(' ')}</p>
      {series.length > 1 && <ul className="analytics-legend">{series.map(({ name, color }, index) =>
        <li key={name}><span className={index ? 'chart-hatched' : undefined}
          style={{ backgroundColor: chart_palette === 'default' ? 'var(' + color + ')' : `var(--chart-${index + 1})` }}
          aria-hidden="true" />{name}</li>)}</ul>}
      {failed && <p>The plot is unavailable. Exact values are in the table.</p>}
      <div className="scientific-chart-scroll" role="region" tabIndex={0} aria-label={title + ' visual plot'} hidden={failed}>
        <div className="analytics-plot" ref={graph} aria-hidden="true" />
      </div>
      <details className="analytics-chart-table">
        <summary>View exact values</summary>
        <div className="analytics-table-scroll" tabIndex={0} role="region" aria-label={title + ' exact values'}>
        <table className="analytics-table">
          <caption>{title}</caption>
          <thead><tr><th scope="col">Category</th><th scope="col">Series</th><th scope="col">Count</th><th scope="col">Total</th>
            {asPercent && <th scope="col">Share</th>}</tr></thead>
          <tbody>{series.flatMap(({ name, points }) => points.map(({ label, count, denominator }) =>
            <tr key={name + ':' + label}><th scope="row">{label}</th><td>{name}</td><td>{number(count)}</td>
              <td>{number(denominator)}</td>{asPercent && <td>{percent(count, denominator)}</td>}</tr>))}</tbody>
        </table>
        </div>
      </details>
    </figure>
  );
}
