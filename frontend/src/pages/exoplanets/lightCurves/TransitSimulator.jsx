import { useEffect, useMemo, useRef, useState } from 'react';
import { Pause, Play, RotateCcw } from 'lucide-react';
import { Button } from '../../../components/common/primitives.jsx';
import { useReducedMotion } from '../../../features/accessibility/useReducedMotion.js';
import { simulateTransit, transitBrightness } from './photometry.js';
import SonifiablePlot from './SonifiablePlot.jsx';

const STAR_IMAGE_URL = `${import.meta.env.BASE_URL}imagery/sdo-active-sun.webp`;
// Calibrated disk radius inside 1280x1280 sdo-active-sun.webp
const SUN_DISK_UV_RADIUS = 0.396;
const BACKGROUND_STARS = Array.from({ length: 42 }, (_, i) => ({
  x: ((i * 73 + 19) % 100) / 100,
  y: ((i * 41 + 11) % 100) / 100,
  r: 0.55 + (i % 3) * 0.4,
  a: 0.25 + (i % 5) * 0.14,
}));

function transitPhaseLabel(radius, xSep, impact) {
  const d = Math.hypot(xSep, impact);
  if (d >= 1 + radius) return 'Out of transit';
  if (d <= 1 - radius) return 'Full transit';
  if (impact >= 1 - radius) return 'Grazing transit';
  return xSep < 0 ? 'Ingress' : 'Egress';
}

function TransitCanvas({ radius, separation, impact, playing, reduced }) {
  const canvasRef = useRef(null);
  const starImgRef = useRef(null);
  const sizeRef = useRef({ width: 640, height: 282, dpr: 1 });
  const [imgReady, setImgReady] = useState(false);

  useEffect(() => {
    const img = new Image();
    img.src = STAR_IMAGE_URL;
    img.onload = () => {
      starImgRef.current = img;
      setImgReady(true);
    };
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;
    let frameId = 0;
    let lastRender = 0;
    const start = performance.now();

    function syncSize() {
      const rect = canvas.getBoundingClientRect();
      const width = Math.max(320, Math.round(rect.width || 640));
      const height = Math.round(width * 0.44);
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      sizeRef.current = { width, height, dpr };
      const targetW = Math.round(width * dpr);
      const targetH = Math.round(height * dpr);
      if (canvas.width !== targetW || canvas.height !== targetH) {
        canvas.width = targetW;
        canvas.height = targetH;
      }
    }

    function draw(now) {
      if (playing && !reduced && lastRender && now - lastRender < 32) {
        frameId = requestAnimationFrame(draw);
        return;
      }
      lastRender = now;
      const { width, height, dpr } = sizeRef.current;
      const ctx = canvas.getContext('2d');
      if (!ctx) return;
      ctx.save();
      ctx.scale(dpr, dpr);

      // Deep-space background
      const bg = ctx.createRadialGradient(width * 0.5, height * 0.5, 10, width * 0.5, height * 0.5, width * 0.7);
      bg.addColorStop(0, '#101829');
      bg.addColorStop(1, '#050810');
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, width, height);

      for (const star of BACKGROUND_STARS) {
        ctx.fillStyle = `rgba(226, 238, 255, ${star.a})`;
        ctx.beginPath();
        ctx.arc(star.x * width, star.y * height, star.r, 0, Math.PI * 2);
        ctx.fill();
      }

      const cx = width * 0.5;
      const cy = height * 0.5;
      const rStar = Math.min(width, height) * 0.35;
      const rPlanet = Math.max(2, rStar * radius);
      const px = cx + rStar * separation;
      const py = cy - rStar * impact;

      // Outer solar corona glow
      const corona = ctx.createRadialGradient(cx, cy, rStar * 0.85, cx, cy, rStar * 1.48);
      corona.addColorStop(0, 'rgba(255, 198, 88, 0.55)');
      corona.addColorStop(0.35, 'rgba(235, 138, 36, 0.22)');
      corona.addColorStop(1, 'rgba(235, 138, 36, 0)');
      ctx.fillStyle = corona;
      ctx.beginPath();
      ctx.arc(cx, cy, rStar * 1.48, 0, Math.PI * 2);
      ctx.fill();

      // Clipped 3D luminous stellar sphere
      ctx.save();
      ctx.beginPath();
      ctx.arc(cx, cy, rStar, 0, Math.PI * 2);
      ctx.clip();

      const elapsed = reduced ? 0 : (now - start) * 0.001;
      const img = starImgRef.current;
      if (img && imgReady) {
        const drawScale = rStar / SUN_DISK_UV_RADIUS;
        const driftX = Math.sin(elapsed * 0.18) * rStar * 0.035;
        ctx.save();
        ctx.translate(cx + driftX, cy);
        ctx.rotate(elapsed * 0.015);
        ctx.drawImage(img, -drawScale * 0.5, -drawScale * 0.5, drawScale, drawScale);
        ctx.restore();
      } else {
        const fallback = ctx.createRadialGradient(cx - rStar * 0.22, cy - rStar * 0.22, rStar * 0.08, cx, cy, rStar);
        fallback.addColorStop(0, '#fff3c4');
        fallback.addColorStop(0.55, '#f4ae3b');
        fallback.addColorStop(1, '#a95111');
        ctx.fillStyle = fallback;
        ctx.fillRect(cx - rStar, cy - rStar, rStar * 2, rStar * 2);
      }

      // Spherical limb darkening + warm photosphere depth
      const limb = ctx.createRadialGradient(cx - rStar * 0.12, cy - rStar * 0.12, rStar * 0.15, cx, cy, rStar);
      limb.addColorStop(0, 'rgba(255, 244, 200, 0.08)');
      limb.addColorStop(0.72, 'rgba(255, 170, 50, 0.06)');
      limb.addColorStop(0.94, 'rgba(84, 30, 6, 0.36)');
      limb.addColorStop(1, 'rgba(42, 12, 2, 0.62)');
      ctx.fillStyle = limb;
      ctx.fillRect(cx - rStar, cy - rStar, rStar * 2, rStar * 2);
      ctx.restore();

      // Subtle photosphere rim highlight
      ctx.strokeStyle = 'rgba(255, 212, 128, 0.42)';
      ctx.lineWidth = 1.25;
      ctx.beginPath();
      ctx.arc(cx, cy, rStar, 0, Math.PI * 2);
      ctx.stroke();

      // Dashed orbital chord across the star
      ctx.save();
      ctx.setLineDash([4, 5]);
      ctx.strokeStyle = 'rgba(205, 222, 248, 0.42)';
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(16, py);
      ctx.lineTo(width - 16, py);
      ctx.stroke();
      ctx.restore();

      // 3D-shaded occulting planet matching exact radius and position
      const distNorm = Math.hypot(xSepRatio(px, cx, rStar), ySepRatio(py, cy, rStar));
      const nearStar = distNorm < 1.35 + radius;

      // Soft warm forward-scattering glow when grazing or in front of the star
      if (nearStar) {
        const rimGlow = ctx.createRadialGradient(px, py, rPlanet * 0.78, px, py, rPlanet * 1.28);
        rimGlow.addColorStop(0, 'rgba(255, 186, 92, 0.34)');
        rimGlow.addColorStop(1, 'rgba(255, 186, 92, 0)');
        ctx.fillStyle = rimGlow;
        ctx.beginPath();
        ctx.arc(px, py, rPlanet * 1.28, 0, Math.PI * 2);
        ctx.fill();
      }

      ctx.save();
      ctx.beginPath();
      ctx.arc(px, py, rPlanet, 0, Math.PI * 2);
      ctx.clip();

      // Nightside spherical shading oriented slightly toward starlight at limb
      const lightDirX = cx - px;
      const lightDirY = cy - py;
      const len = Math.hypot(lightDirX, lightDirY) || 1;
      const gx = px + (lightDirX / len) * rPlanet * 0.55;
      const gy = py + (lightDirY / len) * rPlanet * 0.55;
      const planetGrad = ctx.createRadialGradient(gx, gy, rPlanet * 0.08, px, py, rPlanet * 1.15);
      planetGrad.addColorStop(0, nearStar ? '#273042' : '#3a4b68');
      planetGrad.addColorStop(0.5, '#0b101b');
      planetGrad.addColorStop(1, '#03050a');
      ctx.fillStyle = planetGrad;
      ctx.fillRect(px - rPlanet, py - rPlanet, rPlanet * 2, rPlanet * 2);

      // Subtle atmospheric band texture
      ctx.fillStyle = 'rgba(130, 160, 210, 0.08)';
      ctx.fillRect(px - rPlanet, py - rPlanet * 0.28, rPlanet * 2, rPlanet * 0.18);
      ctx.fillRect(px - rPlanet, py + rPlanet * 0.14, rPlanet * 2, rPlanet * 0.12);
      ctx.restore();

      // Crisp planet silhouette edge
      ctx.strokeStyle = nearStar ? 'rgba(255, 206, 130, 0.65)' : 'rgba(164, 198, 245, 0.55)';
      ctx.lineWidth = 1.1;
      ctx.beginPath();
      ctx.arc(px, py, rPlanet, 0, Math.PI * 2);
      ctx.stroke();

      ctx.restore();
      if (!reduced && playing && !document.hidden) {
        frameId = requestAnimationFrame(draw);
      } else {
        frameId = 0;
      }
    }

    syncSize();
    const resizeObserver = typeof ResizeObserver === 'function'
      ? new ResizeObserver(() => {
          syncSize();
          if (!frameId) draw(performance.now());
        })
      : null;
    resizeObserver?.observe(canvas);
    frameId = requestAnimationFrame(draw);
    return () => {
      resizeObserver?.disconnect();
      cancelAnimationFrame(frameId);
    };
  }, [radius, separation, impact, imgReady, playing, reduced]);

  return (
    <canvas
      ref={canvasRef}
      className="lc-transit-canvas"
      role="img"
      aria-label={`Interactive 3D-shaded transit geometry: planet at ${separation.toFixed(2)} stellar radii horizontally and impact parameter ${impact.toFixed(2)}`}
    />
  );
}

const xSepRatio = (px, cx, r) => (px - cx) / r;
const ySepRatio = (py, cy, r) => (cy - py) / r;

export default function TransitSimulator() {
  const [radius, setRadius] = useState(0.1);
  const [duration, setDuration] = useState(3);
  const [impact, setImpact] = useState(0);
  const [position, setPosition] = useState(0);
  const [playing, setPlaying] = useState(false);
  const reduced = useReducedMotion();

  const points = useMemo(() => simulateTransit(radius, duration, impact), [radius, duration, impact]);
  const halfChord = Math.sqrt(Math.max(0, (1 + radius) ** 2 - impact ** 2));
  const span = halfChord > 0 ? halfChord : 1 + radius;
  const separation = position * span;
  const brightness = transitBrightness(radius, separation, impact);
  const marker = { x: position * duration / 2, y: brightness };
  const depth = 1 - transitBrightness(radius, 0, impact);
  const phase = transitPhaseLabel(radius, separation, impact);

  useEffect(() => {
    if (!playing) return;
    let last = performance.now();
    let id = 0;
    function step(now) {
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      setPosition((prev) => {
        const next = prev + dt * 0.45;
        return next > 1.5 ? -1.5 : next;
      });
      id = requestAnimationFrame(step);
    }
    id = requestAnimationFrame(step);
    return () => cancelAnimationFrame(id);
  }, [playing]);

  function resetAll() {
    setPlaying(false);
    setRadius(0.1);
    setDuration(3);
    setImpact(0);
    setPosition(0);
  }

  return (
    <section className="lc-panel" aria-labelledby="lc-sim-title">
      <h2 id="lc-sim-title">Transit Simulator</h2>
      <p>
        Synthetic educational data. An opaque spherical planet crosses a uniformly bright stellar disk at constant
        projected speed along a chord set by the impact parameter. The brightness dip equals the exact geometric overlap
        area divided by the stellar disk area.
      </p>
      <div className="lc-controls lc-sim-controls">
        <label htmlFor="lc-sim-radius">
          Planet-to-star radius ratio <output aria-hidden="true">{radius.toFixed(2)}</output>
          <input id="lc-sim-radius" type="range" min=".01" max=".35" step=".01" value={radius}
            onChange={(event) => setRadius(Number(event.target.value))} />
        </label>
        <label htmlFor="lc-sim-duration">
          Total transit duration <output aria-hidden="true">{duration} hours</output>
          <input id="lc-sim-duration" type="range" min=".5" max="12" step=".5" value={duration}
            aria-valuetext={`${duration} hours`} onChange={(event) => setDuration(Number(event.target.value))} />
        </label>
        <label htmlFor="lc-sim-impact">
          Impact parameter (b) <output aria-hidden="true">{impact.toFixed(2)}</output>
          <input id="lc-sim-impact" type="range" min="0" max=".95" step=".01" value={impact}
            aria-valuetext={`Impact parameter ${impact.toFixed(2)}`} onChange={(event) => setImpact(Number(event.target.value))} />
        </label>
        <label htmlFor="lc-sim-position">
          Position along transit path <output aria-hidden="true">{marker.x.toFixed(2)} hours</output>
          <input id="lc-sim-position" type="range" min="-1.5" max="1.5" step=".01" value={position}
            aria-valuetext={`${marker.x.toFixed(2)} hours`} onChange={(event) => { setPlaying(false); setPosition(Number(event.target.value)); }} />
        </label>
      </div>
      <div className="actions">
        <Button type="button" variant="secondary" onClick={() => setPlaying((p) => !p)}>
          {playing ? <Pause size={16} aria-hidden="true" /> : <Play size={16} aria-hidden="true" />}
          {playing ? 'Pause transit' : 'Animate transit'}
        </Button>
        <Button type="button" variant="secondary" onClick={resetAll}>
          <RotateCcw size={16} aria-hidden="true" /> Reset simulation
        </Button>
      </div>
      <figure className="lc-geometry">
        <TransitCanvas radius={radius} separation={separation} impact={impact} playing={playing} reduced={reduced} />
        <figcaption>
          Illustrative spherical rendering (SDO AIA 171 stellar surface texture) synchronized 1:1 with the geometric
          occulting disk radius and orbital chord.
        </figcaption>
      </figure>
      <dl className="lc-metadata">
        <div><dt>Maximum depth</dt><dd>{(100 * depth).toFixed(2)}%</dd></div>
        <div><dt>Maximum depth</dt><dd>{Math.round(1e6 * depth).toLocaleString('en-US')} ppm</dd></div>
        <div><dt>Current relative brightness</dt><dd>{brightness.toFixed(6)}</dd></div>
        <div><dt>Transit phase</dt><dd>{phase}</dd></div>
      </dl>
      <SonifiablePlot
        points={points}
        sourcePoints={points}
        source="Illustrative simulated transit · relative brightness"
        marker={marker}
        synthetic
        xLabel="Time from mid-transit (hours)"
        yLabel="Synthetic relative brightness"
        description="Synthetic brightness versus time. The diamond follows the planet position control. The ring denotes the sonified point."
      />
      <p>
        The brightness curve uses uniform-disk occultation geometry without limb darkening, stellar variability, or
        instrumental noise. It is designed for conceptual exploration rather than physical parameter fitting.
      </p>
    </section>
  );
}
