import { useEffect, useRef, useState } from 'react';
import Plotly from 'plotly.js-basic-dist-min';
import { Button } from '../../../components/common/primitives.jsx';

export default function ScientificPlot({ points, marker, xLabel, yLabel, description, uncertainties = false, synthetic = false }) {
  const graph = useRef(null);
  const queue = useRef(Promise.resolve());
  const [failed, setFailed] = useState(false);
  const [exportFailed, setExportFailed] = useState(false);

  useEffect(() => {
    const node = graph.current;
    const observer = new ResizeObserver(() => {
      if (node._fullLayout && node.clientWidth) Plotly.Plots.resize(node).catch(() => {});
    });
    observer.observe(node);
    return () => {
      observer.disconnect();
      queue.current = queue.current.then(() => Plotly.purge(node));
    };
  }, []);

  useEffect(() => {
    const node = graph.current;
    let active = true;
    queue.current = queue.current.then(async () => {
      if (!active) return;
      try {
        const style = getComputedStyle(node);
        const color = (token) => style.getPropertyValue(token).trim();
        const traces = [{
          type: 'scatter', mode: synthetic ? 'lines' : 'markers',
          x: points.map((point) => point.x), y: points.map((point) => point.y),
          marker: { color: color('--celestial-blue'), size: 5 },
          line: { color: color('--celestial-blue'), width: 2 },
          error_y: { visible: uncertainties, array: points.map((point) => point.error ?? null), color: color('--cosmic-dust') },
          customdata: points.map((point) => point.error ?? null),
          hovertemplate: '%{x:.12g}<br>Flux %{y:.12g}' + (uncertainties ? '<br>Uncertainty %{customdata:.8g}' : '') + '<extra></extra>',
        }];
        if (marker) traces.push({ type: 'scatter', mode: 'markers', x: [marker.x], y: [marker.y],
          marker: { color: color('--analytics'), size: 10 }, hoverinfo: 'skip' });
        const axis = { automargin: true, gridcolor: color('--orbital-border'), zerolinecolor: color('--orbital-border') };
        await Plotly.react(node, traces, {
          autosize: true, height: 400, margin: { t: 20, r: 22, b: 58, l: 72 },
          paper_bgcolor: color('--midnight'), plot_bgcolor: color('--midnight'),
          font: { color: color('--starlight'), family: color('--font-mono') },
          dragmode: 'zoom', uirevision: `${xLabel}:${yLabel}`, showlegend: false,
          xaxis: { ...axis, title: { text: xLabel } },
          yaxis: { ...axis, title: { text: yLabel } },
        }, { displayModeBar: false, displaylogo: false });
        if (active) setFailed(false);
      } catch {
        if (active) setFailed(true);
      }
    });
    return () => { active = false; };
  }, [points, marker, xLabel, yLabel, uncertainties, synthetic]);

  async function saveImage() {
    try {
      await Plotly.downloadImage(graph.current, { format: 'png', filename: synthetic ? 'nvip-synthetic-transit' : 'nvip-user-photometry', scale: 1 });
      setExportFailed(false);
    } catch {
      setExportFailed(true);
    }
  }

  function updateView(settings) {
    if (graph.current._fullLayout) Plotly.relayout(graph.current, settings).catch(() => setFailed(true));
  }

  return (
    <figure className="lc-plot" aria-label={description}>
      <div className="actions">
        <Button variant="secondary" onClick={() => updateView({ dragmode: 'zoom' })}>Zoom</Button>
        <Button variant="secondary" onClick={() => updateView({ dragmode: 'pan' })}>Pan</Button>
        <Button variant="secondary" onClick={() => updateView({ 'xaxis.autorange': true, 'yaxis.autorange': true })}>Reset chart view</Button>
        <Button variant="secondary" onClick={saveImage}>Download PNG</Button>
      </div>
      {failed && <p role="alert">The chart could not be rendered. Data and CSV exports remain available where provided.</p>}
      {exportFailed && <p role="alert">The chart image could not be downloaded.</p>}
      <div ref={graph} className="lc-graph" />
      <figcaption>{description}</figcaption>
    </figure>
  );
}
