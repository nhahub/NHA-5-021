// Lightweight burst confetti on trusted button clicks; honors reduced motion.
const palette = ['#8cb9f5', '#ffea00', '#72c5b2', '#dfb883', '#b9a6e9', '#ffffff', '#7ba6ef'];

let canvas = null;
let ctx = null;
let particles = [];
let frameId = 0;

function ensureCanvas() {
  if (canvas && document.body.contains(canvas)) return canvas;
  canvas = document.createElement('canvas');
  canvas.className = 'nvip-confetti-canvas';
  canvas.setAttribute('aria-hidden', 'true');
  Object.assign(canvas.style, {
    position: 'fixed',
    inset: '0',
    width: '100vw',
    height: '100vh',
    pointerEvents: 'none',
    zIndex: '9999',
  });
  document.body.appendChild(canvas);
  ctx = canvas.getContext('2d');
  return canvas;
}

function step() {
  if (!canvas || !ctx) {
    frameId = 0;
    return;
  }
  const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
  const w = window.innerWidth;
  const h = window.innerHeight;
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  const next = [];
  for (const p of particles) {
    p.life += 1;
    if (p.life >= p.maxLife) continue;
    p.vx *= 0.96;
    p.vy = p.vy * 0.96 + p.gravity;
    p.x += p.vx;
    p.y += p.vy;
    p.rotation += p.spin;
    const alpha = Math.max(0, 1 - Math.pow(p.life / p.maxLife, 1.4));
    ctx.save();
    ctx.translate(p.x, p.y);
    ctx.rotate(p.rotation);
    ctx.globalAlpha = alpha;
    ctx.fillStyle = p.color;
    if (p.shape === 'rect') {
      ctx.fillRect(-p.size * 0.65, -p.size * 0.35, p.size * 1.3, p.size * 0.7);
    } else if (p.shape === 'diamond') {
      ctx.beginPath();
      ctx.moveTo(0, -p.size * 0.65);
      ctx.lineTo(p.size * 0.55, 0);
      ctx.lineTo(0, p.size * 0.65);
      ctx.lineTo(-p.size * 0.55, 0);
      ctx.closePath();
      ctx.fill();
    } else {
      ctx.beginPath();
      ctx.arc(0, 0, p.size * 0.45, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
    next.push(p);
  }
  particles = next;
  if (particles.length) {
    frameId = window.requestAnimationFrame(step);
  } else {
    frameId = 0;
    canvas.remove();
    canvas = null;
    ctx = null;
  }
}

export function burstConfetti(x, y) {
  if (typeof window === 'undefined' || typeof document === 'undefined') return;
  if (document.documentElement.dataset.reducedMotion === 'true' || document.hidden) return;
  if (!ensureCanvas() || !ctx) return;

  const shapes = ['rect', 'diamond', 'circle'];
  const count = 26;
  for (let i = 0; i < count; i += 1) {
    const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.35;
    const speed = 2.4 + Math.random() * 5.2;
    particles.push({
      x,
      y,
      vx: Math.cos(angle) * speed,
      vy: Math.sin(angle) * speed - 2.1,
      gravity: 0.16 + Math.random() * 0.08,
      size: 4.5 + Math.random() * 4.5,
      rotation: Math.random() * Math.PI * 2,
      spin: (Math.random() - 0.5) * 0.28,
      color: palette[i % palette.length],
      shape: shapes[i % shapes.length],
      life: 0,
      maxLife: 34 + Math.floor(Math.random() * 18),
    });
  }
  if (!frameId) {
    frameId = window.requestAnimationFrame(step);
  }
}
