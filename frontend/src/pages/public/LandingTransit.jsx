import { useEffect, useId, useRef, useState } from 'react';
import { ArrowRight, Pause, Play, RotateCcw } from 'lucide-react';
import { Button, SectionHeading } from '../../components/common/primitives.jsx';
import { simulateTransit, transitBrightness } from '../exoplanets/lightCurves/photometry.js';
import { useReducedMotion } from '../../features/accessibility/useReducedMotion.js';
import { useAccessibility } from '../../features/accessibility/context.js';
import AccessLink from '../../features/access/AccessLink.jsx';
import { imagery } from './imagery.js';
import ImageCredits from '../../components/common/ImageCredits.jsx';

const radiusRatio = .14;
const star = { x: 150, y: 71, radius: 53 };
const start = -150;
const end = 150;
const playbackDuration = 7600;
const maxDepth = radiusRatio ** 2;
const curveX = (time) => 12 + (time + 1.5) * 92;
const curveY = (brightness) => 17 + ((1 - brightness) / maxDepth) * 95;
// Two model time units from first to last contact make time equal to normalized position.
const curve = simulateTransit(radiusRatio, 2).map(({ x, y }) => `${curveX(x)},${curveY(y)}`).join(' ');

const chapters = [
  ['Observation', 'Start with starlight.', 'A telescope measures the light arriving from a distant star. A planet can remain too faint and too close to the star to see separately.'],
  ['Signal', 'A shadow crosses.', 'As the planet passes in front of the star, the measured brightness falls. This central crossing blocks about 2% of the light at mid-transit.'],
  ['Evidence', 'The pattern takes shape.', 'Plot brightness over time to see the dip and recovery. In real data, repeated dips and checks for other causes help scientists evaluate a candidate.'],
  ['Discovery', 'Ask what the data supports.', 'Explore measured light curves and see how classifiers assess candidate signals. A model result is one piece of evidence for follow-up.'],
];

export default function LandingTransit({ cinematic = false }) {
  const [position, setPosition] = useState(start);
  const [playFrom, setPlayFrom] = useState(null);
  const [manual, setManual] = useState(false);
  const demo = useRef(null);
  const track = useRef(null);
  const reduced = useReducedMotion();
  const { preferences } = useAccessibility();
  const gradientId = useId();
  const clipId = useId();
  const scrollAvailable = cinematic && !reduced && preferences.text_scale < 150;
  const scrollMode = scrollAvailable && !manual;

  useEffect(() => {
    if (!scrollMode) return;
    const trackElement = track.current;
    const wide = matchMedia('(min-width: 58.01rem) and (min-height: 44rem) and (pointer: fine)');
    let frame = 0;
    function update() {
      frame = 0;
      if (!wide.matches || document.hidden) return;
      const box = trackElement.getBoundingClientRect();
      if (box.bottom < 0 || box.top > window.innerHeight) return;
      const travel = Math.max(1, box.height - window.innerHeight * .55);
      const progress = Math.min(1, Math.max(0, (window.innerHeight * .32 - box.top) / travel));
      setPosition(Math.round(start + (end - start) * progress));
    }
    function schedule() { if (!frame && wide.matches && !document.hidden) frame = requestAnimationFrame(update); }
    window.addEventListener('scroll', schedule, { passive: true });
    window.addEventListener('resize', schedule);
    document.addEventListener('visibilitychange', schedule);
    schedule();
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener('scroll', schedule);
      window.removeEventListener('resize', schedule);
      document.removeEventListener('visibilitychange', schedule);
    };
  }, [scrollMode]);

  useEffect(() => {
    if (playFrom === null) return;
    if (reduced) {
      const pause = requestAnimationFrame(() => setPlayFrom(null));
      return () => cancelAnimationFrame(pause);
    }

    let started;
    let frame;
    function advance(now) {
      started ??= now;
      const next = Math.min(end, playFrom + Math.floor((now - started) * (end - start) / playbackDuration));
      setPosition(next);
      if (next === end) setPlayFrom(null);
      else frame = requestAnimationFrame(advance);
    }

    function pauseWhenHidden() {
      if (document.hidden) setPlayFrom(null);
    }

    const observer = typeof IntersectionObserver === 'function' ? new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) setPlayFrom(null);
    }) : null;
    observer?.observe(demo.current);
    document.addEventListener('visibilitychange', pauseWhenHidden);
    frame = requestAnimationFrame(advance);
    return () => {
      cancelAnimationFrame(frame);
      observer?.disconnect();
      document.removeEventListener('visibilitychange', pauseWhenHidden);
    };
  }, [playFrom, reduced]);

  const playing = playFrom !== null && !reduced;
  const modelPosition = position / 100;
  const separation = modelPosition * (1 + radiusRatio);
  const brightness = transitBrightness(radiusRatio, separation);
  const brightnessLabel = `${(brightness * 100).toFixed(2)}%`;
  const phase = Math.abs(modelPosition) >= 1 ? 'Outside transit'
    : Math.abs(separation) <= 1 - radiusRatio ? 'Full transit' : 'Partial transit';
  const markerX = curveX(modelPosition);
  const markerY = curveY(brightness);

  function togglePlayback() {
    setManual(true);
    if (playing) {
      setPlayFrom(null);
    } else {
      const next = position === end ? start : position;
      setPosition(next);
      setPlayFrom(next);
    }
  }

  function seek(next) {
    setManual(true);
    setPlayFrom(null);
    setPosition(next);
  }

  return (
    <section id={cinematic ? 'overview' : 'science'} className={`landing-transit${cinematic ? ' cinematic-transit' : ''}`}
      data-destination="exoplanets" aria-labelledby={cinematic ? 'overview-title' : 'science-title'} data-reveal={cinematic || undefined}>
      <div className="frame landing-section landing-transit-inner" data-reveal>
        {cinematic ? <div className="cinematic-chapters" ref={track}>
          <SectionHeading id="overview-title" title="Some discoveries begin with a shadow." tabIndex={-1} />
          {chapters.map(([label, title, copy]) => <article key={label}>
            <p className="landing-label">{label}</p>
            <h3>{title}</h3>
            <p>{copy}</p>
          </article>)}
          <nav className="actions" aria-label="Transit investigation tools">
            <AccessLink as={Button} to="/exoplanets/light-curves" variant="secondary">Light Curve Lab</AccessLink>
            <Button to="/exoplanets/ai-lab" variant="secondary">AI Analysis Lab</Button>
            <Button to="/methodology" variant="tertiary">Read the methodology</Button>
          </nav>
        </div> : <div className="landing-transit-intro">
          <p className="landing-label">Explore a transit</p>
          <SectionHeading id="science-title" title="Some discoveries begin with a shadow." tabIndex={-1} />
          <p>When a planet passes in front of its star, even a small dip in brightness can reveal a world we cannot see directly.</p>
          <p>The curve drops as the planet covers more of the stellar disk and rises as it moves away. In this central crossing, the planet blocks about 2% of the star’s light at mid-transit.</p>
          <AccessLink as={Button} to="/exoplanets/light-curves" variant="tertiary">Visit the Light Curve Lab <ArrowRight size={18} aria-hidden="true" /></AccessLink>
        </div>}

        <div className="transit-demo" ref={demo}>
          <header className="transit-demo-header">
            <h3>Illustrative simulation</h3>
            <div className="transit-readout"><span>{phase}</span><data value={brightness}>{brightnessLabel} brightness</data></div>
          </header>
          <div className="transit-figures" aria-hidden="true">
            <div className="transit-panel">
              <p>Projected crossing</p>
              <svg viewBox="0 0 300 143" aria-hidden="true" focusable="false">
                <defs>
                  {cinematic && <radialGradient id={gradientId + '-halo'}>
                    <stop offset=".43" stopColor="#ffcb88" stopOpacity=".35" />
                    <stop offset="1" stopColor="#fbab65" stopOpacity="0" />
                  </radialGradient>}
                  <radialGradient id={gradientId} cx="36%" cy="35%" r="68%">
                    <stop stopColor="#fff1ce" />
                    <stop offset=".7" stopColor="#efbd77" />
                    <stop offset="1" stopColor="#d38855" />
                  </radialGradient>
                  {cinematic && <>
                    <clipPath id={clipId + '-star'}><circle cx={star.x} cy={star.y} r={star.radius} /></clipPath>
                    <radialGradient id={gradientId + '-planet'} cx="75%" cy="28%" r="83%">
                      <stop stopColor="#423125" />
                      <stop offset=".43" stopColor="#191720" />
                      <stop offset=".84" stopColor="#080c15" />
                      <stop offset="1" stopColor="#02040a" />
                    </radialGradient>
                  </>}
                </defs>
                {cinematic && <ellipse className="transit-halo" cx={star.x} cy={star.y} rx="100" ry="72"
                  fill={`url(#${gradientId}-halo)`} />}
                <path className="transit-guide" d="M29 71H271" />
                <circle className="transit-star" cx={star.x} cy={star.y} r={star.radius} fill={`url(#${gradientId})`} />
                {cinematic && !preferences.high_contrast && <image href={imagery.sun.src}
                  x={star.x - star.radius * 1.09} y={star.y - star.radius * 1.09}
                  width={star.radius * 2.18} height={star.radius * 2.18}
                  opacity=".92" clipPath={`url(#${clipId}-star)`} />}
                <circle className="transit-planet" cx={star.x + star.radius * separation} cy={star.y}
                  r={star.radius * radiusRatio} style={cinematic && !preferences.high_contrast
                    ? { fill: `url(#${gradientId}-planet)` } : undefined} />
              </svg>
              <p className="transit-axis"><span>Ingress</span><span>Egress</span></p>
            </div>
            <div className="transit-panel">
              <p>Relative brightness</p>
              <div className="transit-plot">
                <span className="transit-axis transit-axis-y"><span>100%</span><span>{((1 - maxDepth) * 100).toFixed(2)}%</span></span>
                <svg viewBox="0 0 300 143" aria-hidden="true" focusable="false">
                  <path className="transit-guide" d="M12 17H288M12 112H288" />
                  <path className="transit-axis-line" d="M12 9V128H288" />
                  <polyline className="transit-curve" points={curve} opacity={cinematic ? .27 : 1} />
                  {cinematic && <>
                    <defs><clipPath id={clipId}><rect x="10" y="0" width={Math.max(2, markerX - 10)} height="143" /></clipPath></defs>
                    <polyline className="transit-curve" points={curve} clipPath={`url(#${clipId})`} />
                  </>}
                  <path className="transit-guide transit-marker-line" d={`M${markerX} 9V128`} />
                  <circle className="transit-marker" cx={markerX} cy={markerY} r="5" />
                </svg>
              </div>
              <p className="transit-axis transit-axis-time"><span>Before</span><span>Time</span><span>After</span></p>
            </div>
          </div>
          <div className="transit-controls">
            <div className="transit-scrubber">
              <label htmlFor="transit-position">Position along the transit path</label>
              <input id="transit-position" type="range" min={start} max={end} value={position}
                aria-valuetext={`${Math.round((position - start) / (end - start) * 100)}% along the path, ${phase.toLowerCase()}, ${brightnessLabel} brightness`}
                onFocus={() => { setPlayFrom(null); setManual(true); }} onChange={(event) => seek(Number(event.target.value))} />
            </div>
            <div className="actions">
              {!reduced && <Button onClick={togglePlayback}>
                {playing ? <Pause size={17} aria-hidden="true" /> : <Play size={17} aria-hidden="true" />}
                {playing ? 'Pause transit' : 'Play transit'}
              </Button>}
              <Button variant="secondary" onClick={() => seek(start)}><RotateCcw size={17} aria-hidden="true" /> Reset</Button>
              {scrollAvailable && manual && <button type="button" className="transit-follow" onClick={() => {
                setPlayFrom(null);
                setManual(false);
              }}>Follow scroll</button>}
            </div>
          </div>
          <p className="transit-note">The model assumes uniform stellar brightness and constant projected speed. The curve contains no observational data. The star’s shading is decorative.</p>
          {cinematic && <ImageCredits images={[imagery.sun]} />}
        </div>
      </div>
    </section>
  );
}
