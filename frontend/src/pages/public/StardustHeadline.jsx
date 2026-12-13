import { useCallback, useEffect, useRef, useState } from 'react';
import { useSceneActivity } from '../../features/ambient/useSceneActivity.js';
import { useAccessibility } from '../../features/accessibility/context.js';

const phrases = [['NVIP'], ['Beyond', 'observation.'], ['Into', 'discovery.']];
const hold = 3200;
const flight = 1450;
const cycle = hold + flight * 2;
const pixelBudget = 1_350_000;
const dustColors = ['#c7d9f6', '#9ebbe5', '#efd0ab'];
const blueDustColors = ['#7cc4ff', '#a8daff', '#4b9fff'];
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

function makeMasks(width, height, size, stageWidth, stageHeight, originX, originY) {
  const sample = document.createElement('canvas');
  sample.width = width;
  sample.height = height;
  const ctx = sample.getContext('2d', { willReadFrequently: true });
  if (!ctx) return [];
  return phrases.map((phrase, phraseIndex) => {
    ctx.clearRect(0, 0, width, height);
    letterforms(ctx, phrase, size, height);
    const pixels = ctx.getImageData(0, 0, width, height).data;
    const points = [];
    const grid = Math.max(2, Math.ceil(Math.sqrt(width * height / 6100)));
    for (let y = 0; y < height; y += grid) {
      for (let x = 0; x < width; x += grid) {
        if (pixels[(y * width + x) * 4 + 3] < 170) continue;
        points.push({ x: x + originX, y: y + originY });
      }
    }
    const palette = phraseIndex === 0 ? blueDustColors : dustColors;
    const budget = stageWidth < 640 ? 520 : 820;
    const count = Math.min(points.length, budget);
    const groups = palette.map((color) => ({ color, particles: [] }));
    for (let index = 0; index < count; index++) {
      const { x, y } = points[Math.floor(index * points.length / count)];
      const depth = Math.random();
      const reach = depth < .52 ? .28 + depth * .6 : .72 + depth * .28;
      const bucket = groups[Math.floor(Math.random() * groups.length)];
      bucket.particles.push({
        x, y,
        dx: (stageWidth * (.04 + Math.random() * .92) - x) * reach,
        dy: (stageHeight * (.05 + Math.random() * .90) - y) * reach,
        arc: (Math.random() - .5) * Math.min(stageHeight * .18, 95),
        pace: .68 + Math.random() * 1.08,
        size: .85 + depth * 1.65,
        brightness: .34 + depth * .54,
      });
    }
    return groups;
  });
}

export default function StardustHeadline() {
  const canvas = useRef(null);
  const activity = useRef(false);
  const hovered = useRef(false);
  const play = useRef(null);
  const [nvipBox, setNvipBox] = useState(null);
  const { preferences } = useAccessibility();
  const showMotion = !preferences.high_contrast && preferences.text_scale < 150;
  const sync = useCallback((active) => {
    activity.current = active && showMotion;
    play.current?.();
  }, [showMotion]);
  useSceneActivity(canvas, sync);

  useEffect(() => {
    const element = canvas.current;
    const heading = element.parentElement.querySelector('h1');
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
    let alignment = null;
    let heldPhrase = -1;
    let overlayShown = false;
    let cancelPrepare;
    let fontReady = !document.fonts;
    let disposed = false;

    function tick(now) {
      frame = requestAnimationFrame(tick);
      if (last !== null && now - last < 26) return;
      const dt = last === null ? 0 : Math.min(125, now - last);
      last = now;
      if (!hovered.current) {
        time += dt;
      }
      const index = Math.floor(time / cycle) % phrases.length;
      const within = time % cycle;
      const spread = within < flight ? 1 - within / flight : Math.max(0, (within - flight - hold) / flight);
      const showOverlayNow = index === 0 && spread < 0.08;
      if (showOverlayNow !== overlayShown) {
        overlayShown = showOverlayNow;
        setNvipBox(
          showOverlayNow && alignment
            ? { left: alignment.x, top: alignment.y, width: alignment.width, height: alignment.height, size: letterSize }
            : null,
        );
      }
      if (spread === 0 && heldPhrase === index) return;
      heldPhrase = spread === 0 ? index : -1;
      ctx.clearRect(0, 0, width, height);
      if (spread < .22 && !showOverlayNow) {
        ctx.globalAlpha = 1 - spread / .22;
        ctx.fillStyle = index === 0 ? '#7cc4ff' : '#f3f6ff';
        ctx.save();
        ctx.translate(alignment.x, alignment.y);
        letterforms(ctx, phrases[index], letterSize, alignment.height);
        ctx.restore();
      }
      if (spread > 0) {
        const presence = Math.min(1, spread * 10) * (1 - spread) ** .56;
        for (const group of masks[index]) {
          ctx.fillStyle = group.color;
          for (const { x, y, dx, dy, arc, pace, size, brightness } of group.particles) {
            const drift = spread ** pace;
            ctx.globalAlpha = brightness * presence;
            ctx.fillRect(x + dx * drift, y + dy * drift + Math.sin(Math.PI * drift) * arc, size, size);
          }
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
        overlayShown = false;
        setNvipBox(null);
      }
    }

    function prepare() {
      cancelPrepare = undefined;
      if (!activity.current) return;
      const box = element.getBoundingClientRect();
      const title = heading.getBoundingClientRect();
      const nextWidth = Math.round(box.width);
      const nextHeight = Math.round(box.height);
      const anchor = {
        x: Math.round(title.left - box.left),
        y: Math.round(title.top - box.top),
        width: Math.round(title.width),
        height: Math.round(title.height),
      };
      if (!nextWidth || !nextHeight || !anchor.width || !anchor.height) return;
      const nextScale = Math.min(1.5, devicePixelRatio || 1, Math.sqrt(pixelBudget / (nextWidth * nextHeight)));
      if (masks.length && nextWidth === width && nextHeight === height && nextScale === scale
        && Object.keys(anchor).every(key => alignment[key] === anchor[key])) return;
      width = nextWidth;
      height = nextHeight;
      scale = nextScale;
      alignment = anchor;
      element.width = Math.floor(width * scale);
      element.height = Math.floor(height * scale);
      ctx.setTransform(scale, 0, 0, scale, 0, 0);
      letterSize = measureLetters(ctx, anchor.width, anchor.height);
      masks = makeMasks(anchor.width, anchor.height, letterSize, width, height, anchor.x, anchor.y);
      if (!masks.length) return;
      heldPhrase = -1;
      if (overlayShown) {
        setNvipBox({ left: anchor.x, top: anchor.y, width: anchor.width, height: anchor.height, size: letterSize });
      }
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
    sizes?.observe(heading);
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

  return (
    <>
      <canvas className="stardust-headline" ref={canvas} aria-hidden="true" />
      {nvipBox && showMotion && (
        <div
          className="nvip-hero-overlay"
          aria-hidden="true"
          style={{
            left: `${nvipBox.left}px`,
            top: `${nvipBox.top}px`,
            height: `${nvipBox.height}px`,
            fontSize: `${nvipBox.size}px`,
          }}
          onPointerEnter={() => { hovered.current = true; }}
          onPointerLeave={() => { hovered.current = false; }}
        >
          <span className="nvip-split-stage" data-text="NVIP">
            <span>NVIP</span>
            <span>NVIP</span>
            <span>NASA VISUAL INTELLIGENCE PLATFORM</span>
          </span>
        </div>
      )}
    </>
  );
}
