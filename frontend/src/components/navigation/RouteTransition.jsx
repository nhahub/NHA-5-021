import { useLayoutEffect, useRef, useState } from 'react';
import { useBlocker, useLocation, useNavigation } from 'react-router-dom';
import { motionIsReduced, useReducedMotion } from '../../features/accessibility/useReducedMotion.js';
import { accretionExit } from '../../pages/account/accretionExit.js';
import './routeTransition.css';

const normalize = path => path.replace(/\/+$/, '') || '/';
const aperture = (size, center) => `ellipse(${size} at ${center})`;

function destinationForPath(pathname) {
  if (pathname.startsWith('/exoplanets')) return 'exoplanets';
  if (pathname.startsWith('/earth')) return 'earth';
  if (pathname.startsWith('/research')) return 'research';
  if (pathname.startsWith('/analytics')) return 'analytics';
  if (pathname.startsWith('/methodology')) return 'methodology';
  return 'default';
}

function animate(element, frames, timing, complete) {
  const animation = element.animate(frames, { fill: 'both', ...timing });
  // Hidden tabs and interrupted animations can stop producing frames.
  const timer = setTimeout(complete, timing.duration + (timing.delay || 0) + 40);
  animation.finished.then(complete, () => {});
  return () => { clearTimeout(timer); animation.cancel(); };
}

export default function RouteTransition({ children }) {
  const location = useLocation();
  const navigation = useNavigation();
  const reduced = useReducedMotion();
  const [step, setPhase] = useState('idle');
  const [showLoader, setShowLoader] = useState(false);
  const content = useRef(null);
  const veil = useRef(null);
  const origin = useRef(null);
  const center = useRef('50% 50%');

  const blocker = useBlocker(({ currentLocation, nextLocation }) => step !== 'covered' && !motionIsReduced() && !document.hidden &&
    (step !== 'idle' || Boolean(content.current?.querySelector('main'))) &&
    typeof Element.prototype.animate === 'function' &&
    normalize(currentLocation.pathname) !== normalize(nextLocation.pathname));

  const blockedRoute = useRef(blocker);
  const phase = step === 'idle' && blocker.state === 'blocked' ? 'departing' : step;
  const activeDestination = destinationForPath(blocker.location?.pathname ?? location.pathname);

  useLayoutEffect(() => {
    blockedRoute.current = blocker;
    if (phase === 'departing') origin.current = location.key;
  }, [blocker, location.key, phase]);

  useLayoutEffect(() => {
    if (reduced && (phase === 'departing' || phase === 'arriving')) {
      const immediate = setTimeout(() => setPhase(phase === 'departing' ? 'covered' : 'idle'), 0);
      return () => clearTimeout(immediate);
    }
    if (phase === 'departing') {
      // Modal dialogs occupy the browser's top layer, above the fixed veil.
      content.current.querySelectorAll('dialog[open]').forEach(dialog => dialog.close());
      const account = content.current.querySelector('.auth-layout');
      const disk = account?.querySelector('.auth-disk');
      const cover = () => setPhase('covered');
      if (disk) account.dataset.departing = 'true';
      const exit = disk && accretionExit(account, disk, 155);
      center.current = exit ? `${exit.x / innerWidth * 100}% ${exit.y / innerHeight * 100}%` : '50% 50%';
      const cancelCover = animate(veil.current, [
        { clipPath: aperture('0% 0%', center.current) }, { clipPath: aperture('155% 165%', center.current) },
      ],
        { duration: 135, delay: disk ? 25 : 0, easing: 'cubic-bezier(.48,0,.74,.54)' }, cover);
      return () => {
        cancelCover();
        exit?.cancel();
        if (disk) account.dataset.departing = 'false';
      };
    }
    if (phase === 'covered') {
      blockedRoute.current.proceed?.();
      const deadline = setTimeout(() => setPhase('arriving'), 15000);
      const loading = setTimeout(() => setShowLoader(true), 220);
      return () => {
        clearTimeout(deadline);
        clearTimeout(loading);
        setShowLoader(false);
      };
    }
    if (phase === 'arriving') {
      const main = content.current.querySelector('main');
      const entrance = main?.animate([{ opacity: 0.92, transform: 'translateY(4px)' },
        { opacity: 1, transform: 'none' }], { duration: 175, easing: 'ease-out' });
      const cancel = animate(veil.current, [
        { clipPath: aperture('155% 165%', center.current) }, { clipPath: aperture('0% 0%', center.current) },
      ],
        { duration: 175, easing: 'cubic-bezier(.24,.67,.36,1)' }, () => setPhase('idle'));
      return () => { cancel(); entrance?.cancel(); };
    }
  }, [phase, reduced]);

  useLayoutEffect(() => {
    if (phase !== 'covered' || origin.current === location.key || navigation.state !== 'idle') return;
    const page = content.current;
    const ready = () => {
      if (page.querySelector('main') && !page.querySelector('[data-route-pending]')) setPhase('arriving');
    };
    const observer = new MutationObserver(ready);
    observer.observe(page, { childList: true, subtree: true });
    ready();
    return () => observer.disconnect();
  }, [location.key, navigation.state, phase]);

  useLayoutEffect(() => {
    if (phase !== 'idle' || blocker.state === 'blocked' || origin.current === null) return;
    if (location.key !== origin.current) {
      const section = location.hash.slice(1);
      const target = (section && (document.getElementById(`${section}-title`) || document.getElementById(section)))
        || content.current.querySelector('main');
      target?.focus({ preventScroll: true });
    }
    origin.current = null;
  }, [blocker.state, location.hash, location.key, phase]);

  return <>
    <div ref={content} inert={phase !== 'idle'}>{children}</div>
    {phase !== 'idle' && (
      <div className="route-overlay" data-route-transition={phase} data-destination={activeDestination}>
        <div className="route-veil" ref={veil}>
          {!reduced && (
            <div className="route-warp" aria-hidden="true">
              <span className="route-warp-arc" />
              <span className="route-warp-streak" />
              <span className="route-warp-streak route-warp-streak--secondary" />
              <span className="route-warp-stars" />
            </div>
          )}
          {phase === 'covered' && showLoader && !reduced && (
            <div className="route-orbits" role="status" aria-label="Loading page">
              <span aria-hidden="true" /><span aria-hidden="true" />
            </div>
          )}
        </div>
      </div>
    )}
  </>;
}
