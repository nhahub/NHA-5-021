import { defaultPreferences } from './preferences.js';
import { createAtmosphere, soundscapes } from './soundscape.js';
import { playScientificSequence } from './scientificVoice.js';
import { audioEvents, tones } from './tones.js';

const cooldown = 160;
const gainCeiling = 0.075;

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
    if (status !== 'ready') return 'idle';
    if (science) return 'active';
    if (preferences.ambient && failedTrack && failedTrack === registry[scope]) return 'retry';
    return atmosphereRequested ? 'active' : 'idle';
  }

  function stopVoice(stop = true) {
    if (!voice) return;
    const { oscillator, envelope } = voice;
    voice = null;
    oscillator.onended = null;
    if (stop) {
      try { oscillator.stop(); } catch { /* Already stopped or never started. */ }
    }
    oscillator.disconnect();
    envelope.disconnect();
  }

  function syncAmbient(retry = false) {
    const allowed = preferences.enabled && preferences.ambient && atmosphereRequested;
    const asset = allowed && Object.hasOwn(registry, scope) ? registry[scope] : null;
    const volume = allowed ? preferences.ambientVolume / 100 : 0;
    const ducked = narration?.silenceAmbient ? 0 : Boolean(science || narration);
    try { atmosphere.sync(context, asset, volume, ducked, retry); }
    catch { atmosphere.stop(); }
  }

  function handleContextState() {
    if (status !== 'ready' || context?.state === 'running') return;
    deactivate();
  }

  function unlock(force = false, explicit = false, scientific = false) {
    if (!visible || !preferences.enabled) return Promise.resolve(false);
    activated = true;
    atmosphereRequested ||= explicit;
    const needsAtmosphere = atmosphereRequested && preferences.ambient && preferences.ambientVolume && hasAtmospheres;
    if ((!scientific && !needsAtmosphere && (!preferences.effects || !preferences.effectsVolume)) || status === 'unsupported' ||
      (status === 'blocked' && !force)) return Promise.resolve(false);
    if (pending) return pending;
    try {
      if (!context) {
        const AudioContextClass = getContext();
        if (!AudioContextClass) {
          setStatus('unsupported');
          return Promise.resolve(false);
        }
        context = new AudioContextClass();
        context.addEventListener('statechange', handleContextState);
      }
      if (context.state === 'running') {
        setStatus('ready');
        syncAmbient(explicit);
        return Promise.resolve(true);
      }
      const attemptRevision = revision;
      const resume = Promise.resolve(context.resume());
      const attempt = resume.then(
        () => revision === attemptRevision && context?.state === 'running',
        () => false,
      ).then((ready) => {
        if (pending === attempt) pending = null;
        if (revision === attemptRevision) {
          setStatus(ready ? 'ready' : 'blocked');
          if (ready) syncAmbient(explicit || atmosphereRequested);
        }
        return ready;
      });
      pending = attempt;
      return attempt;
    } catch {
      setStatus('blocked');
      return Promise.resolve(false);
    }
  }

  function play(event, fromPress = false) {
    if (!Object.hasOwn(tones, event) || !preferences.enabled || !preferences.effects ||
      !preferences.effectsVolume || !visible || !activated || science || narration || status !== 'ready' || context?.state !== 'running') return false;
    const hover = event === audioEvents.hover;
    if (hover && (!preferences.hoverEffects || fromPress)) return false;
    const time = now();
    const replacesHover = !hover && lastEvent === audioEvents.hover;
    if (!replacesHover && time - lastTone < (hover ? 320 : fromPress ? 80 : cooldown)) return false;
    if (voice && !fromPress && !replacesHover) return false;
    if (fromPress || replacesHover) stopVoice();

    const [from, to, duration] = tones[event];
    let oscillator, envelope;
    try {
      oscillator = context.createOscillator();
      envelope = context.createGain();
      const start = context.currentTime;
      const end = start + duration;
      oscillator.type = 'sine';
      oscillator.frequency.setValueAtTime(from, start);
      oscillator.frequency.linearRampToValueAtTime(to, end);
      envelope.gain.setValueAtTime(0, start);
      const level = gainCeiling * preferences.effectsVolume / 100 * (hover ? .26 : 1);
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
    pending = null;
    activated = false;
    atmosphereRequested = false;
    failedTrack = undefined;
    lastTone = -Infinity;
    stopVoice();
    atmosphere.stop();
    endScience('interrupted', true, false);
    endNarration(true);
    if (status === 'ready') setStatus('waiting');
  }

  async function trigger(event, force) {
    const request = revision;
    return await unlock(force, force) && revision === request && play(event);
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
    if (!context?.createMediaElementSource) return null;
    try {
      let bus = narrationOutputs.get(media);
      if (!bus) {
        bus = context.createGain();
        context.createMediaElementSource(media).connect(bus);
        narrationOutputs.set(media, bus);
      }
      bus.gain.value = preferences.effectsVolume / 100;
      bus.connect(context.destination);
      media.volume = 1;
      return bus;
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
      if (!next.effects || !next.effectsVolume) stopVoice();
      if (!next.hoverEffects && voice?.event === audioEvents.hover) stopVoice();
      syncAmbient();
      notify();
    },
    setVisible(next) {
      visible = next;
      if (!visible) {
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
    async press(cue) {
      const atPress = revision;
      if (await unlock(true, !atmosphereRequested) && revision === atPress) play(cue, true);
    },
    hover: () => play(audioEvents.hover),
    activate: () => unlock(true, true),
    startSonification,
    startNarration(owner, stop, media, options = {}) {
      const activeSpeech = Number.isFinite(preferences.speechVolume) ? preferences.speechVolume : 100;
      const channelReady = media ? preferences.effectsVolume : activeSpeech;
      if (!preferences.enabled || !channelReady || !visible || science) return false;
      if (narration?.owner === owner) return true;
      endNarration(true);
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
