import { streamParticles } from './accretionTrails.js';

let authVerifiedTransition = false;
let homeShowcaseTransition = false;

export function markAuthVerifiedTransition() {
  authVerifiedTransition = true;
}

export function consumeAuthVerifiedTransition() {
  const value = authVerifiedTransition;
  authVerifiedTransition = false;
  return value;
}

export function markHomeShowcaseTransition() {
  homeShowcaseTransition = true;
}

export function consumeHomeShowcaseTransition() {
  const value = homeShowcaseTransition;
  homeShowcaseTransition = false;
  return value;
}

const DISK_VIDEO_SRC = `${import.meta.env.BASE_URL}imagery/accretion-disk.webm`;
const DISK_POSTER_SRC = `${import.meta.env.BASE_URL}imagery/accretion-disk.webp`;

const AUTH_PULL_SELECTOR = [
  '.auth-brand', '.sound-nav-actions > *', '.auth-heading > *', '.auth-role-group legend',
  '.role-choice', '.auth-credentials > *', '.auth-availability', '.auth-submit', '.auth-switch',
  '.auth-dev', '.auth-editorial > *', '.auth-image figcaption', '.auth-orbits', '.ambient-sky',
].join(',');

const ROUTE_PIECE_SELECTOR = [
  '.auth-header > *',
  '.site-header .navbar > *',
  '.workspace-sidebar',
  '.hero-content > *',
  '.landing-hero-tools',
  '.landing-hero-credit',
  '.landing-destinations > .landing-label',
  '.hub-welcome > *',
  '.hub-hero-credit',
  '.hub-orbital',
  '.hub-destination',
  '.hub-activity-list > li',
  '.hub-methods-intro > *',
  '.hub-method-card',
  '.auth-heading > *',
  '.auth-role-group legend',
  '.role-choice',
  '.auth-credentials > *',
  '.auth-availability',
  '.auth-submit',
  '.auth-switch',
  '.auth-dev',
  '.auth-editorial > *',
  '.auth-image figcaption',
  '.auth-orbits',
  '.landing-portal',
  '.landing-account',
  '.tool-card',
  '.stat-card',
  '.card',
  'main header > *',
  'main form',
  'main article',
  'main section',
  'footer',
].join(',');

export function playDisk(video) {
  if (!video) return;
  const parent = video.parentElement;
  function fallback() { parent?.setAttribute('data-fallback', ''); }
  if (!CSS.supports('mix-blend-mode', 'screen') ||
      !['mask-image', '-webkit-mask-image'].some(prop => CSS.supports(prop, 'radial-gradient(black,transparent)'))) {
    fallback();
    return;
  }
  // Some mobile engines leave play() pending when a codec cannot start.
  // A delayed first frame should still show the transparent horizon.
  const deadline = window.setTimeout(() => {
    if (video.readyState < 2) fallback();
  }, 1800);
  video.onerror = fallback;
  void video.play().then(() => {
    clearTimeout(deadline);
    parent?.removeAttribute('data-fallback');
  }, error => {
    clearTimeout(deadline);
    if (error.name !== 'AbortError') fallback();
  });
}

function createMobileVideoPortal() {
  const host = document.createElement('div');
  host.className = 'auth-exit-portal';
  host.setAttribute('aria-hidden', 'true');
  const video = document.createElement('video');
  video.className = 'auth-exit-portal-video';
  video.muted = true;
  video.loop = true;
  video.playsInline = true;
  video.autoplay = true;
  video.poster = DISK_POSTER_SRC;
  video.src = DISK_VIDEO_SRC;
  host.append(video);
  document.body.append(host);
  playDisk(video);
  return host;
}

function visiblePieces(layout) {
  return Array.from(layout.querySelectorAll(AUTH_PULL_SELECTOR), (element) => [element, element.getBoundingClientRect()])
    .filter(([, box]) => box.width && box.height && box.bottom >= 0 && box.top <= window.innerHeight);
}

function collectTransitionPieces(root, { includeAuthHorizon = false } = {}) {
  if (!root) return [];
  const selector = includeAuthHorizon ? `${ROUTE_PIECE_SELECTOR}, .auth-horizon` : ROUTE_PIECE_SELECTOR;
  const matched = Array.from(root.querySelectorAll(selector)).filter(
    (el) => !el.closest('.landing-hero-media, .ambient-sky, .stardust-headline, dialog:not([open])'),
  );
  const unique = Array.from(new Set(matched));
  const leaves = unique.filter((el) => !unique.some((other) => other !== el && el.contains(other)));
  const pieces = [];
  for (const el of leaves) {
    if (pieces.length >= 36) break;
    if (typeof el.animate !== 'function') continue;
    const box = el.getBoundingClientRect();
    if (box.width <= 0 || box.height <= 0 || box.bottom < -100 || box.top > window.innerHeight + 180) continue;
    pieces.push([el, box]);
  }
  return pieces;
}

// Gravitational pulse feedback whenever interacting inside Sign In / Register.
export function pulseBlackHole(disk) {
  if (!disk || document.hidden || typeof disk.animate !== 'function' || document.documentElement.dataset.reducedMotion === 'true') {
    return;
  }
  disk.animate(
    [
      { transform: 'scale(1)', filter: 'brightness(1)' },
      { transform: 'scale(1.07)', filter: 'brightness(1.35) drop-shadow(0 0 24px rgba(140, 185, 245, 0.7))' },
      { transform: 'scale(1)', filter: 'brightness(1)' },
    ],
    { duration: 420, easing: 'ease-out' },
  );
}

// Slowly draws form and panel elements toward the login black hole while auth/DB check is in flight.
export function beginAuthVerificationPull(layout, disk) {
  if (
    !layout
    || !disk
    || document.hidden
    || typeof disk.animate !== 'function'
    || document.documentElement.dataset.reducedMotion === 'true'
  ) {
    return {
      suckIn: async () => { markAuthVerifiedTransition(); },
      revert: async () => {},
    };
  }

  const bounds = disk.getBoundingClientRect();
  let x = bounds.left + bounds.width / 2;
  let y = bounds.top + bounds.height / 2;
  const pullAnims = [];
  const entries = [];
  let portal = null;

  if (y < 60 || y > window.innerHeight - 60) {
    portal = createMobileVideoPortal();
    x = window.innerWidth / 2;
    y = window.innerHeight * 0.42;
    pullAnims.push(
      portal.animate([{ opacity: 0, scale: '.45' }, { opacity: 1, scale: '1.05' }], { duration: 420, fill: 'forwards' }),
    );
  } else {
    pullAnims.push(
      disk.animate(
        [
          { scale: '1', filter: 'brightness(1)' },
          { scale: '1.16', filter: 'brightness(1.38) drop-shadow(0 0 28px rgba(140, 185, 245, 0.75))' },
        ],
        { duration: 2200, easing: 'ease-out', fill: 'forwards' },
      ),
    );
  }

  for (const [element, box] of visiblePieces(layout)) {
    const dx = x - box.left - box.width / 2;
    const dy = y - box.top - box.height / 2;
    const anim = element.animate(
      [
        { transform: 'none', opacity: 1 },
        { transform: `translate(${dx * 0.58 - dy * 0.14}px, ${dy * 0.58 + dx * 0.14}px) rotate(14deg) scale(.62)`, opacity: 0.85 },
      ],
      { duration: 2200, easing: 'cubic-bezier(.22, .61, .36, 1)', fill: 'forwards' },
    );
    pullAnims.push(anim);
    entries.push({ element, dx, dy });
  }

  const stopDust = streamParticles(entries.map(({ element }) => element), x, y, 1500, true);

  function snapshotAndCancel() {
    stopDust();
    const snapshots = entries.map(({ element, dx, dy }) => {
      const style = window.getComputedStyle(element);
      return {
        element,
        dx,
        dy,
        transform: style.transform === 'none' ? 'none' : style.transform,
        opacity: style.opacity || '1',
      };
    });
    const diskScale = window.getComputedStyle(disk).scale || '1';
    pullAnims.forEach((a) => a.cancel());
    return { snapshots, diskScale };
  }

  async function suckIn() {
    const { snapshots, diskScale } = snapshotAndCancel();
    const endTrails = streamParticles(entries.map(({ element }) => element), x, y, 680);
    const suckAnims = [];
    for (const item of snapshots) {
      suckAnims.push(
        item.element.animate(
          [
            { transform: item.transform, opacity: Number(item.opacity) },
            { transform: `translate(${item.dx}px, ${item.dy}px) rotate(52deg) scale(.015)`, opacity: 0 },
          ],
          { duration: 680, easing: 'cubic-bezier(.42, 0, .8, .42)', fill: 'forwards' },
        ),
      );
    }
    if (!portal) {
      suckAnims.push(
        disk.animate([{ scale: diskScale }, { scale: '1.28' }], { duration: 680, easing: 'ease-in', fill: 'forwards' }),
      );
    }
    layout.dataset.departing = 'true';
    try {
      await Promise.race([
        Promise.allSettled(suckAnims.map((a) => a.finished)),
        new Promise((resolve) => window.setTimeout(resolve, 740)),
      ]);
      markAuthVerifiedTransition();
    } finally {
      endTrails();
      layout.dataset.departing = 'false';
      portal?.remove();
      suckAnims.forEach((a) => a.cancel());
    }
  }

  async function revert() {
    const { snapshots, diskScale } = snapshotAndCancel();
    const returnAnims = [];
    for (const item of snapshots) {
      returnAnims.push(
        item.element.animate(
          [
            { transform: item.transform, opacity: Number(item.opacity) },
            { transform: 'none', opacity: 1 },
          ],
          { duration: 540, easing: 'cubic-bezier(.2, .9, .3, 1.12)', fill: 'forwards' },
        ),
      );
    }
    if (!portal) {
      returnAnims.push(disk.animate([{ scale: diskScale }, { scale: '1' }], { duration: 540, fill: 'forwards' }));
    }
    await Promise.race([
      Promise.allSettled(returnAnims.map((a) => a.finished)),
      new Promise((resolve) => window.setTimeout(resolve, 600)),
    ]);
    returnAnims.forEach((a) => a.cancel());
    portal?.remove();
  }

  return { suckIn, revert };
}

// Pull every visible login/register group toward the black hole, shrinking smaller as they enter.
export function accretionExit(layout, disk, duration = 1120) {
  const animations = [];
  const bounds = disk.getBoundingClientRect();
  let x = bounds.left + bounds.width / 2;
  let y = bounds.top + bounds.height / 2;
  let portal = null;
  if (y < 60 || y > window.innerHeight - 60) {
    portal = createMobileVideoPortal();
    x = window.innerWidth / 2;
    y = window.innerHeight * 0.42;
    animations.push(
      portal.animate(
        [{ opacity: 0, scale: '.4' }, { opacity: 1, scale: '1.08' }],
        { duration: Math.round(duration * 0.45), easing: 'ease-out', fill: 'both' },
      ),
    );
  }
  const pieces = visiblePieces(layout);
  const endTrails = streamParticles(pieces.map(([el]) => el), x, y, duration);
  pieces.forEach(([element, box], index) => {
    const dx = x - box.left - box.width / 2;
    const dy = y - box.top - box.height / 2;
    const delay = Math.min(index * 16, 96);
    const span = Math.max(520, duration - delay);
    animations.push(
      element.animate(
        [
          { transform: 'none', opacity: 1 },
          {
            transform: `translate(${dx * 0.42 - dy * 0.14}px, ${dy * 0.42 + dx * 0.14}px) rotate(12deg) scale(0.58)`,
            opacity: 0.9,
            offset: 0.48,
          },
          {
            transform: `translate(${dx}px, ${dy}px) rotate(48deg) scale(0.015)`,
            opacity: 0,
          },
        ],
        { duration: span, delay, easing: 'cubic-bezier(.42, 0, .78, .48)', fill: 'forwards' },
      ),
    );
  });
  if (!portal) {
    animations.push(
      disk.animate(
        [
          { scale: '1', filter: 'brightness(1)' },
          { scale: '1.22', filter: 'brightness(1.4) drop-shadow(0 0 28px rgba(140, 185, 245, 0.75))' },
        ],
        { duration, easing: 'ease-in', fill: 'both' },
      ),
    );
  }
  return {
    x,
    y,
    cancel() {
      endTrails();
      animations.forEach((animation) => animation.cancel());
      portal?.remove();
    },
  };
}

// Pull every visible element on a non-auth page toward the centered black hole on Home departure.
export function accretionExitViewport(root, duration = 1080) {
  if (!root) return { cancel: () => {} };
  const cx = window.innerWidth / 2;
  const cy = window.innerHeight / 2;
  const pieces = collectTransitionPieces(root, { includeAuthHorizon: true });
  const animations = [];

  pieces.forEach(([element, box], index) => {
    const dx = cx - (box.left + box.width / 2);
    const dy = cy - (box.top + box.height / 2);
    const delay = Math.min(index * 12, 96);
    const span = Math.max(480, duration - delay);
    animations.push(
      element.animate(
        [
          { transform: 'none', opacity: 1 },
          {
            transform: `translate(${dx * 0.42 - dy * 0.14}px, ${dy * 0.42 + dx * 0.14}px) rotate(12deg) scale(0.58)`,
            opacity: 0.9,
            offset: 0.48,
          },
          {
            transform: `translate(${dx}px, ${dy}px) rotate(48deg) scale(0.015)`,
            opacity: 0,
          },
        ],
        { duration: span, delay, easing: 'cubic-bezier(.42, 0, .78, .48)', fill: 'forwards' },
      ),
    );
  });

  const endTrails = streamParticles(pieces.map(([el]) => el), cx, cy, duration);
  const media = root.querySelectorAll('.landing-hero-media, .hub-horizon');
  media.forEach((node) => {
    if (typeof node.animate === 'function') {
      animations.push(
        node.animate([{ opacity: 1 }, { opacity: 0.5, offset: 0.45 }, { opacity: 0 }], { duration, easing: 'ease-in', fill: 'forwards' }),
      );
    }
  });

  return {
    cancel() {
      endTrails();
      animations.forEach((animation) => animation.cancel());
    },
  };
}

// Eject new page elements out of the centered 3D black hole until they lock cleanly into place.
export function accretionEnter(root, duration = 1280) {
  if (!root) return () => {};
  const cx = window.innerWidth / 2;
  const cy = window.innerHeight / 2;
  const pieces = collectTransitionPieces(root, { includeAuthHorizon: true });
  const animations = [];

  pieces.forEach(([element, box], index) => {
    const dx = cx - (box.left + box.width / 2);
    const dy = cy - (box.top + box.height / 2);
    const delay = Math.min(index * 24, 240);
    const span = Math.max(680, duration - delay);
    animations.push(
      element.animate(
        [
          {
            transform: `translate(${dx * 0.95}px, ${dy * 0.95}px) rotate(-22deg) scale(0.03)`,
            opacity: 0.05,
          },
          {
            transform: `translate(${dx * 0.64 - dy * 0.14}px, ${dy * 0.64 + dx * 0.14}px) rotate(-11deg) scale(0.32)`,
            opacity: 0.78,
            offset: 0.28,
          },
          {
            transform: `translate(${dx * 0.14}px, ${dy * 0.14}px) rotate(-2deg) scale(0.9)`,
            opacity: 0.98,
            offset: 0.68,
          },
          {
            transform: 'none',
            opacity: 1,
          },
        ],
        { duration: span, delay, easing: 'cubic-bezier(.16, 1, .3, 1)', fill: 'backwards' },
      ),
    );
  });

  const media = root.querySelectorAll('.landing-hero-media, .hub-horizon');
  media.forEach((node) => {
    if (typeof node.animate === 'function') {
      animations.push(
        node.animate([{ opacity: 0 }, { opacity: 1 }], { duration: Math.min(900, duration), easing: 'ease-out', fill: 'backwards' }),
      );
    }
  });

  return () => {
    animations.forEach((animation) => animation.cancel());
  };
}
