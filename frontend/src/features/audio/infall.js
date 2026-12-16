// A one-shot, band-limited wind sweep over a descending gravitational rumble.
// Generate locally so playback never waits on a media request.
export function renderInfall(samples, rate, random = Math.random) {
  let low = 0, high = 0, phase = 0;
  for (let i = 0; i < samples.length; i++) {
    const t = i / (samples.length - 1);
    const swell = Math.sin(Math.PI * t ** 2) ** 1.5;
    const noise = random() * 2 - 1;
    low += (noise - low) * (1 - Math.exp(-6.28 * (540 + 3800 * swell) / rate));
    high += (noise - high) * (1 - Math.exp(-6.28 * (90 + 420 * t) / rate));
    phase += 2 * Math.PI * (158 - 111 * t * t) / rate;
    const bass = Math.sin(phase) + .42 * Math.sin(phase * 2);
    samples[i] = swell * (.6 * (low - high) + .26 * bass);
  }
}

function playMedia(duration, level) {
  if (typeof globalThis.Audio !== 'function') return undefined;
  try {
    const media = new Audio();
    media.volume = .46 * level;
    media.src = (import.meta.env?.BASE_URL ?? '/') + 'audio/effects/infall-' + duration + '.mp3';
    void Promise.resolve(media.play()).catch(() => {});
    return () => media.pause();
  } catch { return undefined; }
}

export function playInfall(context, duration, level) {
  if (context?.state !== 'running') return playMedia(duration, level);
  let source, volume;
  const release = () => {
    source?.disconnect();
    volume?.disconnect();
    source = volume = null;
  };
  try {
    const buffer = context.createBuffer(1, Math.ceil(context.sampleRate * duration / 1000), context.sampleRate);
    renderInfall(buffer.getChannelData(0), context.sampleRate);
    source = context.createBufferSource();
    source.buffer = buffer;
    volume = context.createGain();
    volume.gain.value = .46 * level;
    source.connect(volume);
    volume.connect(context.destination);
    source.onended = release;
    source.start();
    return () => {
      if (!source) return;
      source.onended = null;
      try { source.stop(); } finally { release(); }
    };
  } catch {
    // A missing Web Audio feature must never interrupt navigation.
    release();
    return playMedia(duration, level);
  }
}
