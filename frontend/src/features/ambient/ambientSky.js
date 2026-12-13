const layers = [
  { speed: 3.5, color: '#a7accd' },
  { speed: 6.5, color: '#b9d7fe' },
  { speed: 13, color: '#eee3cf' },
];

export function mountAmbientSky(canvas, {
  shootingStar, glow, density = 1, radiusScale = 1, speedScale = 1, twinkleDepth = .15, cometDelay = 3.2, reduced = false,
}) {
  const context = canvas.getContext('2d');
  if (!context) return null;

  let width = 0;
  let height = 0;
  let starLayers = [];
  let light;
  let elapsed = 0;
  let lastFrame = null;
  let frame = null;
  let visible = false;

  function nextComet(start) {
    return { start, x:Math.random()*.65, y:Math.random()*.55, slope:(Math.random()-.35)*.7, duration:.8+Math.random() };
  }
  let comet = nextComet(0.8 + Math.random() * cometDelay);
  function draw() {
    context.clearRect(0, 0, width, height);
    if (light) {
      context.globalAlpha = .22 + .045 * Math.sin(elapsed * .43);
      context.fillStyle = light;
      context.fillRect(0, 0, width, height);
    }
    for (const group of starLayers) {
      context.fillStyle = group.color;
      for (const star of group.stars) {
        const x = (star.x + elapsed * star.speed) % width;
        const y = (star.y + elapsed * star.speed * .32) % height;
        const edge = Math.min(1, x / 12, (width - x) / 12, y / 12, (height - y) / 12);
        const pulse = 1 - twinkleDepth + twinkleDepth * Math.sin(star.phase + elapsed * star.twinkle);
        context.globalAlpha = edge * star.brightness * pulse;
        context.beginPath();
        context.arc(x, y, star.radius, 0, 2 * Math.PI);
        context.fill();
      }
    }
    if (shootingStar && elapsed >= comet.start) {
      const progress = (elapsed-comet.start)/comet.duration;
      if (progress < 1) {
        const x = width * (comet.x + .4 * progress);
        const y = height * comet.y + width * .4 * progress * comet.slope;
        const tail = Math.min(130, width * .24);
        const gradient = context.createLinearGradient(x - tail, y - tail * comet.slope, x, y);
        gradient.addColorStop(0, 'transparent');
        gradient.addColorStop(0.65, '#8cb9f5cc');
        gradient.addColorStop(1, '#ffffff');
        context.globalAlpha = .88 * Math.sin(progress * Math.PI);
        context.strokeStyle = gradient;
        context.lineWidth = 2.0;
        context.beginPath();
        context.moveTo(x - tail, y - tail * comet.slope);
        context.lineTo(x, y);
        context.stroke();
        context.fillStyle = '#ffffff';
        context.beginPath();
        context.arc(x, y, 2.2, 0, Math.PI * 2);
        context.fill();
      } else comet = nextComet(elapsed + 2.2 + Math.random()*7);
    }
    context.globalAlpha = 1;
  }

  function resize() {
    const nextWidth = canvas.clientWidth;
    const nextHeight = canvas.clientHeight;
    if (!nextWidth || !nextHeight || (nextWidth === width && nextHeight === height)) return;
    width = nextWidth;
    height = nextHeight;
    const pixelRatio = Math.min(window.devicePixelRatio || 1, 1.5, 2048 / Math.max(width, height));
    canvas.width = Math.round(width * pixelRatio);
    canvas.height = Math.round(height * pixelRatio);
    context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
    const count = Math.min(96, Math.max(16, Math.round(width * height * density / 7200)));
    starLayers = layers.map((layer) => ({ color: layer.color, stars: [] }));
    for (let index = 0; index < count; index++) {
      const layerIndex = index % layers.length;
      const layer = layers[layerIndex];
      starLayers[layerIndex].stars.push({
        speed: layer.speed * speedScale,
        x: Math.random() * width,
        y: Math.random() * height,
        brightness: .42 + Math.random() * .47,
        radius: (.6 + Math.random() * (layerIndex === 2 ? 1.3 : .8)) * radiusScale,
        phase: Math.random() * 2 * Math.PI,
        twinkle: .8 + Math.random() * .95,
      });
    }
    if (glow) {
      light = context.createRadialGradient(width * .72, height * .45, 0, width * .72, height * .45, Math.max(width, height) * .62);
      light.addColorStop(0, glow);
      light.addColorStop(1, 'transparent');
    }
    draw();
  }

  function animate(now) {
    frame = requestAnimationFrame(animate);
    if (lastFrame !== null && now - lastFrame < 32) return;
    elapsed += lastFrame === null ? 0 : Math.min(.075, (now - lastFrame) / 1000);
    lastFrame = now;
    draw();
  }

  function stop() {
    if (frame !== null) cancelAnimationFrame(frame);
    frame = null;
    lastFrame = null;
  }

  function sync() {
    const state = reduced ? 'paused' : document.hidden ? 'hidden' : visible ? 'running' : 'offscreen';
    canvas.dataset.motion = state;
    if (state === 'running') {
      if (frame === null) frame = requestAnimationFrame(animate);
    } else stop();
  }

  const size = typeof ResizeObserver === 'function' ? new ResizeObserver(resize) : null;
  const intersection = typeof IntersectionObserver === 'function' ? new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    sync();
  }) : null;
  resize();
  size?.observe(canvas);
  intersection?.observe(canvas);
  sync();
  document.addEventListener('visibilitychange', sync);
  return {
    dispose() {
      stop();
      size?.disconnect();
      intersection?.disconnect();
      document.removeEventListener('visibilitychange', sync);
    },
  };
}
