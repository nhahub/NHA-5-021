import { useEffect, useMemo, useRef, useState } from 'react';
import { Button } from '../../../components/common/primitives.jsx';
import DataTable from '../../../components/common/DataTable.jsx';
import { chartModel, plotText } from './chartPresentation.js';
import { downloadLocal } from './exports.js';
import { chartFont, chartSeries } from '../../../features/accessibility/charts.js';
import { useAccessibility } from '../../../features/accessibility/context.js';

export default function GeneratedChart({ spec, config, names }) {
  const { preferences: { chart_palette, high_contrast, text_scale } } = useAccessibility();
  const graph = useRef(null);
  const queue = useRef(Promise.resolve());
  const [failed, setFailed] = useState(false);
  const [rendered, setRendered] = useState(null);
  const [exportModel, setExportModel] = useState(null);
  const [exportError, setExportError] = useState('');
  const exportRequest = useRef(null);
  const model = useMemo(() => chartModel(spec, names, config), [spec, names, config]);
  const exporting = exportModel === model;
  const title = config?.title?.trim() || model.title;

  useEffect(() => {
    let live = true;
    let plotly, observer;
    const node = graph.current;
    queue.current = queue.current.then(async () => {
      try {
        if (!live) return;
        ({ default: plotly } = await import('plotly.js-basic-dist-min'));
        if (!live) return;
        const tokens = getComputedStyle(node);
        const color = (key) => tokens.getPropertyValue(key).trim();
        const traces = model.traces.map((trace, i) => {
          const appearance = chartSeries(color, i);
          return { ...trace, marker: { color: appearance.color, size: 6,
            ...(trace.type === 'bar' ? { pattern: { shape: appearance.pattern, fgcolor: color('--midnight') } }
              : { symbol: appearance.symbol }) } };
        });
        await plotly.newPlot(node, traces, {
          autosize: true, height: 320, margin: { l: 55, r: 12, t: 16, b: 58 },
          paper_bgcolor: color('--midnight'), plot_bgcolor: color('--midnight'),
          font: chartFont(color),
          barmode: 'group', showlegend: Boolean(model.legend), dragmode: 'zoom',
          xaxis: { title: { text: plotText(model.x) }, automargin: true, type: model.date ? 'date' : undefined,
            tickformat: model.dateOnly ? '%Y-%m-%d' : undefined },
          yaxis: { title: { text: plotText(model.y) }, automargin: true, gridcolor: color('--orbital-border') },
        }, { displayModeBar: false, displaylogo: false, scrollZoom: false });
        if (!live) return;
        if (typeof ResizeObserver === 'function') {
          observer = new ResizeObserver(() => { if (node.clientWidth) plotly.Plots.resize(node).catch(() => {}); });
          observer.observe(node);
        }
        setFailed(false);
        setRendered(model);
      } catch {
        if (live) setFailed(true);
      }
    });
    return () => {
      live = false;
      exportRequest.current = null;
      observer?.disconnect();
      queue.current = queue.current.then(() => { if (plotly) plotly.purge(node); }).catch(() => {});
    };
  }, [model, chart_palette, high_contrast, text_scale]);

  async function resetView() {
    try {
      const { default: plotly } = await import('plotly.js-basic-dist-min');
      if (graph.current) await plotly.relayout(graph.current, { 'xaxis.autorange': true, 'yaxis.autorange': true });
    } catch {
      // Chart data remains available in the table.
    }
  }

  async function exportPng() {
    if (rendered !== model || failed || exporting) return;
    setExportError('');
    setExportModel(model);
    const node = graph.current;
    const request = {};
    exportRequest.current = request;
    try {
      const figure = { data: node.data, layout: { ...node.layout, title: { text: plotText(title) },
        margin: { ...node.layout.margin, t: 60 } } };
      const { default: plotly } = await import('plotly.js-basic-dist-min');
      const image = await plotly.toImage(figure, { format: 'png', width: Math.min(1200, Math.max(640, node.clientWidth)), height: 420 });
      if (exportRequest.current !== request || !node.isConnected) return;
      const bytes = Uint8Array.from(atob(image.slice(image.indexOf(',') + 1)), (char) => char.charCodeAt(0));
      downloadLocal(new Blob([bytes], { type: 'image/png' }), 'nvip-chart.png');
    } catch {
      if (exportRequest.current === request) setExportError('The chart image could not be downloaded. Try again after the chart finishes rendering.');
    } finally {
      if (exportRequest.current === request) {
        exportRequest.current = null;
        setExportModel(null);
      }
    }
  }

  return (
    <figure className="analytics-chart generated-chart">
      <figcaption><h3>{title}</h3></figcaption>
      <p>{spec.reason}</p>
      <p>Horizontal axis: {model.x}. Vertical axis: {model.y}.</p>
      <p>{spec.points ? 'Showing ' + spec.points.length.toLocaleString() + ' of ' + spec.count.toLocaleString() + ' paired observations.' :
        'Cohort: ' + spec.count.toLocaleString() + ' observations.'}</p>
      {spec.omitted > 0 && <p>{spec.omitted} {spec.kind === 'quality' ? 'columns' : 'categories'} {spec.kind === 'frequency' ? 'combined in the remainder.' : 'omitted from the display cap.'}</p>}
      {failed && <p>The plot is unavailable. Its values remain available below.</p>}
      <div className="scientific-chart-scroll" role="region" tabIndex={0} aria-label={title + ' visual plot'} hidden={failed}>
        <div className="analytics-plot" ref={graph} aria-hidden="true" />
      </div>
      <div className="actions">
        <Button variant="secondary" disabled={failed || rendered !== model} onClick={resetView}>Reset view</Button>
        <Button variant="secondary" disabled={failed || rendered !== model || exporting} onClick={exportPng}>{exporting ? 'Preparing PNG…' : 'Download chart PNG'}</Button>
      </div>
      {exportError && <p role="alert">{exportError}</p>}
      <details className="analytics-chart-table">
        <summary>{spec.points ? 'View displayed observations' : 'View exact chart values'}</summary>
        <DataTable caption={title} headers={model.headers} rows={model.rows} />
      </details>
    </figure>
  );
}
