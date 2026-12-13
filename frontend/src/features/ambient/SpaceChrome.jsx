import { useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { useDarkTheme } from '../accessibility/useDarkTheme.js';
import { useReducedMotion } from '../accessibility/useReducedMotion.js';
import AmbientSky from './AmbientSky.jsx';

const ROUTES_WITHOUT_COSMOS_BACKDROP = new Set([
  '/',
  '/hub',
  '/login',
  '/register',
  '/account/recover',
  '/account/verify',
]);

const WORKSPACE_PREFIXES = ['/exoplanets', '/earth', '/research', '/analytics'];

function shouldRenderCosmos(pathname) {
  const normalized = pathname.replace(/\/+$/, '') || '/';
  if (ROUTES_WITHOUT_COSMOS_BACKDROP.has(normalized)) return false;
  return !WORKSPACE_PREFIXES.some((prefix) => normalized === prefix || normalized.startsWith(prefix + '/'));
}

let confettiModulePromise = null;

export default function SpaceChrome() {
  const dark = useDarkTheme();
  const reduced = useReducedMotion();
  const { pathname } = useLocation();

  useEffect(() => {
    function handlePress(event) {
      if (event.isTrusted === false || reduced) return;
      const target = event.target?.closest?.(
        'button:not([disabled]):not([data-no-confetti]), a.button:not([aria-disabled="true"]):not([data-no-confetti]), input[type="submit"]:not([disabled]), input[type="button"]:not([disabled])',
      );
      if (!target) return;
      const hasCoords = event.clientX > 0 || event.clientY > 0;
      const rect = hasCoords ? null : target.getBoundingClientRect();
      const x = hasCoords ? event.clientX : rect.left + rect.width / 2;
      const y = hasCoords ? event.clientY : rect.top + rect.height / 2;
      confettiModulePromise ??= import('./confetti.js');
      void confettiModulePromise.then(({ burstConfetti }) => burstConfetti(x, y)).catch(() => {});
    }

    document.addEventListener('click', handlePress, true);
    return () => document.removeEventListener('click', handlePress, true);
  }, [reduced]);

  if (!dark || !shouldRenderCosmos(pathname)) return null;
  return <AmbientSky scene="cosmos" />;
}
