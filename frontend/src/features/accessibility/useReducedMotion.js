import { useAccessibility } from './context.js';

export function useReducedMotion() {
  return useAccessibility().preferences.reduced_motion;
}

export function motionIsReduced() {
  return document.documentElement.dataset.reducedMotion === 'true';
}
