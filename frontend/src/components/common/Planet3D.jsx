import { useEffect, useRef } from 'react';
import { useReducedMotion } from '../../features/accessibility/useReducedMotion.js';
import './planet3d.css';

const speeds = {
  exoplanet: 0.34,
  earth: 0.3,
  moon: 0.24,
  amber: 0.38,
};

const FRAME_INTERVAL_MS = 32;

export default function Planet3D({ preset = 'exoplanet', orb = false, portal = false, label }) {
  const canvasRef = useRef(null);
  const reducedMotion = useReducedMotion();
  const reducedRef = useRef(reducedMotion);
  const syncRef = useRef(null);

  useEffect(() => {
    reducedRef.current = reducedMotion;
    syncRef.current?.();
  }, [reducedMotion]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;

    let renderer = null;
    let loading = false;
    let disposed = false;
    let frameId = 0;
    let visible = typeof IntersectionObserver !== 'function';
    let spin = preset === 'earth' ? 1.15 : preset === 'moon' ? 2.1 : 0.45;
    let lastTime = performance.now();
    let lastRender = 0;
    const speed = speeds[preset] ?? 0.34;

    function syncSize() {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      const minW = orb ? 120 : 200;
      const minH = orb ? 120 : 112;
      const targetW = Math.max(minW, Math.round(rect.width * dpr));
      const targetH = Math.max(minH, Math.round(rect.height * dpr));
      if (canvas.width !== targetW || canvas.height !== targetH) {
        canvas.width = targetW;
        canvas.height = targetH;
      }
      renderer?.render(spin);
    }

    function ensureRenderer() {
      if (renderer || loading || disposed || !visible || document.hidden) return;
      loading = true;
      void import('./planetShader.js').then(({ createPlanetRenderer }) => {
        if (disposed || !visible || document.hidden) return;
        syncSize();
        renderer = createPlanetRenderer(canvas, preset, { orb });
        renderer.render(spin);
      }).catch(() => { /* Keep the CSS planet if WebGL or the module is unavailable. */ })
        .finally(() => { loading = false; });
    }

    function draw(now) {
      if (!visible || document.hidden || reducedRef.current) {
        frameId = 0;
        return;
      }
      frameId = window.requestAnimationFrame(draw);
      if (lastRender && now - lastRender < FRAME_INTERVAL_MS) return;
      const dt = Math.min(0.1, (now - lastTime) / 1000);
      lastTime = now;
      lastRender = now;
      spin += dt * speed;
      renderer?.render(spin);
    }

    function sync() {
      if (visible && !renderer) {
        ensureRenderer();
      }
      if (visible && !document.hidden && !reducedRef.current) {
        if (!frameId) {
          lastTime = performance.now();
          lastRender = 0;
          frameId = window.requestAnimationFrame(draw);
        }
      } else if (frameId) {
        window.cancelAnimationFrame(frameId);
        frameId = 0;
      }
    }

    syncRef.current = sync;

    const resizeObserver = typeof ResizeObserver === 'function'
      ? new ResizeObserver(syncSize)
      : null;
    resizeObserver?.observe(canvas);

    const visibilityObserver = typeof IntersectionObserver === 'function'
      ? new IntersectionObserver(([entry]) => {
          visible = Boolean(entry?.isIntersecting);
          sync();
        }, { rootMargin: '220px 0px' })
      : null;

    if (visibilityObserver) {
      visibilityObserver.observe(canvas);
    } else {
      sync();
    }

    document.addEventListener('visibilitychange', sync);

    return () => {
      disposed = true;
      syncRef.current = null;
      if (frameId) window.cancelAnimationFrame(frameId);
      visibilityObserver?.disconnect();
      resizeObserver?.disconnect();
      document.removeEventListener('visibilitychange', sync);
      renderer?.destroy();
    };
  }, [orb, preset]);

  const cls = [
    'planet3d-stage',
    orb && 'planet3d-stage--orb',
    portal && 'planet3d-stage--portal',
  ].filter(Boolean).join(' ');

  return (
    <div className={cls}>
      {!orb && <div className="planet3d-stars" aria-hidden="true" />}
      <canvas
        ref={canvasRef}
        className="planet3d-canvas"
        role={orb ? undefined : 'img'}
        aria-hidden={orb ? 'true' : undefined}
        aria-label={orb ? undefined : (label || (preset === 'earth' ? 'Interactive 3D rotating Earth globe' : 'Interactive 3D rotating planet'))}
      />
    </div>
  );
}
