const track = (file, title, isrc) => Object.freeze({
  file: `${import.meta.env?.BASE_URL ?? '/'}audio/music/${file}.ogg`,
  title,
  source: `https://incompetech.com/music/royalty-free/index.html?isrc=${isrc}`,
});

export const musicTracks = Object.freeze({
  celestial: track('almost-new', 'Almost New', 'USUAN1800008'),
  deepSpace: track('clean-soul', 'Clean Soul', 'USUAN1300033'),
  earth: track('friday-morning', 'Friday Morning', 'USUAN1100224'),
  study: track('backed-vibes-clean', 'Backed Vibes (clean)', 'USUAN1100479'),
});

export const soundscapes = Object.freeze({
  landing: musicTracks.celestial.file,
  accountEntry: musicTracks.celestial.file,
  hub: musicTracks.celestial.file,
  exoplanets: musicTracks.deepSpace.file,
  earth: musicTracks.earth.file,
  research: musicTracks.study.file,
  analytics: musicTracks.study.file,
  methodology: musicTracks.study.file,
  account: musicTracks.celestial.file,
  accessibility: musicTracks.celestial.file,
});

export function soundscapeScope(pathname) {
  if (pathname === '/') return 'landing';
  const section = pathname.split('/')[1];
  if (section === 'login' || section === 'register') return 'accountEntry';
  return Object.hasOwn(soundscapes, section) ? section : 'landing';
}

const crossfadeSeconds = 1.4;
const adjustmentSeconds = .12;
const gainCeiling = .12;

export function createAtmosphere(fetchAudio = globalThis.fetch.bind(globalThis), reportFailure = () => {}) {
  const cache = new Map();
  const failed = new Set();
  let pending;
  let current;
  let retiring;
  let targetLevel = 0;

  function release(voice) {
    if (!voice) return;
    voice.source.onended = null;
    try { voice.source.stop(); } catch { /* Already stopped. */ }
    voice.source.disconnect();
    voice.bus.disconnect();
  }

  function cancelLoad() {
    if (!pending) return;
    const request = pending;
    pending = undefined;
    clearTimeout(request.handoff);
    clearTimeout(request.timeout);
    request.controller.abort();
  }

  function stop() {
    cancelLoad();
    release(current);
    release(retiring);
    current = retiring = undefined;
    cache.clear();
  }

  function ramp(bus, level, time, duration) {
    if (bus.gain.cancelAndHoldAtTime) bus.gain.cancelAndHoldAtTime(time);
    else {
      const value = bus.gain.value;
      bus.gain.cancelScheduledValues(time);
      bus.gain.setValueAtTime(value, time);
    }
    bus.gain.linearRampToValueAtTime(level, time + duration);
  }

  function fadeOut(context) {
    if (!current) return;
    release(retiring);
    const voice = current;
    retiring = voice;
    current = undefined;
    const time = context.currentTime;
    ramp(voice.bus, 0, time, crossfadeSeconds);
    voice.source.onended = () => {
      release(voice);
      if (retiring === voice) retiring = undefined;
    };
    voice.source.stop(time + crossfadeSeconds);
  }

  function start(context, url, buffer) {
    if (retiring?.url === url) {
      release(retiring);
      retiring = undefined;
    }
    const time = context.currentTime;
    const source = context.createBufferSource();
    const bus = context.createGain();
    const voice = { url, source, bus };
    try {
      source.buffer = buffer;
      source.loop = true;
      bus.gain.setValueAtTime(0, time);
      source.connect(bus);
      bus.connect(context.destination);
      source.start(time);
      bus.gain.linearRampToValueAtTime(targetLevel, time + crossfadeSeconds);
      fadeOut(context);
      current = voice;
    } catch (error) {
      release(voice);
      throw error;
    }
  }

  function remember(url, buffer) {
    cache.delete(url);
    cache.set(url, buffer);
    if (cache.size > 2) cache.delete(cache.keys().next().value);
  }

  async function load(context, url) {
    const controller = new AbortController();
    const request = {
      url,
      controller,
      // Give cached or local files time to arrive for a crossfade without
      // leaving the prior workspace audible indefinitely on a slow request.
      handoff: setTimeout(() => fadeOut(context), 1000),
      timeout: setTimeout(() => controller.abort(), 30000),
    };
    pending = request;
    try {
      const response = await fetchAudio(url, { signal: controller.signal });
      if (!response.ok) throw new Error('Soundscape could not be loaded.');
      const bytes = await response.arrayBuffer();
      if (pending !== request || controller.signal.aborted) return;
      const buffer = await context.decodeAudioData(bytes);
      if (pending !== request || controller.signal.aborted || context.state !== 'running') return;
      remember(url, buffer);
      start(context, url, buffer);
      reportFailure(undefined);
    } catch {
      if (pending === request) {
        failed.add(url);
        reportFailure(url);
        fadeOut(context);
      }
    } finally {
      clearTimeout(request.handoff);
      clearTimeout(request.timeout);
      if (pending === request) pending = undefined;
    }
  }

  function sync(context, url, volume, ducked, retry) {
    if (!context || context.state !== 'running' || !volume) { stop(); return; }

    const multiplier = typeof ducked === 'number' ? ducked : (ducked ? .08 : 1);
    const level = gainCeiling * volume * multiplier;
    if (targetLevel !== level) {
      targetLevel = level;
      const time = context.currentTime;
      if (current) ramp(current.bus, level, time, adjustmentSeconds);
      // Retiring audio must duck too, even when a route transition is underway.
      if (retiring && ducked) ramp(retiring.bus, 0, time, adjustmentSeconds);
    }

    if (pending?.url !== url) cancelLoad();
    if (!url) { fadeOut(context); return; }
    if (current?.url === url || pending?.url === url) return;
    if (retry) failed.delete(url);
    if (failed.has(url)) { fadeOut(context); return; }
    const buffer = cache.get(url);
    if (buffer) {
      remember(url, buffer);
      start(context, url, buffer);
      return;
    }
    void load(context, url);
  }

  return { sync, stop };
}
