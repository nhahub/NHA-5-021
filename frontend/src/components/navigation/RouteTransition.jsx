import { useLayoutEffect, useRef, useState } from 'react';
import { useBlocker, useLocation, useNavigation } from 'react-router-dom';
import { motionIsReduced, useReducedMotion } from '../../features/accessibility/useReducedMotion.js';
import { useAudio } from '../../features/audio/context.js';
import { scrollToPosition } from '../../hooks/scrollSection.js';
import {
  accretionEnter, playDisk,
  accretionExit,
  accretionExitViewport,
  consumeAuthVerifiedTransition,
  consumeHomeShowcaseTransition,
} from '../../pages/account/accretionExit.js';
import './routeTransition.css';

const normalize = (path) => path.replace(/\/+$/, '') || '/';
const aperture = (size, center) => `ellipse(${size} at ${center})`;
const DISK_VIDEO_SRC = `${import.meta.env.BASE_URL}imagery/accretion-disk.webm`;

function destinationForPath(pathname) {
  if (pathname.startsWith('/exoplanets')) return 'exoplanets';
  if (pathname.startsWith('/earth')) return 'earth';
  if (pathname.startsWith('/research')) return 'research';
  if (pathname.startsWith('/analytics')) return 'analytics';
  if (pathname.startsWith('/methodology')) return 'methodology';
  return 'default';
}

function animate(element, frames, timing, complete) {
  if (!element || typeof element.animate !== 'function') {
    const timer = setTimeout(complete, timing.duration + (timing.delay || 0));
    return () => clearTimeout(timer);
  }
  const animation = element.animate(frames, { fill: 'both', ...timing });
  const timer = setTimeout(complete, timing.duration + (timing.delay || 0) + 40);
  animation.finished.then(complete, () => {});
  return () => {
    clearTimeout(timer);
    animation.cancel();
  };
}

function playPortalVideo(video) {
  if (!video) return;
  if (video.getAttribute('src') !== DISK_VIDEO_SRC) {
    video.setAttribute('src', DISK_VIDEO_SRC);
    video.load();
  }
  video.currentTime = 0;
  playDisk(video);
}

function scrollDestinationsIntoFrame() {
  const destinations = document.getElementById('destinations');
  if (!destinations) return false;
  destinations.dataset.revealed = '';
  const header = document.querySelector('.site-header');
  const offset = (header?.getBoundingClientRect().height || 0) + 18;
  const targetY = Math.max(0, window.scrollY + destinations.getBoundingClientRect().top - offset);
  window.scrollTo({ top: targetY, behavior: 'instant' });
  return true;
}

function setUnderlay(active) {
  if (active) document.documentElement.dataset.portalUnderlay = 'true';
  else delete document.documentElement.dataset.portalUnderlay;
}

export default function RouteTransition({ children }) {
  const { infall } = useAudio();
  const location = useLocation();
  const navigation = useNavigation();
  const reduced = useReducedMotion();
  const [step, setPhase] = useState('idle');
  const [showLoader, setShowLoader] = useState(false);
  const content = useRef(null);
  const veil = useRef(null);
  const portal = useRef(null);
  const portalVideo = useRef(null);
  const origin = useRef(null);
  const center = useRef('50% 50%');
  const fromAuth = useRef(false);
  const homeShowcasePending = useRef(false);
  const shouldScrollToHeader = useRef(false);
  const coveredAt = useRef(0);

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
      setUnderlay(false);
      fromAuth.current = false;
      homeShowcasePending.current = false;
      shouldScrollToHeader.current = false;
      const immediate = setTimeout(() => {
        if (phase === 'departing') coveredAt.current = performance.now();
        setPhase(phase === 'departing' ? 'covered' : 'idle');
      }, 0);
      return () => clearTimeout(immediate);
    }

    if (phase === 'departing') {
      // Modal dialogs occupy the browser's top layer, above the fixed veil.
      content.current.querySelectorAll('dialog[open]').forEach((dialog) => dialog.close());
      shouldScrollToHeader.current = false;
      const verifiedAuth = consumeAuthVerifiedTransition();
      const homeShowcase = consumeHomeShowcaseTransition();

      if (verifiedAuth) {
        fromAuth.current = true;
        homeShowcasePending.current = false;
        center.current = '50% 50%';
        setUnderlay(true);
        playPortalVideo(portalVideo.current);
        const immediate = setTimeout(() => {
          coveredAt.current = performance.now();
          setPhase('covered');
        }, 0);
        return () => clearTimeout(immediate);
      }

      const account = content.current.querySelector('.auth-layout');
      const disk = account?.querySelector('.auth-disk');
      const isAuthDeparture = Boolean(account && disk);
      const useBlackHole = isAuthDeparture || homeShowcase;
      if (useBlackHole) infall(isAuthDeparture ? 1120 : 1080);
      fromAuth.current = useBlackHole;
      homeShowcasePending.current = homeShowcase;

      let exit = null;
      let portalAnim = null;
      if (isAuthDeparture) {
        setUnderlay(false);
        account.dataset.departing = 'true';
        playPortalVideo(portalVideo.current);
        exit = accretionExit(account, disk, 1120);
        center.current = `${(exit.x / window.innerWidth) * 100}% ${(exit.y / window.innerHeight) * 100}%`;
      } else if (homeShowcase) {
        setUnderlay(true);
        playPortalVideo(portalVideo.current);
        center.current = '50% 50%';
        portalAnim = portal.current?.animate?.(
          [
            { transform: 'translate(-50%, -50%) scale(0.22)', opacity: 0 },
            { transform: 'translate(-50%, -50%) scale(1.24)', opacity: 1, offset: 0.42 },
            { transform: 'translate(-50%, -50%) scale(1.22)', opacity: 1 },
          ],
          { duration: 960, easing: 'cubic-bezier(.22, .8, .3, 1)', fill: 'forwards' },
        );
        exit = accretionExitViewport(content.current, 1080);
      } else {
        setUnderlay(false);
        center.current = '50% 50%';
      }

      const veilDelay = isAuthDeparture ? 700 : homeShowcase ? 660 : 0;
      const veilDuration = useBlackHole ? 420 : 135;

      const cancelCover = animate(
        veil.current,
        [
          { clipPath: aperture('0% 0%', center.current) },
          { clipPath: aperture('155% 165%', center.current) },
        ],
        {
          duration: veilDuration,
          delay: veilDelay,
          easing: 'cubic-bezier(.48,0,.74,.54)',
        },
        () => {
          coveredAt.current = performance.now();
          setPhase('covered');
        },
      );

      return () => {
        cancelCover();
        portalAnim?.cancel();
        exit?.cancel();
        if (isAuthDeparture) account.dataset.departing = 'false';
      };
    }

    if (phase === 'covered') {
      blockedRoute.current.proceed?.();
      let portalHold = null;
      if (fromAuth.current) {
        setUnderlay(true);
        playPortalVideo(portalVideo.current);
        portalHold = portal.current?.animate?.(
          [
            { transform: 'translate(-50%, -50%) scale(1.24)', opacity: 1 },
            { transform: 'translate(-50%, -50%) scale(1.28)', opacity: 1 },
          ],
          { duration: 15000, fill: 'forwards' },
        );
      }
      const deadline = setTimeout(() => setPhase('arriving'), 15000);
      const loading = setTimeout(() => setShowLoader(true), 220);
      return () => {
        portalHold?.cancel();
        clearTimeout(deadline);
        clearTimeout(loading);
        setShowLoader(false);
      };
    }

    if (phase === 'arriving') {
      if (fromAuth.current) {
        setUnderlay(true);
        playDisk(portalVideo.current);
        const enterDuration = 1320;
        const cancelEnter = accretionEnter(content.current, enterDuration);
        const cancelVeil = animate(
          veil.current,
          [
            { clipPath: 'none', opacity: 1 },
            { clipPath: 'none', opacity: 0 },
          ],
          { duration: 280, easing: 'cubic-bezier(.22, .8, .36, 1)', fill: 'forwards' },
          () => {},
        );
        const cancelPortal = animate(
          portal.current,
          [
            { transform: 'translate(-50%, -50%) scale(1.3)', opacity: 1 },
            { transform: 'translate(-50%, -50%) scale(1.12)', opacity: 0.98, offset: 0.34 },
            { transform: 'translate(-50%, -50%) scale(0.46)', opacity: 0.85, offset: 0.74 },
            { transform: 'translate(-50%, -50%) scale(0.01)', opacity: 0 },
          ],
          { duration: enterDuration, easing: 'cubic-bezier(.42, 0, .7, .4)', fill: 'forwards' },
          () => {
            setUnderlay(false);
            portalVideo.current?.pause();
            if (homeShowcasePending.current) {
              shouldScrollToHeader.current = true;
              homeShowcasePending.current = false;
            }
            fromAuth.current = false;
            setPhase('idle');
          },
        );
        return () => {
          cancelPortal();
          cancelVeil();
          cancelEnter();
        };
      }

      setUnderlay(false);
      const main = content.current.querySelector('main');
      const entrance = main?.animate?.(
        [
          { opacity: 0.92, transform: 'translateY(4px)' },
          { opacity: 1, transform: 'none' },
        ],
        { duration: 175, easing: 'ease-out' },
      );
      const cancel = animate(
        veil.current,
        [
          { clipPath: aperture('155% 165%', center.current) },
          { clipPath: aperture('0% 0%', center.current) },
        ],
        { duration: 175, easing: 'cubic-bezier(.24,.67,.36,1)' },
        () => {
          homeShowcasePending.current = false;
          setPhase('idle');
        },
      );
      return () => {
        cancel();
        entrance?.cancel();
      };
    }

    setUnderlay(false);
    if (phase === 'idle' && shouldScrollToHeader.current) {
      shouldScrollToHeader.current = false;
      const timer = setTimeout(() => {
        if (window.location.pathname === '/') {
          scrollToPosition(0, 880);
        }
      }, 160);
      return () => clearTimeout(timer);
    }

    portalVideo.current?.pause();
  }, [phase, reduced, infall]);

  useLayoutEffect(() => {
    if (phase !== 'covered' || navigation.state !== 'idle') return;
    // Back can restore the departure entry while the arrival is still covered.
    if (origin.current === location.key && blocker.state !== 'unblocked') return;
    const page = content.current;
    let settleTimer = 0;
    const minCoverMs = fromAuth.current ? 220 : 0;

    function ready() {
      if (!page.querySelector('main') || page.querySelector('[data-route-pending]')) return;
      if (!minCoverMs) {
        setPhase('arriving');
        return;
      }
      const elapsed = performance.now() - coveredAt.current;
      const wait = Math.max(16, minCoverMs - elapsed);
      clearTimeout(settleTimer);
      settleTimer = setTimeout(() => {
        if (homeShowcasePending.current && location.pathname === '/') {
          scrollDestinationsIntoFrame();
        }
        setPhase((current) => (current === 'covered' ? 'arriving' : current));
      }, wait);
    }

    const observer = new MutationObserver(ready);
    observer.observe(page, { childList: true, subtree: true });
    ready();
    return () => {
      clearTimeout(settleTimer);
      observer.disconnect();
    };
  }, [location.key, location.pathname, navigation.state, blocker.state, phase]);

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

  return (
    <>
      {!reduced && phase !== 'idle' && (
        <div
          className="route-auth-portal"
          ref={portal}
          data-transition-phase={phase}
          aria-hidden="true"
        >
          <video
            ref={portalVideo}
            className="route-auth-disk"
            muted
            loop
            playsInline
            preload="none"
            poster={`${import.meta.env.BASE_URL}imagery/accretion-disk.webp`}
          />
        </div>
      )}
      <div ref={content} className="route-content" inert={phase !== 'idle'}>{children}</div>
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
    </>
  );
}
