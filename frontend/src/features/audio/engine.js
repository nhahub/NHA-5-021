import { playInfall } from './infall.js';
import { defaultPreferences } from './preferences.js';
import { createAtmosphere, soundscapes } from './soundscape.js';
import { playScientificSequence } from './scientificVoice.js';
import { audioEvents, tones } from './tones.js';

const cooldown = 160;
const gainCeiling = 0.24;
const resumeTimeoutMs = 2500;
const resumeReissueGapMs = 250;

function isAppleWebKit() {
  const ua = globalThis.navigator?.userAgent ?? '';
  return /safari/i.test(ua) && !/chrome|chromium|crios|edg|opr|android/i.test(ua);
}

function primeAppleWebKit(context) {
  if (!isAppleWebKit() || typeof context?.createBuffer !== 'function' || typeof context?.createBufferSource !== 'function') return;
  try {
    const buffer = context.createBuffer(1, 1, 22050);
    const source = context.createBufferSource();
    source.buffer = buffer;
    source.connect(context.destination);
    source.start(0);
  } catch { /* Hardware already primed or unavailable. */ }
}

export function createAudioEngine({
  getContext = () => globalThis.AudioContext ?? globalThis.webkitAudioContext,
  fetchAudio,
  registry = soundscapes,
  now = () => performance.now(),
} = {}) {
  let failedTrack;
  const atmosphere = createAtmosphere(fetchAudio, (url) => { failedTrack = url; notify(); });
  const hasAtmospheres = Object.values(registry).some(Boolean);
  const listeners = new Set();
  const playbackListeners = new Set();
  const narrationOutputs = new WeakMap();
  let preferences = defaultPreferences;
  let context = null;
  let pending = null;
  let pendingExplicit = false;
  let pendingStarted = -Infinity;
  let settlePending = null;
  let resumeTimer = null;
  let stopInfall;
  let voice = null;
  let visible = true;
  let activated = false;
  let atmosphereRequested = false;
  let science = null;
  let narration = null;
  let scope = null;
  let revision = 0;
  let lastTone = -Infinity;
  let lastEvent;
  let status = 'waiting';

  function notify() {
    playbackListeners.forEach((listener) => listener());
  }

  function setStatus(next) {
    if (status !== next) {
      status = next;
      listeners.forEach((listener) => listener());
    }
    notify();
  }

  function getPlaybackState() {
    if (!preferences.enabled) return 'idle';
    if (narration) return 'active';
    if (status !== 'ready' && !nativePlayback()) return 'idle';
    if (science) return 'active';
    if (preferences.ambient && failedTrack && failedTrack === registry[scope]) return 'retry';
    return atmosphereRequested ? 'active' : 'idle';
  }

  function stopVoice(stop = true) {
    if (!voice) return;
    if (voice.media) {
      const { media } = voice;
      voice = null;
      media.onended = media.onerror = null;
      if (stop) media.pause();
      return;
    }
    const { oscillator, envelope } = voice;
    voice = null;
    oscillator.onended = null;
    if (stop) {
      if (context?.state === 'running') {
        try {
          envelope.gain?.cancelScheduledValues?.(context.currentTime);
          envelope.gain?.setValueAtTime?.(0, context.currentTime);
        } catch { /* Gain node already released. */ }
      }
      try { oscillator.stop(); } catch { /* Already stopped or never started. */ }
    }
    oscillator.disconnect();
    envelope.disconnect();
  }

  function nativePlayback() {
    return (status === 'unsupported' || status === 'blocked') && typeof globalThis.Audio === 'function';
  }

  function syncAmbient(retry = false) {
    const allowed = preferences.enabled && preferences.ambient && atmosphereRequested;
    const asset = allowed && Object.hasOwn(registry, scope) ? registry[scope] : null;
    const volume = allowed ? preferences.ambientVolume / 100 : 0;
    const ducked = narration?.silenceAmbient ? 0 : Boolean(science || narration);
    const elementFallback = nativePlayback();
    try { atmosphere.sync(elementFallback ? null : context, asset, volume, ducked, retry, elementFallback); }
    catch { atmosphere.stop(); }
  }

  function handleContextState() {
    if (pending && context?.state === 'running') {
      settlePending?.(true);
      return;
    }
    if (status === 'blocked' && activated && !pending && context?.state === 'running') {
      setStatus('ready');
      syncAmbient(true);
      return;
    }
    if (status !== 'ready' || context?.state === 'running') return;
    deactivate();
  }

  function unlock(force = false, explicit = false, scientific = false, gestureEnd = false) {
    if (!visible || !preferences.enabled) return Promise.resolve(false);
    activated = true;
    atmosphereRequested ||= explicit;
    const needsAtmosphere = atmosphereRequested && preferences.ambient && preferences.ambientVolume && hasAtmospheres;
    if (status === 'unsupported') {
      if (needsAtmosphere && typeof globalThis.Audio === 'function') syncAmbient(explicit);
      return Promise.resolve(false);
    }
    if ((!scientific && !needsAtmosphere && (!preferences.effects || !preferences.effectsVolume)) ||
      (status === 'blocked' && !force)) return Promise.resolve(false);
    if (explicit) pendingExplicit = true;
    if (pending) {
      // Real browsers (Chrome/Edge/Firefox/Safari) can leave context.resume() pending indefinitely
      // if an earlier attempt happened outside a gesture. Re-issue resume() inside a fresh gesture.
      if (force && context && context.state !== 'running' && context.state !== 'closed' &&
        (gestureEnd || now() - pendingStarted >= resumeReissueGapMs)) {
        const reissueRevision = revision;
        pendingStarted = now();
        try {
          primeAppleWebKit(context);
          void Promise.resolve(context.resume()).then(
            () => {
              if (revision === reissueRevision && context?.state === 'running') {
                settlePending?.(true);
              }
            },
            () => {},
          );
        } catch { /* Handled when attempt settles. */ }
      }
      return pending;
    }
    try {
      if (context?.state === 'closed') {
        context.removeEventListener('statechange', handleContextState);
        context = null;
      }
      if (!context) {
        const AudioContextClass = getContext();
        if (!AudioContextClass) {
          pendingExplicit = false;
          setStatus('unsupported');
          if (needsAtmosphere && typeof globalThis.Audio === 'function') syncAmbient(explicit);
          return Promise.resolve(false);
        }
        context = new AudioContextClass();
        context.addEventListener('statechange', handleContextState);
      }
      if (context.state === 'running') {
        const retry = pendingExplicit;
        pendingExplicit = false;
        setStatus('ready');
        syncAmbient(retry);
        return Promise.resolve(true);
      }
      const attemptRevision = revision;
      pendingStarted = now();
      primeAppleWebKit(context);
      const resume = Promise.resolve(context.resume());
      const attempt = new Promise((resolve) => {
        let finished = false;
        const finish = (ready) => {
          if (finished) return;
          finished = true;
          clearTimeout(resumeTimer);
          resumeTimer = null;
          if (settlePending === finish) settlePending = null;
          resolve(ready);
        };
        settlePending = finish;
        resumeTimer = setTimeout(() => {
          finish(revision === attemptRevision && context?.state === 'running');
        }, resumeTimeoutMs);
        resumeTimer.unref?.();
        resume.then(
          () => finish(revision === attemptRevision && context?.state === 'running'),
          () => finish(false),
        );
      }).then((ready) => {
        const retry = pendingExplicit;
        if (pending === attempt) {
          pending = null;
          pendingExplicit = false;
          pendingStarted = -Infinity;
        }
        if (revision === attemptRevision) {
          setStatus(ready ? 'ready' : 'blocked');
          if (ready || nativePlayback()) syncAmbient(retry);
        }
        return ready;
      });
      pending = attempt;
      return attempt;
    } catch {
      pendingExplicit = false;
      pendingStarted = -Infinity;
      setStatus('blocked');
      if (nativePlayback()) syncAmbient(explicit);
      return Promise.resolve(false);
    }
  }

  function play(event, fromPress = false) {
    const nativeMedia = nativePlayback();
    if (!Object.hasOwn(tones, event) || !preferences.enabled || !preferences.effects ||
      !preferences.effectsVolume || !visible || !activated || science || narration ||
      (!nativeMedia && (status !== 'ready' || context?.state !== 'running'))) return false;
    const hover = event === audioEvents.hover;
    if (hover && (!preferences.hoverEffects || fromPress)) return false;
    const time = now();
    const replacesHover = !hover && lastEvent === audioEvents.hover;
    if (!replacesHover && time - lastTone < (hover ? 320 : fromPress ? 80 : cooldown)) return false;
    if (voice && !fromPress && !replacesHover) return false;
    if (fromPress || replacesHover) stopVoice();

    const [baseFrom, baseTo, duration] = tones[event];
    const from = event === audioEvents.themeTransform && fromPress === 'to-dark' ? baseTo : baseFrom;
    const to = event === audioEvents.themeTransform && fromPress === 'to-dark' ? baseFrom : baseTo;
    const level = gainCeiling * preferences.effectsVolume / 100 * (hover ? .38 : 1);
    if (nativeMedia) {
      const media = new Audio();
      const name = event === audioEvents.themeTransform && fromPress === 'to-dark' ? event + '-dark' : event;
      const url = (import.meta.env?.BASE_URL ?? '/') + 'audio/effects/' + name + '.mp3';
      const cleanup = () => { if (voice?.media === media) stopVoice(false); };
      voice = { media, event };
      media.volume = level;
      media.onended = media.onerror = cleanup;
      media.src = url;
      try { void Promise.resolve(media.play()).catch(cleanup); }
      catch { cleanup(); return false; }
      lastTone = time;
      lastEvent = event;
      return true;
    }
    let oscillator, envelope;
    try {
      oscillator = context.createOscillator();
      envelope = context.createGain();
      const start = context.currentTime;
      const end = start + duration;
      oscillator.type = event === audioEvents.themeTransform ? 'triangle' : 'sine';
      oscillator.frequency.setValueAtTime(from, start);
      oscillator.frequency.linearRampToValueAtTime(to, end);
      envelope.gain.setValueAtTime(0, start);
      envelope.gain.linearRampToValueAtTime(level, start + (hover ? .012 : .008));
      envelope.gain.linearRampToValueAtTime(0, end);
      oscillator.connect(envelope);
      envelope.connect(context.destination);
      voice = { oscillator, envelope, event };
      oscillator.onended = () => stopVoice(false);
      oscillator.start(start);
      oscillator.stop(end);
      lastTone = time;
      lastEvent = event;
      return true;
    } catch {
      if (voice) stopVoice();
      else {
        oscillator?.disconnect();
        envelope?.disconnect();
      }
      setStatus('blocked');
      return false;
    }
  }

  function deactivate() {
    revision++;
    clearTimeout(resumeTimer);
    resumeTimer = null;
    settlePending?.(false);
    settlePending = null;
    pending = null;
    pendingExplicit = false;
    pendingStarted = -Infinity;
    activated = false;
    atmosphereRequested = false;
    failedTrack = undefined;
    lastTone = -Infinity;
    stopInfall?.();
    stopVoice();
    atmosphere.stop();
    endScience('interrupted', true, false);
    endNarration(true);
    if (status === 'ready') setStatus('waiting');
  }

  async function trigger(event, force) {
    const request = revision;
    await unlock(force, force);
    return revision === request && play(event);
  }

  function endScience(reason, notifyOwner, restore = true) {
    const old = science;
    if (!old) return;
    science = null;
    notify();
    old.voice?.stop();
    if (restore) syncAmbient();
    if (notifyOwner) old.onEnd(reason);
  }

  async function startSonification(owner, options, onEnd) {
    if (!preferences.enabled || !visible) return null;
    endNarration(true);
    endScience('interrupted', true, false);
    stopInfall?.();
    stopVoice();
    const request = { owner, onEnd };
    science = request;
    const ready = await unlock(true, false, true);
    if (science !== request) return null;
    if (ready) {
      try {
        request.voice = playScientificSequence(context, options, () => {
          if (science === request) endScience('completed', true);
        });
        return request.voice.elapsed;
      } catch { /* Browser audio scheduling failed. */ }
    }
    endScience('interrupted', false);
    return null;
  }

  function endNarration(interrupt) {
    const prior = narration;
    if (!prior) return;
    narration = null;
    if (interrupt) prior.stop();
    prior.bus?.disconnect();
    syncAmbient();
    notify();
  }

  function narrationOutput(media) {
    if (!media) return null;
    void unlock(true, false, true);
    if (!context || context.state === 'closed' || !context.createMediaElementSource) return null;
    try {
      let entry = narrationOutputs.get(media);
      if (entry && entry.context !== context) return null;
      // Avoid hijacking an <audio> element into a suspended AudioContext on Safari/Firefox/Chrome,
      // which can silence the first playback; fall back to native media.volume until context is running.
      if (!entry && context.state !== 'running') return null;
      if (!entry) {
        const bus = context.createGain();
        context.createMediaElementSource(media).connect(bus);
        entry = { context, bus };
        narrationOutputs.set(media, entry);
      }
      entry.bus.gain.value = preferences.effectsVolume / 100;
      entry.bus.connect(context.destination);
      media.volume = 1;
      return entry.bus;
    } catch { return null; }
  }

  return {
    getStatus: () => status,
    getPlaybackState,
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    subscribePlayback(listener) {
      playbackListeners.add(listener);
      return () => playbackListeners.delete(listener);
    },
    setPreferences(next) {
      const prior = preferences;
      preferences = next;
      if (prior.enabled && !next.enabled) deactivate();
      const speechLevel = Number.isFinite(next.speechVolume) ? next.speechVolume : 100;
      if (narration && (narration.media ? !next.effectsVolume : !speechLevel)) endNarration(true);
      if (narration?.bus) narration.bus.gain.value = next.effectsVolume / 100;
      else if (narration?.media) narration.media.volume = next.effectsVolume / 100;
      if (!next.effects || !next.effectsVolume) {
        stopInfall?.();
        stopVoice();
      }
      if (!next.hoverEffects && voice?.event === audioEvents.hover) stopVoice();
      syncAmbient();
      notify();
    },
    setVisible(next) {
      visible = next;
      if (!visible) {
        stopInfall?.();
        stopVoice();
        lastTone = -Infinity;
        endScience('interrupted', true);
        endNarration(true);
      }
    },
    setScope(next) {
      if (scope !== next) endNarration(true);
      scope = next;
      syncAmbient();
      notify();
    },
    async press(cue, direction = true) {
      const atPress = revision;
      await unlock(true, !atmosphereRequested);
      return revision === atPress && play(cue, direction);
    },
    infall(duration) {
      if (!visible || !preferences.enabled || !preferences.effects || !preferences.effectsVolume ||
          narration || science) return;
      stopInfall?.();
      stopInfall = playInfall(context, duration, preferences.effectsVolume / 100);
    },
    hover: () => play(audioEvents.hover),
    activate: () => unlock(true, true),
    confirmGesture: () => unlock(true, true, false, true),
    startSonification,
    startNarration(owner, stop, media, options = {}) {
      const activeSpeech = Number.isFinite(preferences.speechVolume) ? preferences.speechVolume : 100;
      const channelReady = media ? preferences.effectsVolume : activeSpeech;
      if (!preferences.enabled || !channelReady || !visible || science) return false;
      if (narration?.owner === owner) return true;
      endNarration(true);
      stopInfall?.();
      stopVoice();
      const bus = narrationOutput(media);
      if (media && !bus) media.volume = preferences.effectsVolume / 100;
      narration = { owner, stop, bus, media, silenceAmbient: Boolean(options?.silenceAmbient) };
      syncAmbient();
      notify();
      return true;
    },
    stopNarration(owner) { if (narration?.owner === owner) endNarration(false); },
    stopSonification(owner) { if (science?.owner === owner) endScience('stopped', false); },
    preview: (event) => trigger(event, true),
    navigate: () => trigger(audioEvents.navigation, false),
    select: () => trigger(audioEvents.selection, false),
    play,
    dispose() {
      deactivate();
      atmosphere.dispose();
      const closing = context;
      context = null;
      if (closing) {
        closing.removeEventListener('statechange', handleContextState);
        if (closing.state !== 'closed') {
          try { Promise.resolve(closing.close()).catch(() => {}); } catch { /* Optional audio. */ }
        }
      }
    },
  };
}
