import { useCallback, useEffect, useRef } from 'react';
import { useSceneActivity } from '../../features/ambient/useSceneActivity.js';
import { useAccessibility } from '../../features/accessibility/context.js';

const phrases = [['NVIP'], ['Beyond', 'observation.'], ['Into', 'discovery.']];
const hold = 3000;
const flight = 1150;
const cycle = hold + flight * 2;
const displayFont = '"Space Grotesk Variable", sans-serif';

function measureLetters(ctx, width, height) {
  ctx.font = `700 100px ${displayFont}`;
  const longest = Math.max(...phrases.flat().map((line) => ctx.measureText(line).width));
  return Math.min(100 * width / (longest + 40), height * .52);
}

function letterforms(ctx, lines, size, height) {
  ctx.font = `700 ${size}px ${displayFont}`;
  ctx.textBaseline = 'middle';
  const first = (height - (lines.length - 1) * size * .94) / 2;
  lines.forEach((line, index) => ctx.fillText(line, 3, first + index * size * .94));
}

function makeMasks(width, height, size) {
  const sample = document.createElement('canvas');
  sample.width = width;
  sample.height = height;
  const ctx = sample.getContext('2d', { willReadFrequently: true });
  if (!ctx) return [];
  return phrases.map((phrase) => {
    ctx.clearRect(0, 0, width, height);
    letterforms(ctx, phrase, size, height);
    const pixels = ctx.getImageData(0, 0, width, height).data;
    const points = [];
    const grid = Math.max(2, Math.ceil(Math.sqrt(width * height / 8600)));
    for (let y = 0; y < height; y += grid) {
      for (let x = 0; x < width; x += grid) {
        if (pixels[(y * width + x) * 4 + 3] < 170) continue;
        const angle = Math.random() * Math.PI * 2;
        const distance = width * (.08 + Math.random() * .44);
        points.push({ x, y, dx: Math.cos(angle) * distance, dy: Math.sin(angle) * distance * .48, size: Math.random() * 1.55 + .7 });
      }
    }
    return points;
  });
}

export default function StardustHeadline() {
  const canvas = useRef(null);
  const activity = useRef(false);
  const play = useRef(null);
  const { preferences } = useAccessibility();
  const contrast = preferences.high_contrast;
  const sync = useCallback((active) => {
    activity.current = active && !contrast;
    play.current?.();
  }, [contrast]);
  useSceneActivity(canvas, sync);

  useEffect(() => {
    const element = canvas.current;
    const ctx = element.getContext('2d');
    if (!ctx) return;
    let frame = 0;
    let time = flight;
    let last = null;
    let masks = [];
    let width = 0;
    let height = 0;
    let scale = 0;
    let letterSize = 0;
    let heldPhrase = -1;
    let cancelPrepare;
    let fontReady = !document.fonts;
    let disposed = false;

    function tick(now) {
      frame = requestAnimationFrame(tick);
      if (last !== null && now - last < 26) return;
      time += last === null ? 0 : Math.min(70, now - last);
      last = now;
      const index = Math.floor(time / cycle) % phrases.length;
      const within = time % cycle;
      const spread = within < flight ? 1 - within / flight : Math.max(0, (within - flight - hold) / flight);
      if (spread === 0 && heldPhrase === index) return;
      heldPhrase = spread === 0 ? index : -1;
      ctx.clearRect(0, 0, width, height);
      if (spread < .17) {
        ctx.globalAlpha = 1 - spread / .17;
        ctx.fillStyle = '#f3f6ff';
        letterforms(ctx, phrases[index], letterSize, height);
      }
      if (spread > 0) {
        const drift = spread ** 1.45;
        ctx.globalAlpha = Math.min(1, spread * 8, (1 - spread) * 4);
        ctx.fillStyle = '#bedbff';
        for (const { x, y, dx, dy, size } of masks[index]) {
          ctx.fillRect(x + dx * drift, y + dy * drift, size, size);
        }
      }
      ctx.globalAlpha = 1;
      if (!element.hasAttribute('data-ready')) element.dataset.ready = '';
      if (element.dataset.phrase !== String(index)) element.dataset.phrase = String(index);
    }

    function start() {
      if (activity.current) {
        if (masks.length && !frame) frame = requestAnimationFrame(tick);
        schedulePrepare();
      } else {
        cancelPrepare?.();
        cancelPrepare = undefined;
        cancelAnimationFrame(frame);
        frame = 0;
        last = null;
      }
    }

    function prepare() {
      cancelPrepare = undefined;
      if (!activity.current) return;
      const box = element.getBoundingClientRect();
      const nextWidth = Math.round(box.width);
      const nextHeight = Math.round(box.height);
      if (!nextWidth || !nextHeight) return;
      const nextScale = Math.min(1.75, devicePixelRatio || 1, 1100 / nextWidth);
      if (masks.length && nextWidth === width && nextHeight === height && nextScale === scale) return;
      width = nextWidth;
      height = nextHeight;
      scale = nextScale;
      element.width = Math.round(width * scale);
      element.height = Math.round(height * scale);
      ctx.setTransform(scale, 0, 0, scale, 0, 0);
      letterSize = measureLetters(ctx, width, height);
      masks = makeMasks(width, height, letterSize);
      heldPhrase = -1;
      if (masks.length && !frame) frame = requestAnimationFrame(tick);
    }

    function schedulePrepare() {
      if (!activity.current || !fontReady || cancelPrepare) return;
      if (typeof requestIdleCallback === 'function') {
        const id = requestIdleCallback(prepare, { timeout: 850 });
        cancelPrepare = () => cancelIdleCallback(id);
      } else {
        const id = setTimeout(prepare, 40);
        cancelPrepare = () => clearTimeout(id);
      }
    }

    const sizes = typeof ResizeObserver === 'function' ? new ResizeObserver(schedulePrepare) : null;
    play.current = start;
    start();
    sizes?.observe(element);
    function fontSettled() {
      if (disposed) return;
      fontReady = true;
      schedulePrepare();
    }
    void document.fonts?.load(`700 100px ${displayFont}`).then(fontSettled, fontSettled);
    return () => {
      disposed = true;
      play.current = null;
      sizes?.disconnect();
      cancelPrepare?.();
      cancelAnimationFrame(frame);
    };
  }, []);

  return <canvas className="stardust-headline" ref={canvas} aria-hidden="true" />;
}
