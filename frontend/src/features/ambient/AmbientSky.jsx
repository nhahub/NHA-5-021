import { useEffect, useRef } from 'react';
import { mountAmbientSky } from './ambientSky.js';
import { useReducedMotion } from '../accessibility/useReducedMotion.js';
import './ambient.css';

const scenes = {
  cosmos: { shootingStar: true, glow: '#3f5f91', density: 1.65, radiusScale: 1.18, speedScale: 1.15, twinkleDepth: 0.22, cometDelay: 2.2 },
  landing: { shootingStar: true, density: 1.45, radiusScale: 1.15 },
  saturn: { shootingStar: true, glow: '#4e719b', density: 1.25 },
  hub: { shootingStar: true, glow: '#536f99', density: 1.45, radiusScale: 1.5, speedScale: 1.65, twinkleDepth: .25 },
  roleExplorer: { shootingStar: true, glow: '#426994', density: 1.35, radiusScale: 1.08, speedScale: 1.55 },
  roleResearch: { shootingStar: true, glow: '#67599b', density: 1.35, radiusScale: 1.08, speedScale: 1.55 },
};

export default function AmbientSky({ scene }) {
  const canvas = useRef(null);
  const reduced = useReducedMotion();

  useEffect(() => {
    const field = mountAmbientSky(canvas.current, { ...scenes[scene], reduced });
    return () => field?.dispose();
  }, [scene, reduced]);

  return <canvas ref={canvas} className={`ambient-sky ambient-sky--${scene}`} aria-hidden="true" />;
}
