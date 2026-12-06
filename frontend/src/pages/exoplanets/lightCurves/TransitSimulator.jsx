import { useMemo, useState } from 'react';
import { Button } from '../../../components/common/primitives.jsx';
import { simulateTransit, transitBrightness } from './photometry.js';

import SonifiablePlot from './SonifiablePlot.jsx';

export default function TransitSimulator() {
  const [radius, setRadius] = useState(.1);
  const [duration, setDuration] = useState(3);
  const [position, setPosition] = useState(0);
  const points = useMemo(() => simulateTransit(radius, duration), [radius, duration]);
  const separation = position * (1 + radius);
  const brightness = transitBrightness(radius, separation);
  const marker = { x: position * duration / 2, y: brightness };
  const depth = radius ** 2;
  return (
    <section className="lc-panel" aria-labelledby="lc-sim-title">
      <h2 id="lc-sim-title">Transit Simulator</h2>
      <p>Synthetic educational data. An opaque planet moves at constant projected speed across the center of a uniformly bright star. The flux decrease equals the overlap area divided by the area of the stellar disk.</p>
      <div className="lc-controls lc-sim-controls">
        <label htmlFor="lc-sim-radius">Planet-to-star radius ratio <output aria-hidden="true">{radius.toFixed(2)}</output>
          <input id="lc-sim-radius" type="range" min=".01" max=".35" step=".01" value={radius} onChange={(event) => setRadius(Number(event.target.value))} />
        </label>
        <label htmlFor="lc-sim-duration">Total transit duration <output aria-hidden="true">{duration} hours</output>
          <input id="lc-sim-duration" type="range" min=".5" max="12" step=".5" value={duration} aria-valuetext={`${duration} hours`} onChange={(event) => setDuration(Number(event.target.value))} />
        </label>
        <label htmlFor="lc-sim-position">Position along the transit path <output aria-hidden="true">{marker.x.toFixed(2)} hours</output>
          <input id="lc-sim-position" type="range" min="-1.5" max="1.5" step=".01" value={position} aria-valuetext={`${marker.x.toFixed(2)} hours`} onChange={(event) => setPosition(Number(event.target.value))} />
        </label>
        <Button variant="secondary" onClick={() => { setRadius(.1); setDuration(3); setPosition(0); }}>Reset simulation</Button>
      </div>
      <figure className="lc-geometry">
        <svg viewBox="0 0 360 154" role="img" aria-label="Central transit geometry showing the simulated planet position relative to the star">
          <path d="M12 77H348" stroke="var(--cosmic-dust)" strokeDasharray="4 5" />
          <circle cx="180" cy="77" r="65" fill="var(--analytics)" />
          <circle cx={180 + 65 * separation} cy="77" r={65 * radius} fill="var(--deep-space)" stroke="var(--starlight)" />
        </svg>
        <figcaption>Projected central crossing. The duration runs from first to last contact.</figcaption>
      </figure>
      <dl className="lc-metadata">
        <div><dt>Maximum depth</dt><dd>{(100 * depth).toFixed(2)}%</dd></div>
        <div><dt>Maximum depth</dt><dd>{Math.round(1e6 * depth).toLocaleString('en-US')} ppm</dd></div>
        <div><dt>Current relative brightness</dt><dd>{brightness.toFixed(6)}</dd></div>
      </dl>
      <SonifiablePlot points={points} sourcePoints={points} source="Illustrative simulated transit · relative brightness"
        marker={marker} synthetic xLabel="Time from mid-transit (hours)" yLabel="Synthetic relative brightness"
        description="Synthetic brightness versus time. The diamond follows the planet position control. The ring denotes the sonified point." />
      <p>The simulation excludes limb darkening, stellar variability and instrumental noise. It uses simplified motion with no realistic orbital solution. It is for education, rather than physical fitting or planet confirmation.</p>
    </section>
  );
}
