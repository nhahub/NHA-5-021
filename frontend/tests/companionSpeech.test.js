import assert from 'node:assert/strict';
import test from 'node:test';
import {
  connectVoiceGraph,
  playRobotCommCue,
} from '../src/pages/research/assistant/robotVoiceDsp.js';
import {
  enhanceSpeechText,
  normalizeVoiceStyle,
  pickPreferredVoice,
  prepareSpokenAnswer,
  resolveSpeechVolume,
  resolveWebSpeechProfile,
  sampleSyntheticSpeechLevel,
  shouldFallbackAfterFetchError,
  splitBackendChunks,
  splitSpeechChunks,
} from '../src/pages/research/assistant/useCompanionSpeech.js';

test('prepareSpokenAnswer formats grounded answers cleanly for speech synthesis', () => {
  assert.equal(
    prepareSpokenAnswer({
      status: 'answered',
      answer: 'An **exoplanet** orbits a star outside our solar system [P-12]. See https://science.nasa.gov/exoplanets/',
    }),
    'An exoplanet orbits a star outside our solar system . See',
  );
  assert.equal(
    prepareSpokenAnswer({
      status: 'insufficient_evidence',
      answer: 'The curated corpus does not cover this measurement.',
    }),
    'Insufficient evidence was found in the curated reference collection. The curated corpus does not cover this measurement.',
  );
  assert.equal(prepareSpokenAnswer(null), '');
});

test('splitSpeechChunks breaks long responses on sentence boundaries without dropping words', () => {
  const text = 'Kepler monitored over 150,000 stars continuously. TESS surveys nearly the entire sky in sectors. Together they reveal thousands of candidate transits across diverse stellar hosts.';
  const chunks = splitSpeechChunks(text, 95);
  assert.ok(chunks.length >= 2);
  assert.ok(chunks.every((chunk) => chunk.length <= 95));
  assert.equal(chunks.join(' '), text);
});

test('pickPreferredVoice prioritizes natural and clearer on-device voices over quiet defaults', () => {
  const voices = [
    { name: 'French Default', lang: 'fr-FR', localService: true },
    { name: 'Microsoft George - English (United Kingdom)', lang: 'en-GB', localService: true },
    { name: 'Microsoft Susan - English (United Kingdom)', lang: 'en-GB', localService: true },
    { name: 'Microsoft Aria Online (Natural)', lang: 'en-US', localService: false },
  ];
  assert.equal(pickPreferredVoice(voices).name, 'Microsoft Susan - English (United Kingdom)');
  assert.equal(
    pickPreferredVoice(voices, 'Microsoft George - English (United Kingdom)').name,
    'Microsoft George - English (United Kingdom)',
  );
  assert.equal(pickPreferredVoice(voices.slice(3)), null);
  assert.equal(pickPreferredVoice([{ name: 'Unknown', lang: 'en-US' }]), null);
  assert.equal(pickPreferredVoice([]), null);
});

test('resolveSpeechVolume keeps companion speech softly capped and independent of UI effects volume', () => {
  assert.equal(resolveSpeechVolume({ enabled: true, effectsVolume: 30, speechVolume: 100 }), 0.45);
  assert.equal(resolveSpeechVolume({ enabled: true, effectsVolume: 0 }), 0.45);
  assert.equal(resolveSpeechVolume({ enabled: true, effectsVolume: 30, speechVolume: 50 }), 0.225);
  assert.equal(resolveSpeechVolume({ enabled: false, effectsVolume: 100, speechVolume: 100 }), 0);
  assert.equal(resolveSpeechVolume({ enabled: true, speechVolume: 0 }), 0);
});

test('shouldFallbackAfterFetchError falls back on timeout abort without deadlocking, and ignores manual cancellation', () => {
  // Timeout sets aborted=true AND timedOut=true -> MUST fall back to browser speech.
  assert.equal(shouldFallbackAfterFetchError(true, true, true), true);
  // Network error (aborted=false, timedOut=false) -> MUST fall back.
  assert.equal(shouldFallbackAfterFetchError(true, false, false), true);
  // User cancelled or superseded request (isCurrentRequest=false) -> must NOT fall back.
  assert.equal(shouldFallbackAfterFetchError(false, true, true), false);
  assert.equal(shouldFallbackAfterFetchError(false, false, true), false);
  // Explicit abort without timeout on active request -> must NOT fall back.
  assert.equal(shouldFallbackAfterFetchError(true, false, true), false);
});

test('enhanceSpeechText improves scientific acronyms, formulas, units, and punctuation without altering Arabic', () => {
  const spoken = enhanceSpeechText(
    'NVIP uses JWST and ISS data for CO2, H2O, TOI-700, 750 ppm dips, 11.2 km/s velocities, and 0.6–5.3 μm bands .',
    'en',
  );
  assert.match(spoken, /N V I P/);
  assert.match(spoken, /James Webb Space Telescope/);
  assert.match(spoken, /International Space Station/);
  assert.match(spoken, /C O 2/);
  assert.match(spoken, /H 2 O/);
  assert.match(spoken, /T O I 700/);
  assert.match(spoken, /750 parts per million/);
  assert.match(spoken, /11\.2 kilometers per second/);
  assert.match(spoken, /0\.6 to 5\.3 micrometers/);
  assert.ok(!spoken.includes(' .'));
  assert.equal(enhanceSpeechText('الراوي يعمل', 'ar'), 'الراوي يعمل');
});

test('splitBackendChunks starts fast with a short opening chunk and never truncates long answers', () => {
  const sentence = 'Kepler measured periodic dips in stellar brightness across long baselines.';
  const longText = Array.from({ length: 24 }, () => sentence).join(' ');
  assert.ok(longText.length > 1600);
  const chunks = splitBackendChunks(longText, 210, 380);
  assert.ok(chunks.length >= 5);
  assert.ok(chunks[0].length <= 210);
  assert.ok(chunks.slice(1).every((chunk) => chunk.length <= 380));
  assert.equal(chunks.join(' '), longText);
});

test('voice style normalization, Web Speech pitch profile, and synthetic cadence stay bounded', () => {
  assert.equal(normalizeVoiceStyle('ROBOT'), 'robot');
  assert.equal(normalizeVoiceStyle('natural'), 'natural');
  assert.equal(normalizeVoiceStyle('unknown', 'robot'), 'robot');
  assert.deepEqual(resolveWebSpeechProfile('robot', 1.15), { style: 'robot', rate: 1.15, pitch: 1.06 });
  assert.deepEqual(resolveWebSpeechProfile('natural', 2.0), { style: 'natural', rate: 1.35, pitch: 1.0 });

  const levels = [0, 120, 260, 410, 580].map((ms) => sampleSyntheticSpeechLevel(ms, 0));
  assert.ok(levels.every((lvl) => lvl >= 0.22 && lvl <= 0.95));
  assert.ok(new Set(levels).size >= 3, 'synthetic speech cadence should vary dynamically over time');
  assert.ok(sampleSyntheticSpeechLevel(100, 0.36) >= sampleSyntheticSpeechLevel(100, 0));
});

test('connectVoiceGraph wires robot resonator DSP and cleans up oscillators and nodes completely', () => {
  const created = { filters: 0, delays: 0, oscs: 0, oscStopped: 0, disconnected: 0 };
  const makeParam = () => ({ setValueAtTime() {}, exponentialRampToValueAtTime() {} });
  const makeNode = (extra = {}) => ({
    connect() {},
    disconnect() { created.disconnected++; },
    ...extra,
  });
  const ctx = {
    currentTime: 0,
    state: 'running',
    destination: makeNode(),
    createDynamicsCompressor: () => makeNode({
      threshold: makeParam(), knee: makeParam(), ratio: makeParam(), attack: makeParam(), release: makeParam(),
    }),
    createGain: () => makeNode({ gain: makeParam() }),
    createAnalyser: () => makeNode({ fftSize: 256 }),
    createBiquadFilter: () => { created.filters++; return makeNode({ frequency: makeParam(), Q: makeParam(), gain: makeParam() }); },
    createDelay: () => { created.delays++; return makeNode({ delayTime: makeParam() }); },
    createOscillator: () => {
      created.oscs++;
      return makeNode({
        frequency: makeParam(),
        start() {},
        stop() { created.oscStopped++; },
      });
    },
  };

  const robotGraph = connectVoiceGraph(ctx, makeNode(), ctx.destination, { style: 'robot', gainValue: 0.4 });
  assert.equal(robotGraph.style, 'robot');
  assert.equal(created.filters, 3);
  assert.equal(created.delays, 3);
  assert.equal(created.oscs, 1);
  robotGraph.cleanup();
  assert.equal(created.oscStopped, 1);
  assert.ok(created.disconnected >= 12);

  const naturalBeforeDelays = created.delays;
  const naturalGraph = connectVoiceGraph(ctx, makeNode(), ctx.destination, { style: 'natural', gainValue: 0.4 });
  assert.equal(naturalGraph.style, 'natural');
  assert.equal(created.delays, naturalBeforeDelays);
  naturalGraph.cleanup();

  assert.equal(playRobotCommCue(ctx, 0.45), true);
  assert.equal(playRobotCommCue(ctx, 0), false);
  assert.equal(playRobotCommCue({ ...ctx, state: 'suspended' }, 0.45), false);
});

