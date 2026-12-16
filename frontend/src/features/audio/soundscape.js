const track = (file, title, isrc) => Object.freeze({
  file: `${import.meta.env?.BASE_URL ?? '/'}audio/music/${file}.ogg`,
  fallbackFile: `${import.meta.env?.BASE_URL ?? '/'}audio/music/${file}.mp3`,
  title,
  source: `https://incompetech.com/music/royalty-free/index.html?isrc=${isrc}`,
});

export const musicTracks = Object.freeze({
  celestial: track('almost-new', 'Almost New', 'USUAN1800008'),
  deepSpace: track('clean-soul', 'Clean Soul', 'USUAN1300033'),
  earth: track('friday-morning', 'Friday Morning', 'USUAN1100224'),
  study: track('backed-vibes-clean', 'Backed Vibes (clean)', 'USUAN1100479'),
});

const musicFallbacks = new Map(
  Object.values(musicTracks).map(({ file, fallbackFile }) => [file, fallbackFile]),
);

let cachedOggOpusSupport = null;

export function supportsOggOpus(createAudio) {
  if (typeof createAudio === 'function') {
    try {
      const audio = createAudio();
      return Boolean(audio?.canPlayType?.('audio/ogg; codecs="opus"'));
    } catch {
      return false;
    }
  }
  if (cachedOggOpusSupport !== null) return cachedOggOpusSupport;
  if (typeof document === 'undefined') return true;
  try {
    const probe = document.createElement('audio');
    cachedOggOpusSupport = Boolean(probe?.canPlayType?.('audio/ogg; codecs="opus"'));
  } catch {
    cachedOggOpusSupport = false;
  }
  return cachedOggOpusSupport;
}

export function preferredMusicUrl(url, oggSupported = supportsOggOpus()) {
  if (!url) return null;
  if (!oggSupported && musicFallbacks.has(url)) return musicFallbacks.get(url);
  return url;
}

export function fallbackMusicUrl(url) {
  return url && musicFallbacks.has(url) ? musicFallbacks.get(url) : null;
}

export function decodeAudio(context, bytes) {
  return new Promise((resolve, reject) => {
    let settled = false;
    const onSuccess = (buffer) => {
      if (!settled) {
        settled = true;
        resolve(buffer);
      }
    };
    const onError = (error) => {
      if (!settled) {
        settled = true;
        reject(error ?? new Error('Audio could not be decoded.'));
      }
    };
    try {
      // Support both modern Promise-returning decodeAudioData and legacy Safari callback-only WebKit.
      const result = context.decodeAudioData(bytes, onSuccess, onError);
      if (result && typeof result.then === 'function') {
        result.then(onSuccess, onError);
      }
    } catch (error) {
      onError(error);
    }
  });
}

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
const gainCeiling = .085;

export function createAtmosphere(fetchAudio = globalThis.fetch.bind(globalThis), reportFailure = () => {}) {
  const cache = new Map();
  const failed = new Set();
  let pending;
  let current;
  let retiring;
  let elementVoice;
  let targetLevel = 0;

  function releaseElement() {
    if (!elementVoice) return;
    const { audio } = elementVoice;
    elementVoice = undefined;
    audio.onerror = null;
    try { audio.pause(); } catch { /* Already paused. */ }
    try { audio.removeAttribute?.('src'); audio.load?.(); } catch { /* Optional cleanup. */ }
  }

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
    releaseElement();
    current = retiring = undefined;
    targetLevel = 0;
  }

  function dispose() {
    stop();
    cache.clear();
    failed.clear();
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
    if (!context || context.state !== 'running') {
      release(current);
      current = undefined;
      return;
    }
    release(retiring);
    const voice = current;
    retiring = voice;
    current = undefined;
    try {
      const time = context.currentTime;
      ramp(voice.bus, 0, time, crossfadeSeconds);
      voice.source.onended = () => {
        release(voice);
        if (retiring === voice) retiring = undefined;
      };
      voice.source.stop(time + crossfadeSeconds);
    } catch {
      release(voice);
      if (retiring === voice) retiring = undefined;
    }
  }

  function start(context, url, buffer) {
    releaseElement();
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

  function syncElementFallback(url, level, retry) {
    if (!url || typeof globalThis.Audio !== 'function') {
      releaseElement();
      return;
    }
    if (retry) failed.delete(url);
    if (failed.has(url)) {
      releaseElement();
      return;
    }
    const resolved = fallbackMusicUrl(url) ?? url;
    if (elementVoice?.url === url) {
      elementVoice.audio.volume = Math.max(0, Math.min(1, level));
      if (level > 0 && elementVoice.audio.paused) {
        const resuming = elementVoice;
        void Promise.resolve(resuming.audio.play()).catch(() => {
          if (resuming !== elementVoice) return;
          failed.add(url);
          reportFailure(url);
          releaseElement();
        });
      }
      return;
    }
    if (level === 0) {
      releaseElement();
      return;
    }
    releaseElement();
    try {
      const audio = new globalThis.Audio(resolved);
      audio.loop = true;
      audio.preload = 'auto';
      audio.volume = Math.max(0, Math.min(1, level));
      const voice = { url, audio };
      elementVoice = voice;
      audio.onerror = () => {
        if (elementVoice !== voice) return;
        failed.add(url);
        reportFailure(url);
        releaseElement();
      };
      void Promise.resolve(audio.play()).then(
        () => { if (elementVoice === voice) reportFailure(undefined); },
        () => {
          if (elementVoice === voice) {
            failed.add(url);
            reportFailure(url);
            releaseElement();
          }
        },
      );
    } catch {
      failed.add(url);
      reportFailure(url);
      releaseElement();
    }
  }

  function remember(url, buffer) {
    cache.delete(url);
    cache.set(url, buffer);
    if (cache.size > 2) cache.delete(cache.keys().next().value);
  }

  async function fetchBytes(fetchUrl, signal) {
    const response = await fetchAudio(fetchUrl, { signal });
    if (!response.ok) throw new Error('Soundscape could not be loaded.');
    return response.arrayBuffer();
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
    const primaryUrl = preferredMusicUrl(url);
    try {
      let buffer;
      try {
        const primaryBytes = await fetchBytes(primaryUrl, controller.signal);
        if (pending !== request || controller.signal.aborted) return;
        buffer = await decodeAudio(context, primaryBytes);
      } catch (decodeError) {
        const altUrl = primaryUrl === url ? fallbackMusicUrl(url) : null;
        if (!altUrl || pending !== request || controller.signal.aborted) throw decodeError;
        const altBytes = await fetchBytes(altUrl, controller.signal);
        if (pending !== request || controller.signal.aborted) return;
        buffer = await decodeAudio(context, altBytes);
      }
      if (!buffer || pending !== request || controller.signal.aborted || context.state !== 'running') return;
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

  function sync(context, url, volume, ducked, retry, allowElementFallback = false) {
    if (!volume) { stop(); return; }
    const multiplier = typeof ducked === 'number' ? ducked : (ducked ? .08 : 1);
    const level = gainCeiling * volume * multiplier;

    if (!context || context.state !== 'running') {
      if (allowElementFallback && !context) {
        targetLevel = level;
        syncElementFallback(url, level, retry);
        return;
      }
      stop();
      return;
    }

    releaseElement();
    if (targetLevel !== level) {
      targetLevel = level;
      const time = context.currentTime;
      if (current) ramp(current.bus, level, time, adjustmentSeconds);
      // Retiring audio must duck too, even when silenced to 0 during a route transition.
      if (retiring && multiplier < 1) ramp(retiring.bus, 0, time, adjustmentSeconds);
    }

    if (pending?.url !== url) cancelLoad();
    if (!url) { fadeOut(context); return; }
    if (current?.url === url || pending?.url === url) return;
    if (!current && !retiring && multiplier === 0) return;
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

  return { sync, stop, dispose };
}
