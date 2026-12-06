import { useEffect, useRef } from 'react';
import { mountAmbientSky } from './ambientSky.js';
import { useReducedMotion } from '../accessibility/useReducedMotion.js';
import './ambient.css';

const scenes = {
  landing: { shootingStar: true, density: 1.35 },
  saturn: { shootingStar: true, glow: '#4e719b' },
  hub: { glow: '#536f99', density: 1.4, radiusScale: 1.5, speedScale: 1.65, twinkleDepth: .25 },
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
