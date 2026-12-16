// Sample the moving controls in batches, then accelerate free particles down
// curved paths. Nothing is drawn beyond the existing transition duration.
export function streamParticles(elements, x, y, duration, gathering = false) {
  const origins = elements.filter(el => !el.matches('.ambient-sky,.auth-orbits'));
  const noop = () => {};
  if (!origins.length || document.hidden || document.documentElement.dataset.reducedMotion === 'true') return noop;
  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d');
  if (!ctx) return noop;
  canvas.className = 'accretion-trails';
  canvas.setAttribute('aria-hidden', 'true');
  const width = window.innerWidth, height = window.innerHeight;
  // Compress only the sideways arc on narrow screens. Distant particles
  // still start on their control and converge at the same event horizon.
  const arcX = Math.min(1, width / height);
  const arcY = Math.min(1, height / width);
  const ratio = Math.min(1.5, window.devicePixelRatio || 1);
  canvas.width = width * ratio;
  canvas.height = height * ratio;
  ctx.scale(ratio, ratio);
  ctx.lineCap = 'round';
  ctx.globalCompositeOperation = 'lighter';
  document.body.append(canvas);

  const start = performance.now();
  const particles = [];
  let frame, last = -100;
  const stop = () => {
    cancelAnimationFrame(frame);
    canvas.remove();
    document.removeEventListener('visibilitychange', stop);
    window.removeEventListener('resize', stop);
  };
  const emit = (elapsed) => {
    const boxes = origins.filter(el => el.isConnected).map(el => el.getBoundingClientRect())
      .filter(b => b.width > 4 && b.height > 4 && b.bottom > 0 && b.top < height && b.right > 0 && b.left < width);
    if (!boxes.length) return;
    const count = gathering ? 6 : width < 600 ? 18 : 26;
    for (let i = 0; i < count; i++) {
      const box = boxes[Math.floor(Math.random() * boxes.length)];
      const dx = box.left + box.width * Math.random() - x;
      const dy = box.top + box.height * Math.random() - y;
      const radius = Math.hypot(dx, dy);
      if (radius < 20) continue;
      const life = Math.min(duration - elapsed, (gathering ? .45 : .42) * duration * (1 + Math.random() * .85));
      particles.push({ dx, dy, born: elapsed, life, turn: .38 + Math.random() * .68,
        size: .65 + Math.random() * 1.25, px: x + dx, py: y + dy });
    }
  };

  function draw(now) {
    const elapsed = now - start;
    if (elapsed >= duration || !origins.some(el => el.isConnected)) return stop();
    if (elapsed < .78 * duration && elapsed - last > 42) {
      emit(elapsed);
      last = elapsed;
    }
    ctx.clearRect(0, 0, width, height);
    for (const p of particles) {
      const t = (elapsed - p.born) / p.life;
      if (t >= 1) continue;
      const radius = 1 - .22 * t - .78 * t * t;
      const angle = -p.turn * t * (1 + t);
      const c = Math.cos(angle), s = Math.sin(angle);
      const px = x + radius * (p.dx * c - p.dy * s * arcX);
      const py = y + radius * (p.dx * s * arcY + p.dy * c);
      const visibility = Math.min(1, t * 8, (1 - t) * 5) * (gathering ? .56 : 1);
      // Limit streaks on slow phones even when a frame is dropped.
      const scale = Math.min(1, (4 + 17 * t) / (Math.hypot(p.px - px, p.py - py) || 1));
      ctx.beginPath();
      ctx.moveTo(px + (p.px - px) * scale, py + (p.py - py) * scale);
      ctx.lineTo(px, py);
      ctx.lineWidth = p.size * 3;
      ctx.strokeStyle = '#92c7ff';
      ctx.globalAlpha = visibility * .18;
      ctx.stroke();
      ctx.lineWidth = p.size;
      ctx.strokeStyle = '#ffffff';
      ctx.globalAlpha = visibility;
      ctx.stroke();
      p.px = px;
      p.py = py;
    }
    frame = requestAnimationFrame(draw);
  }
  document.addEventListener('visibilitychange', stop);
  window.addEventListener('resize', stop);
  frame = requestAnimationFrame(draw);
  return stop;
}
