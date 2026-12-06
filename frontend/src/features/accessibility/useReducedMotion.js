import { useSyncExternalStore } from 'react';
import { useAccessibility } from './context.js';

const query = '(prefers-reduced-motion: reduce)';
const read = () => globalThis.matchMedia?.(query).matches ?? false;

function subscribe(change) {
  const media = globalThis.matchMedia?.(query);
  media?.addEventListener('change', change);
  return () => media?.removeEventListener('change', change);
}

export function useSystemReducedMotion() {
  return useSyncExternalStore(subscribe, read, () => false);
}

export function useReducedMotion() {
  const { preferences } = useAccessibility();
  const system = useSystemReducedMotion();
  return system || preferences.reduced_motion;
}

export function motionIsReduced() {
  return read() || document.documentElement.dataset.reducedMotion === 'true';
}
