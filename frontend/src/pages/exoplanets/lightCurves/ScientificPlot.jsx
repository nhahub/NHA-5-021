import { useEffect, useRef, useState } from 'react';
import Plotly from 'plotly.js-basic-dist-min';
import { Button } from '../../../components/common/primitives.jsx';
import { chartFont, chartSeries } from '../../../features/accessibility/charts.js';
import { useAccessibility } from '../../../features/accessibility/context.js';

export default function ScientificPlot({ points, marker, playbackMarker, xLabel, yLabel, description, uncertainties = false, synthetic = false }) {
  const { preferences: { chart_palette, high_contrast, text_scale } } = useAccessibility();
  const graph = useRef(null);
  const queue = useRef(Promise.resolve());
  const playback = useRef(null);
  const [failed, setFailed] = useState(false);
  const [exportFailed, setExportFailed] = useState(false);
  const [dragMode, setDragMode] = useState('zoom');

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
        const curve = chart_palette === 'default' ? color('--celestial-blue') : chartSeries(color, 0).color;
        const cursor = chart_palette === 'default' ? color('--analytics') : chartSeries(color, 1).color;
        const traces = [{
          type: 'scatter', mode: synthetic ? 'lines' : 'markers',
          x: points.map((point) => point.x), y: points.map((point) => point.y),
          marker: { color: curve, size: 5, symbol: 'circle' },
          line: { color: curve, width: 2 },
          error_y: { visible: uncertainties, array: points.map((point) => point.error ?? null), color: color('--cosmic-dust') },
          customdata: points.map((point) => point.error ?? null),
          hovertemplate: '%{x:.12g}<br>Flux %{y:.12g}' + (uncertainties ? '<br>Uncertainty %{customdata:.8g}' : '') + '<extra></extra>',
        }];
        if (marker) traces.push({ type: 'scatter', mode: 'markers', x: [marker.x], y: [marker.y],
          marker: { color: cursor, size: 10, symbol: 'diamond' }, hoverinfo: 'skip' });
        const point = playback.current;
        traces.push({ type: 'scatter', mode: 'markers', name: 'Sonification position',
          x: point ? [point.x] : [], y: point ? [point.y] : [],
          marker: { color: color('--starlight'), size: 14, symbol: 'circle-open', line: { width: 2 } }, hoverinfo: 'skip' });
        const axis = { automargin: true, gridcolor: color('--orbital-border'), zerolinecolor: color('--orbital-border') };
        await Plotly.react(node, traces, {
          autosize: true, height: 400, margin: { t: 20, r: 22, b: 58, l: 72 },
          paper_bgcolor: color('--midnight'), plot_bgcolor: color('--midnight'),
          font: chartFont(color),
          dragmode: 'zoom', uirevision: `${xLabel}:${yLabel}`, showlegend: false,
          xaxis: { ...axis, title: { text: xLabel } },
          yaxis: { ...axis, title: { text: yLabel } },
        }, { displayModeBar: false, displaylogo: false });
        if (active) {
          setDragMode(node._fullLayout.dragmode);
          setFailed(false);
        }
      } catch {
        if (active) setFailed(true);
      }
    });
    return () => { active = false; };
  }, [points, marker, xLabel, yLabel, uncertainties, synthetic, chart_palette, high_contrast, text_scale]);

  useEffect(() => {
    playback.current = playbackMarker;
    const node = graph.current;
    let active = true;
    queue.current = queue.current.then(async () => {
      if (!active) return;
      const index = node.data?.findIndex(({ name }) => name === 'Sonification position') ?? -1;
      if (index < 0) return;
      try {
        await Plotly.restyle(node, { x: [playbackMarker ? [playbackMarker.x] : []], y: [playbackMarker ? [playbackMarker.y] : []] }, [index]);
      } catch { /* The chart can still display the original measurements. */ }
    });
    return () => { active = false; };
  }, [playbackMarker]);

  async function saveImage() {
    try {
      await Plotly.downloadImage(graph.current, { format: 'png', filename: synthetic ? 'nvip-synthetic-transit' : 'nvip-user-photometry', scale: 1 });
      setExportFailed(false);
    } catch {
      setExportFailed(true);
    }
  }

  function updateView(settings) {
    const node = graph.current;
    if (node._fullLayout) Plotly.relayout(node, settings).then(() => {
      if (settings.dragmode && graph.current === node) setDragMode(node._fullLayout.dragmode);
    }).catch(() => setFailed(true));
  }

  function changeRange({ zoom = 1, pan = 0 }) {
    const axes = graph.current._fullLayout;
    if (!axes) return;
    const range = (axis, shift) => {
      const [left, right] = axes[axis].range;
      const center = left + (right - left) * (.5 + shift);
      const half = (right - left) * zoom / 2;
      return [center - half, center + half];
    };
    updateView({ 'xaxis.range': range('xaxis', pan), ...(zoom !== 1 && { 'yaxis.range': range('yaxis', 0) }) });
  }

  return (
    <figure className="lc-plot" aria-label={description}>
      <div className="actions lc-chart-tools" role="group" aria-label="Chart view and export">
        <Button variant="secondary" aria-pressed={dragMode === 'zoom'} onClick={() => updateView({ dragmode: 'zoom' })}>Zoom</Button>
        <Button variant="secondary" aria-pressed={dragMode === 'pan'} onClick={() => updateView({ dragmode: 'pan' })}>Pan</Button>
        <Button variant="secondary" onClick={() => changeRange({ zoom: .8 })}>Zoom in</Button>
        <Button variant="secondary" onClick={() => changeRange({ zoom: 1.25 })}>Zoom out</Button>
        <Button variant="secondary" onClick={() => changeRange({ pan: -.2 })}>Pan left</Button>
        <Button variant="secondary" onClick={() => changeRange({ pan: .2 })}>Pan right</Button>
        <Button variant="secondary" onClick={() => updateView({ 'xaxis.autorange': true, 'yaxis.autorange': true })}>Reset chart view</Button>
        <Button variant="secondary" onClick={saveImage}>Download PNG</Button>
      </div>
      {failed && <p role="alert">The chart could not be rendered. Data and CSV exports remain available where provided.</p>}
      {exportFailed && <p role="alert">The chart image could not be downloaded.</p>}
      <div className="scientific-chart-scroll" role="region" aria-label={synthetic ? 'Transit simulation plot' : 'Photometry plot'} tabIndex={0}>
        <div ref={graph} className="lc-graph" aria-hidden="true" />
      </div>
      <figcaption>{description}</figcaption>
      <p>Horizontal axis: {xLabel}. Vertical axis: {yLabel}.</p>
    </figure>
  );
}
