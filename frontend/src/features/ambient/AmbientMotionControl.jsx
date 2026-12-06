import { Pause, Play } from 'lucide-react';
import { useAccessibility } from '../accessibility/context.js';
import { useSystemReducedMotion } from '../accessibility/useReducedMotion.js';

export default function AmbientMotionControl() {
  const { preferences, update } = useAccessibility();
  const system = useSystemReducedMotion();
  if (system) return <span className="ambient-control">Motion reduced by device</span>;
  const paused = preferences.reduced_motion;
  const Icon = paused ? Play : Pause;
  return <button className="ambient-control" type="button"
    onClick={() => update({ reduced_motion: !paused })}>
    <Icon size={16} aria-hidden="true" />{paused ? 'Resume ambient motion' : 'Pause ambient motion'}
  </button>;
}
