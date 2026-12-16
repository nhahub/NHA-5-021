import assert from 'node:assert/strict';
import test from 'node:test';
import { createAudioEngine } from '../src/features/audio/engine.js';
import { createNavigationHandler } from '../src/features/audio/navigation.js';
import { defaultPreferences, readPreferences, storageKey, validatePreferences, writePreferences } from '../src/features/audio/preferences.js';
import {
  decodeAudio,
  preferredMusicUrl,
  soundscapeScope,
  soundscapes,
  supportsOggOpus,
} from '../src/features/audio/soundscape.js';
import { audioEvents } from '../src/features/audio/tones.js';

const enabled = { ...defaultPreferences, enabled: true };
const muted = { ...enabled, enabled: false };
const asset = '/test-soundscape.ogg';
const flushAudio = () => new Promise(setImmediate);

function navigationClick(href, attributes = {}, tweaks = {}) {
  const location = new URL('https://nvip.example/research/assistant');
  const url = new URL(href, location);
  const values = { href, ...attributes };
  return {
    button: 0,
    currentTarget: {
      tagName: 'A', origin: url.origin, pathname: url.pathname, target: values.target,
      ownerDocument: { defaultView: { location } },
      hasAttribute: (name) => Object.hasOwn(values, name),
      getAttribute: (name) => values[name] ?? null,
    },
    ...tweaks,
  };
}

test('only primary activations of internal links to a different pathname play navigation audio', () => {
  let plays = 0;
  const handle = createNavigationHandler(() => { plays++; });
  for (const href of ['/research/assistant', '/research/assistant/', '#section', '?q=test', 'https://other.example/research']) {
    handle(navigationClick(href));
  }
  for (const attributes of [{ 'aria-disabled': 'true' }, { disabled: '' }, { download: '' }, { target: '_blank' }]) {
    handle(navigationClick('/research/literature', attributes));
  }
  for (const tweaks of [{ defaultPrevented: true }, { button: 1 }, { metaKey: true }, { ctrlKey: true },
    { shiftKey: true }, { altKey: true }, { currentTarget: { tagName: 'BUTTON' } }]) {
    handle(navigationClick('/research/literature', {}, tweaks));
  }
  assert.equal(plays, 0);
  handle(navigationClick('/research/literature', {}, { detail: 1 }));
  handle(navigationClick('/research', { target: '_self' }, { detail: 0 }));
  assert.equal(plays, 2);
});

test('nested handlers play at most once per native click while separate clicks remain eligible', () => {
  let plays = 0;
  const handle = createNavigationHandler(() => { plays++; });
  const nativeEvent = {};
  handle(navigationClick('/research', {}, { nativeEvent, defaultPrevented: true }));
  handle(navigationClick('/research', {}, { nativeEvent }));
  handle(navigationClick('/hub', {}, { nativeEvent }));
  assert.equal(plays, 1);
  handle(navigationClick('/hub', {}, { nativeEvent: {} }));
  assert.equal(plays, 2);
});

function mockAudio({ resume, load, decode, registry = soundscapes } = {}) {
  const calls = { contexts: [], oscillators: [], gains: [], sources: [], requests: [], resumes: 0 };
  let time = 1000;
  class AudioContextMock {
    state = 'suspended';
    currentTime = 2;
    destination = {};
    listeners = new Map();
    constructor() { calls.contexts.push(this); }
    addEventListener(name, handler) { this.listeners.set(name, handler); }
    removeEventListener(name) { this.listeners.delete(name); }
    resume() {
      calls.resumes++;
      if (resume) return resume(this);
      this.state = 'running';
      return Promise.resolve();
    }
    createOscillator() {
      const frequencies = [];
      const node = { frequencies, frequency: { setValueAtTime: (...args) => frequencies.push(args), linearRampToValueAtTime() {} }, stops: [], started: false,
        connect(target) { return target; }, disconnect() { this.disconnected = true; },
        start() { this.started = true; }, stop(at) { this.stops.push(at); } };
      calls.oscillators.push(node);
      return node;
    }
    createGain() {
      const ramps = [];
      const node = { ramps, gain: { cancelAndHoldAtTime() {}, setValueAtTime() {}, linearRampToValueAtTime: (...args) => ramps.push(args) },
        connect(target) { return target; }, disconnect() { this.disconnected = true; } };
      calls.gains.push(node);
      return node;
    }
    createBufferSource() {
      const source = { stops: [], start() { this.started = true; }, stop(at) { this.stops.push(at); },
        connect(target) { return target; }, disconnect() { this.disconnected = true; } };
      calls.sources.push(source);
      return source;
    }
    decodeAudioData(bytes) { return decode ? decode(bytes) : Promise.resolve(bytes); }
    close() { this.state = 'closed'; return Promise.resolve(); }
  }
  function fetchAudio(url, { signal }) {
    calls.requests.push({ url, signal });
    return load ? load(url, signal) : Promise.resolve({ ok: true, arrayBuffer: async () => url });
  }
  const engine = createAudioEngine({ getContext: () => AudioContextMock, fetchAudio, registry, now: () => time });
  return { engine, calls, advance: (amount) => { time += amount; } };
}

test('shared navigation and menu gestures obey master mute, effects preference, and volume', async () => {
  const { engine, calls } = mockAudio();
  const attempts = [];
  const handle = createNavigationHandler(() => attempts.push(engine.navigate()));
  for (const preferences of [muted, { ...enabled, effects: false }, { ...enabled, effectsVolume: 0 }]) {
    engine.setPreferences(preferences);
    handle(navigationClick('/hub'));
    assert.equal(await attempts.at(-1), false);
    assert.equal(await engine.select(), false);
  }
  assert.equal(calls.contexts.length, 0);
  assert.equal(calls.oscillators.length, 0);
  engine.setPreferences(enabled);
  handle(navigationClick('/hub'));
  assert.equal(await attempts.at(-1), true);
  assert.equal(await engine.select(), false);
  assert.equal(calls.oscillators.length, 1);
  engine.dispose();
});

test('preferences default to enabled and accept only validated, versioned browser-local preferences', () => {
  const data = new Map();
  const getStorage = () => ({ getItem: (key) => data.get(key), setItem: (...args) => data.set(...args) });
  assert.deepEqual(readPreferences(getStorage), { enabled: true, ambient: true, effects: true, hoverEffects: true, ambientVolume: 20, effectsVolume: 30, speechVolume: 100 });
  for (const value of ['bad JSON', '{"version":2,"preferences":{"enabled":true}}', 'null']) {
    data.set(storageKey, value);
    assert.deepEqual(readPreferences(getStorage), defaultPreferences);
  }
  data.set(storageKey, JSON.stringify({ version: 1, preferences: { enabled: true, ambient: true, effects: true, hoverEffects: true, ambientVolume: 20, effectsVolume: 30 } }));
  assert.deepEqual(readPreferences(getStorage), { ...defaultPreferences, speechVolume: 100 });
  assert.equal(writePreferences({ ...enabled, effects: false, effectsVolume: 0, ambientVolume: 101, account: 'discard' }, getStorage), true);
  assert.deepEqual(JSON.parse(data.get(storageKey)), { version: 1, preferences: { ...enabled, effects: false, effectsVolume: 0 } });
  assert.deepEqual(readPreferences(getStorage), { ...enabled, effects: false, effectsVolume: 0 });
  assert.deepEqual(validatePreferences({ enabled: 1, ambient: 'yes', effectsVolume: -1, ambientVolume: NaN }), defaultPreferences);
  assert.equal(readPreferences(() => { throw Error('unavailable'); }), defaultPreferences);
  assert.equal(writePreferences(enabled, () => ({ setItem() { throw Error('denied'); } })), false);
  assert.equal(writePreferences(enabled, () => undefined), false);
  writePreferences(defaultPreferences, getStorage);
  assert.deepEqual(readPreferences(getStorage), defaultPreferences);
});

test('initialization requires activation and empty soundscapes never allocate media', async () => {
  const { engine, calls } = mockAudio({ registry: {} });
  engine.setScope(soundscapeScope('/research/assistant'));
  assert.equal(engine.getStatus(), 'waiting');
  assert.equal(calls.contexts.length, 0);
  engine.setPreferences(enabled);
  assert.equal(engine.play(audioEvents.success), false);
  engine.setScope(soundscapeScope('/'));
  assert.equal(calls.contexts.length, 0);
  assert.equal(calls.requests.length, 0);
  await Promise.all([engine.activate(), engine.activate()]);
  assert.equal(engine.getStatus(), 'ready');
  assert.equal(calls.contexts.length, 1);
  assert.equal(calls.resumes, 1);
  assert.equal(calls.oscillators.length, 0);
  assert.equal(await engine.navigate(), true);
  assert.equal(calls.oscillators.length, 1);
  assert.equal(calls.requests.length, 0);
  assert.equal(soundscapeScope('/account'), 'account');
  engine.dispose();
  assert.equal(calls.contexts[0].state, 'closed');
  assert.equal(calls.contexts[0].listeners.size, 0);
});

test('music fetches only after explicit activation, continues across shared routes and reuses recent tracks', async () => {
  const { engine, calls } = mockAudio();
  engine.setScope('landing');
  engine.setScope('accountEntry');
  engine.setScope('hub');
  engine.setPreferences({ ...enabled, effects: false });
  await engine.navigate();
  assert.equal(calls.contexts.length, 0);
  assert.equal(calls.requests.length, 0);
  await engine.activate();
  await flushAudio();
  assert.equal(calls.contexts.length, 1);
  assert.deepEqual(calls.requests.map(({ url }) => url), [soundscapes.landing]);
  const [landing] = calls.sources;
  assert.equal(landing.loop, true);
  assert.equal(landing.started, true);
  assert.deepEqual(calls.gains[0].ramps[0], [.017, 3.4]);
  engine.setScope('landing');
  engine.setPreferences({ ...enabled, effects: false, ambientVolume: 55 });
  assert.equal(calls.sources.length, 1);
  assert.deepEqual(calls.gains[0].ramps.at(-1), [.085 * .55, 2.12]);
  engine.setScope('exoplanets');
  await flushAudio();
  assert.equal(calls.sources.length, 2);
  assert.deepEqual(landing.stops, [3.4]);
  assert.deepEqual(calls.gains[0].ramps.at(-1), [0, 3.4]);
  engine.setScope('research');
  await flushAudio();
  assert.equal(landing.disconnected, true);
  assert.equal(calls.sources.filter((node) => !node.disconnected).length, 2);
  engine.setScope('analytics');
  assert.equal(calls.sources.length, 3);
  engine.setScope('exoplanets');
  assert.equal(calls.requests.length, 3);
  assert.equal(calls.sources.at(-1).buffer, soundscapes.exoplanets);
  engine.setScope('methodology');
  assert.equal(calls.requests.length, 3);
  const last = calls.sources.at(-1);
  assert.ok(last.started && !last.disconnected);
  engine.setPreferences({ ...enabled, ambient: false });
  assert.ok(calls.sources.every((node) => node.disconnected));
  assert.equal(calls.oscillators.length, 0);
  engine.dispose();
});

test('sonification schedules only pitched observations and releases the single voice on interruption', async () => {
  const { engine, calls } = mockAudio();
  const owner = {};
  const stops = [];
  const plan = { frames: [{ frequency: 220 }, { frequency: null }, { frequency: 440 }], duration: 9, offset: 1, volume: .25 };
  engine.setPreferences(muted);
  assert.equal(await engine.startSonification(owner, plan, () => {}), null);
  engine.setPreferences({ ...enabled, effects: false, ambient: false });
  const elapsed = await engine.startSonification(owner, plan, (reason) => stops.push(reason));
  assert.equal(elapsed(), 1);
  const [voice] = calls.oscillators;
  assert.deepEqual(voice.frequencies, [[220, 2], [440, 7]]);
  assert.deepEqual(voice.stops, [10]);
  assert.equal(engine.play(audioEvents.navigation), false);
  engine.setPreferences(muted);
  assert.equal(voice.disconnected, true);
  assert.deepEqual(stops, ['interrupted']);
  engine.setPreferences(enabled);
  await engine.startSonification(owner, plan, (reason) => stops.push(reason));
  const next = calls.oscillators[1];
  next.onended();
  assert.equal(next.disconnected, true);
  assert.deepEqual(stops, ['interrupted', 'completed']);
  engine.dispose();
});

test('a device suspension clears readiness until the next intentional gesture', async () => {
  const { engine, calls } = mockAudio();
  engine.setPreferences(enabled);
  assert.equal(await engine.preview(audioEvents.navigation), true);
  const [context] = calls.contexts;
  context.state = 'suspended';
  context.listeners.get('statechange')();
  assert.equal(engine.getStatus(), 'waiting');
  assert.equal(calls.oscillators[0].disconnected, true);
  assert.equal(engine.play(audioEvents.selection), false);
  await engine.activate();
  assert.equal(engine.getStatus(), 'ready');
  assert.equal(calls.contexts.length, 1);
  engine.dispose();
});

test('volume, readiness, rate limits, visibility and cleanup gate tones', async () => {
  const { engine, calls, advance } = mockAudio();
  const statuses = [];
  const unsubscribe = engine.subscribe(() => statuses.push(engine.getStatus()));
  engine.setPreferences(enabled);
  await engine.activate();
  assert.equal(engine.play('missingEvent'), false);
  assert.equal(engine.play(audioEvents.analysisComplete), true);
  const [first] = calls.oscillators;
  assert.equal(first.type, 'sine');
  assert.ok(Math.abs(calls.gains[0].ramps[0][0] - 0.072) < 1e-10);
  assert.equal(calls.gains[0].ramps[1][0], 0);
  assert.equal(engine.play(audioEvents.navigation), false);
  first.onended();
  assert.equal(first.disconnected, true);
  assert.equal(calls.gains[0].disconnected, true);
  assert.equal(engine.play(audioEvents.navigation), false);
  advance(161);
  engine.setPreferences({ ...enabled, effectsVolume: 0 });
  assert.equal(engine.play(audioEvents.navigation), false);
  engine.setPreferences({ ...enabled, effectsVolume: 100 });
  assert.equal(engine.play(audioEvents.navigation), true);
  assert.equal(calls.gains[1].ramps[0][0], 0.24);
  engine.setVisible(false);
  assert.equal(calls.oscillators[1].onended, null);
  assert.equal(calls.oscillators[1].disconnected, true);
  assert.equal(await engine.preview(audioEvents.warning), false);
  engine.setVisible(true);
  assert.equal(await engine.navigate(), true);
  assert.equal(calls.contexts.length, 1);
  engine.setPreferences(muted);
  assert.equal(calls.oscillators[2].disconnected, true);
  assert.equal(engine.play(audioEvents.warning), false);
  unsubscribe();
  assert.deepEqual(statuses, ['ready', 'waiting']);
  engine.dispose();
});

test('ambient and effects are independent and master mute stops both immediately', async () => {
  const { engine, calls } = mockAudio({ registry: { hub: asset } });
  engine.setScope('hub');
  engine.setPreferences({ ...muted, ambientVolume: 64, effects: false });
  assert.equal(await engine.activate(), false);
  assert.equal(calls.requests.length, 0);
  engine.setPreferences({ ...enabled, ambientVolume: 64, effects: false });
  assert.equal(calls.requests.length, 0);
  await engine.activate();
  await flushAudio();
  const [first] = calls.sources;
  assert.equal(first.started, true);
  assert.equal(first.loop, true);
  assert.deepEqual(calls.gains[0].ramps[0], [.085 * .64, 3.4]);
  assert.equal(calls.contexts.length, 1);
  engine.setPreferences({ ...enabled, ambientVolume: 45 });
  await engine.activate();
  await engine.preview(audioEvents.selection);
  assert.deepEqual(calls.gains[0].ramps.at(-1), [.085 * .45, 2.12]);
  assert.equal(calls.requests.length, 1);
  engine.setPreferences({ ...enabled, ambient: false });
  assert.equal(first.disconnected, true);
  assert.equal(calls.oscillators[0].disconnected, undefined);
  engine.setPreferences(enabled);
  await flushAudio();
  const second = calls.sources[1];
  engine.setPreferences(muted);
  assert.equal(second.disconnected, true);
  assert.equal(calls.oscillators[0].disconnected, true);
  engine.dispose();
});

test('unavailable APIs and blocked playback fail quietly and only explicit retry retries a blocked effect', async () => {
  const unavailable = createAudioEngine({ getContext: () => undefined });
  unavailable.setPreferences(enabled);
  assert.equal(await unavailable.navigate(), false);
  assert.equal(unavailable.getStatus(), 'unsupported');

  const broken = createAudioEngine({ getContext: () => class { constructor() { throw Error('device'); } } });
  broken.setPreferences(enabled);
  assert.equal(await broken.activate(), false);
  assert.equal(broken.getStatus(), 'blocked');

  const { engine, calls } = mockAudio({ resume: () => Promise.reject(Error('autoplay')) });
  engine.setPreferences(enabled);
  assert.equal(await engine.navigate(), false);
  assert.equal(await engine.navigate(), false);
  assert.equal(calls.resumes, 1);
  assert.equal(await engine.preview(audioEvents.navigation), false);
  assert.equal(calls.resumes, 2);
  assert.equal(calls.contexts.length, 1);
  assert.equal(calls.oscillators.length, 0);
  engine.dispose();
});

test('a pending activation cannot play after mute, visibility loss, or disposal', async () => {
  for (const interrupt of [(engine) => engine.setPreferences(muted), (engine) => engine.setVisible(false),
    (engine) => engine.dispose()]) {
    let complete;
    const { engine, calls } = mockAudio({ resume: (context) => new Promise((resolve) => {
      complete = () => { if (context.state !== 'closed') context.state = 'running'; resolve(); };
    }) });
    engine.setPreferences(enabled);
    const preview = engine.preview(audioEvents.navigation);
    interrupt(engine);
    complete();
    assert.equal(await preview, false);
    assert.equal(calls.oscillators.length, 0);
    engine.dispose();
  }
});

test('failed requests and corrupt audio suppress automatic retries and leave effects available', async () => {
  const other = '/second-test-fixture.ogg';
  const { engine, calls } = mockAudio({ registry: { hub: asset, earth: other },
    load: async (url) => ({ ok: url === other, arrayBuffer: async () => url }),
    decode: async () => { throw Error('cannot decode'); } });
  engine.setScope('hub');
  engine.setPreferences(enabled);
  await engine.activate();
  await flushAudio();
  engine.setScope('hub');
  assert.equal(calls.requests.length, 1);
  engine.setScope('earth');
  await flushAudio();
  assert.equal(calls.requests.length, 2);
  engine.setScope('earth');
  assert.equal(calls.requests.length, 2);
  assert.equal(await engine.preview(audioEvents.warning), true);
  await flushAudio();
  await engine.activate();
  await flushAudio();
  assert.equal(calls.requests.length, 4);
  assert.equal(calls.sources.length, 0);
  engine.dispose();
});

test('loading aborts on navigation or hide and late decodes cannot start background audio', async () => {
  let complete;
  const { engine, calls } = mockAudio({ decode: (bytes) => new Promise((resolve) => { complete = () => resolve(bytes); }) });
  engine.setScope('hub');
  engine.setPreferences(enabled);
  await engine.activate();
  await flushAudio();
  const completeHub = complete;
  engine.setScope('earth');
  assert.equal(calls.requests[0].signal.aborted, true);
  completeHub();
  await flushAudio();
  assert.equal(calls.sources.length, 0);
  engine.setVisible(false);
  assert.equal(calls.requests[1].signal.aborted, false);
  complete();
  await flushAudio();
  assert.equal(calls.sources.length, 1);
  engine.setVisible(true);
  engine.setScope('earth');
  assert.equal(calls.requests.length, 2);
  engine.dispose();
});

test('science ducks an active soundscape, including a retiring track, and restores ambient gain', async () => {
  const { engine, calls } = mockAudio();
  engine.setScope('hub');
  engine.setPreferences(enabled);
  await engine.activate();
  await flushAudio();
  engine.setScope('exoplanets');
  await flushAudio();
  const owner = {};
  const elapsed = await engine.startSonification(owner, { frames: [{ frequency: 330 }], duration: 8, offset: 0, volume: .25 }, () => {});
  assert.equal(elapsed(), 0);
  assert.deepEqual(calls.gains[0].ramps.at(-1), [0, 2.12]);
  assert.deepEqual(calls.gains[1].ramps.at(-1), [.017 * .08, 2.12]);
  engine.stopSonification(owner);
  assert.deepEqual(calls.gains[1].ramps.at(-1), [.017, 2.12]);
  engine.dispose();
});

test('one narration ducks music, releases the mix and yields to mute or scientific playback', async () => {
  const { engine, calls } = mockAudio();
  engine.setScope('hub');
  engine.setPreferences(enabled);
  await engine.activate();
  await flushAudio();
  const first = {};
  const second = {};
  let stops = 0;
  const interrupt = () => { stops++; };
  assert.equal(engine.startNarration(first, interrupt), true);
  assert.deepEqual(calls.gains[0].ramps.at(-1), [.017 * .08, 2.12]);
  assert.equal(engine.startNarration(second, interrupt), true);
  assert.equal(stops, 1);
  engine.stopNarration(first);
  assert.deepEqual(calls.gains[0].ramps.at(-1), [.017 * .08, 2.12]);
  engine.stopNarration(second);
  assert.equal(calls.gains[0].ramps.at(-1)[0], .017);
  engine.setPreferences({ ...enabled, effectsVolume: 0, speechVolume: 100 });
  assert.equal(engine.startNarration(first, interrupt, undefined, { silenceAmbient: true }), true);
  assert.deepEqual(calls.gains[0].ramps.at(-1), [0, 2.12]);
  engine.stopNarration(first);
  assert.deepEqual(calls.gains[0].ramps.at(-1), [.017, 2.12]);
  engine.setPreferences(enabled);
  engine.startNarration(first, interrupt);
  await engine.startSonification(second, { frames: [{ frequency: 330 }], duration: 8, offset: 0, volume: .25 }, () => {});
  assert.equal(stops, 2);
  assert.equal(engine.startNarration(first, interrupt), false);
  engine.stopSonification(second);
  engine.startNarration(first, interrupt);
  engine.setPreferences({ ...enabled, enabled: false });
  assert.equal(stops, 3);
  assert.equal(engine.startNarration(first, interrupt), false);
  engine.dispose();
});

test('directional theme transform cue plays rising or falling triangle chime', async () => {
  const { engine, calls, advance } = mockAudio();
  engine.setPreferences(enabled);
  assert.equal(await engine.press(audioEvents.themeTransform, true), true);
  assert.equal(calls.oscillators.at(-1).type, 'triangle');
  assert.equal(calls.oscillators.at(-1).frequencies[0][0], 320);
  advance(90);
  assert.equal(await engine.press(audioEvents.themeTransform, 'to-dark'), true);
  assert.equal(calls.oscillators.at(-1).frequencies[0][0], 880);
  engine.dispose();
});

test('silenceAmbient (ducked = 0) silences retiring crossfading tracks and restores on stop', async () => {
  const { engine, calls } = mockAudio();
  engine.setScope('hub');
  engine.setPreferences(enabled);
  await engine.activate();
  await flushAudio();
  engine.setScope('exoplanets');
  await flushAudio();
  // gains[0] is the retiring hub track; gains[1] is the incoming exoplanets track.
  const owner = Symbol('companion-speech');
  assert.equal(engine.startNarration(owner, () => {}, undefined, { silenceAmbient: true }), true);
  assert.deepEqual(calls.gains[0].ramps.at(-1), [0, 2.12]);
  assert.deepEqual(calls.gains[1].ramps.at(-1), [0, 2.12]);
  engine.stopNarration(owner);
  assert.deepEqual(calls.gains[1].ramps.at(-1), [.017, 2.12]);
  engine.dispose();
});

test('muting and unmuting background music reuses the decoded track cache without re-fetching', async () => {
  const { engine, calls } = mockAudio({ registry: { hub: asset } });
  engine.setScope('hub');
  engine.setPreferences(enabled);
  await engine.activate();
  await flushAudio();
  assert.equal(calls.requests.length, 1);
  assert.equal(calls.sources.length, 1);
  engine.setPreferences({ ...enabled, ambient: false });
  assert.equal(calls.sources[0].disconnected, true);
  engine.setPreferences(enabled);
  assert.equal(calls.requests.length, 1);
  assert.equal(calls.sources.length, 2);
  assert.equal(calls.sources[1].started, true);
  engine.dispose();
});

test('concurrent explicit activate during a pending unlock still retries a failed track', async () => {
  let finishResume;
  let attempts = 0;
  const { engine, calls } = mockAudio({
    registry: { hub: asset },
    resume: (ctx) => new Promise((resolve) => {
      finishResume = () => { ctx.state = 'running'; resolve(); };
    }),
    load: async (url) => ({ ok: ++attempts > 1, arrayBuffer: async () => url }),
  });
  engine.setScope('hub');
  engine.setPreferences(enabled);
  const first = engine.activate();
  finishResume();
  await first;
  await flushAudio();
  assert.equal(attempts, 1);
  assert.equal(calls.sources.length, 0);
  // Simulate device suspension, then a non-explicit unlock followed by an explicit activate before resume completes.
  calls.contexts[0].state = 'suspended';
  calls.contexts[0].listeners.get('statechange')();
  const nav = engine.navigate();
  const explicit = engine.activate();
  finishResume();
  await Promise.all([nav, explicit]);
  await flushAudio();
  assert.equal(attempts, 2);
  assert.equal(calls.sources.length, 1);
  engine.dispose();
});

test('narrationOutput degrades cleanly if AudioContext is closed and recreated for the same media element', async () => {
  const { engine, calls } = mockAudio();
  engine.setPreferences(enabled);
  await engine.activate();
  const media = { volume: 1 };
  const [firstContext] = calls.contexts;
  firstContext.createMediaElementSource = () => ({ connect(target) { return target; } });
  const owner = Symbol('starlight');
  assert.equal(engine.startNarration(owner, () => {}, media), true);
  engine.stopNarration(owner);
  engine.dispose();
  // Recreate a new context; narrationOutput must not try connecting the stale GainNode across contexts.
  await engine.activate();
  const secondContext = calls.contexts[1];
  secondContext.createMediaElementSource = () => { throw new Error('already captured'); };
  assert.equal(engine.startNarration(owner, () => {}, media), true);
  assert.equal(media.volume, 0.3);
  engine.dispose();
});

test('preferredMusicUrl selects MP3 for Safari/WebKit without Ogg Opus and Ogg Opus where supported', () => {
  assert.equal(supportsOggOpus(() => ({ canPlayType: () => '' })), false);
  assert.equal(supportsOggOpus(() => ({ canPlayType: () => 'probably' })), true);
  assert.equal(preferredMusicUrl(soundscapes.landing, false), '/audio/music/almost-new.mp3');
  assert.equal(preferredMusicUrl(soundscapes.landing, true), '/audio/music/almost-new.ogg');
  assert.equal(preferredMusicUrl('/custom-fixture.ogg', false), '/custom-fixture.ogg');
});

test('decodeAudio supports both Promise-based and legacy Safari callback-only decodeAudioData', async () => {
  const promiseResult = await decodeAudio({ decodeAudioData: (b) => Promise.resolve(b) }, 'promise-buf');
  assert.equal(promiseResult, 'promise-buf');
  const callbackResult = await decodeAudio({
    decodeAudioData(bytes, ok) {
      queueMicrotask(() => ok('cb:' + bytes));
      return undefined;
    },
  }, 'safari-buf');
  assert.equal(callbackResult, 'cb:safari-buf');
});

test('music loader automatically falls back from Ogg Opus to MP3 when decodeAudioData rejects a built-in track', async () => {
  const { engine, calls } = mockAudio({
    decode: async (url) => {
      if (url.endsWith('.ogg')) throw new Error('EncodingError');
      return url;
    },
  });
  engine.setScope('landing');
  engine.setPreferences(enabled);
  await engine.activate();
  await flushAudio();
  assert.deepEqual(calls.requests.map((r) => r.url), ['/audio/music/almost-new.ogg', '/audio/music/almost-new.mp3']);
  assert.equal(calls.sources.length, 1);
  assert.equal(calls.sources[0].buffer, '/audio/music/almost-new.mp3');
  engine.dispose();
});

test('a hung AudioContext.resume() re-issues resume inside a later user gesture instead of deadlocking', async () => {
  let resolveSecond;
  let attempts = 0;
  const { engine, calls, advance } = mockAudio({
    resume: (ctx) => {
      attempts++;
      if (attempts === 1) return new Promise(() => {});
      return new Promise((resolve) => {
        resolveSecond = () => { ctx.state = 'running'; resolve(); };
      });
    },
  });
  engine.setPreferences(enabled);
  const first = engine.activate();
  assert.equal(calls.resumes, 1);
  advance(300);
  const second = engine.activate();
  assert.equal(calls.resumes, 2);
  resolveSecond();
  await first;
  await second;
  engine.dispose();
});

test('navigation handler accepts keyboard PointerEvent button -1 while rejecting middle/right clicks', () => {
  let plays = 0;
  const handle = createNavigationHandler(() => { plays++; });
  handle(navigationClick('/hub', {}, { button: -1 }));
  handle(navigationClick('/hub', {}, { button: 2 }));
  handle(navigationClick('/hub', {}, { button: 1 }));
  assert.equal(plays, 1);
});

test('browsers without Web Audio fall back to native HTMLAudioElement MP3 playback for background music', async () => {
  const created = [];
  const originalAudio = globalThis.Audio;
  globalThis.Audio = class MockHtmlAudio {
    constructor(src) {
      this.src = src;
      this.loop = false;
      this.volume = 1;
      this.paused = true;
      created.push(this);
    }
    play() { this.paused = false; return Promise.resolve(); }
    pause() { this.paused = true; }
    removeAttribute() { this.src = ''; }
    load() {}
  };
  try {
    const engine = createAudioEngine({ getContext: () => undefined });
    engine.setScope('landing');
    engine.setPreferences(enabled);
    await engine.activate();
    assert.equal(engine.getStatus(), 'unsupported');
    assert.equal(created.length, 1);
    assert.equal(created[0].src, '/audio/music/almost-new.mp3');
    assert.equal(created[0].loop, true);
    assert.equal(created[0].paused, false);
    engine.setPreferences({ ...enabled, ambient: false });
    assert.equal(created[0].paused, true);
    engine.dispose();
  } finally {
    if (originalAudio === undefined) delete globalThis.Audio;
    else globalThis.Audio = originalAudio;
  }
});

test('a fast trusted click unlocks a pending press before the retry timer', async () => {
  let started = false;
  const { engine, calls } = mockAudio({ resume(ctx) {
    if (!started) { started = true; return new Promise(() => {}); }
    ctx.state = 'running';
    return Promise.resolve();
  } });
  const down = engine.activate();
  await engine.confirmGesture();
  assert.equal(await down, true);
  assert.equal(calls.resumes, 2);
  engine.dispose();
});

test('music switches to MP3 after the Ogg request fails', async () => {
  const { engine, calls } = mockAudio({ load: async url => ({
    ok: url.endsWith('.mp3'), arrayBuffer: async () => url,
  }) });
  engine.setScope('landing');
  await engine.activate();
  await flushAudio();
  assert.equal(calls.sources[0].buffer, '/audio/music/almost-new.mp3');
  engine.dispose();
});

test('closed context is recreated and mute resolves an outstanding unlock', async () => {
  const { engine, calls } = mockAudio();
  await engine.activate();
  calls.contexts[0].close();
  await engine.confirmGesture();
  assert.equal(calls.contexts.length, 2);
  engine.dispose();
  const hung = mockAudio({ resume: () => new Promise(() => {}) }).engine;
  const pending = hung.activate();
  hung.setPreferences(muted);
  assert.equal(await pending, false);
  hung.dispose();
});
