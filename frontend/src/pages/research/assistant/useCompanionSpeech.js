import { useNarrator } from '../../../features/accessibility/useNarrator.js';
import { useCallback, useEffect, useRef, useState } from 'react';
import { decodeAudio } from '../../../features/audio/soundscape.js';
import {
  connectVoiceGraph,
  enhanceSpeechText,
  normalizeVoiceStyle,
  playRobotCommCue,
  PREVIEW_LINES,
  resolveWebSpeechProfile,
  sampleSyntheticSpeechLevel,
  splitBackendChunks,
  VOICE_STYLE_KEY,
  VOICE_STYLES,
} from './robotVoiceDsp.js';

export {
  enhanceSpeechText,
  normalizeVoiceStyle,
  resolveWebSpeechProfile,
  sampleSyntheticSpeechLevel,
  splitBackendChunks,
  VOICE_STYLE_KEY,
  VOICE_STYLES,
};

const AUTO_READ_KEY = 'nvip.ask.autoread';
export const VOICE_KEY = 'nvip.ask.voice';
const BACKEND_GAIN_BOOST = 0.95;
const SPEECH_VOLUME_CAP = 0.45;
const BACKEND_FETCH_TIMEOUT_MS = 6000;
const VOICE_LOUDNESS_ORDER = [
  /\bsusan\b/i,
  /\bhazel\b/i,
  /\bmark\b/i,
  /\bdavid\b/i,
  /\bsamantha\b/i,
  /\bdaniel\b/i,
  /\bkaren\b/i,
  /\bmoira\b/i,
];

export function resolveSpeechVolume(preferences) {
  if (!preferences?.enabled) return 0;
  const raw = Number.isFinite(preferences.speechVolume) ? preferences.speechVolume : 100;
  return Math.min(SPEECH_VOLUME_CAP, Math.max(0, (raw / 100) * SPEECH_VOLUME_CAP));
}

export function prepareSpokenAnswer(reply, language = 'en') {
  if (!reply || typeof reply.answer !== 'string') return '';
  const raw = reply.status === 'insufficient_evidence'
    ? (language === 'ar' ? 'لا تتوفر أدلة كافية. ' : 'Insufficient evidence was found in the curated reference collection. ') + reply.answer
    : reply.answer;
  return raw
    .replace(/https?:\/\/\S+/g, '')
    .replace(/\[[^\]]{1,40}\]/g, '')
    .replace(/[`*_#>]+/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

export function splitSpeechChunks(text, maxLength = 220) {
  const clean = String(text ?? '').trim();
  if (!clean) return [];
  const sentences = clean.match(/[^.!?؟]+(?:[.!?؟]+|$)/g) ?? [clean];
  const chunks = [];
  let buffer = '';
  for (const rawSentence of sentences) {
    const sentence = rawSentence.trim();
    if (!sentence) continue;
    if (buffer && buffer.length + 1 + sentence.length > maxLength) {
      chunks.push(buffer);
      buffer = sentence;
    } else if (!buffer && sentence.length > maxLength) {
      const words = sentence.split(/\s+/);
      let part = '';
      for (const word of words) {
        if (part && part.length + 1 + word.length > maxLength) {
          chunks.push(part);
          part = word;
        } else {
          part = part ? `${part} ${word}` : word;
        }
      }
      if (part) buffer = part;
    } else {
      buffer = buffer ? `${buffer} ${sentence}` : sentence;
    }
  }
  if (buffer) chunks.push(buffer);
  return chunks;
}

export function pickPreferredVoice(voices, preferredUri = '', language = 'en') {
  if (!Array.isArray(voices) || !voices.length) return null;
  const local = voices.filter((voice) => voice.localService === true && (voice.lang || '').toLowerCase().split(/[-_]/)[0] === language);
  if (!local.length) return null;
  if (preferredUri) {
    const chosen = local.find((voice) => (voice.voiceURI || voice.name) === preferredUri);
    if (chosen) return chosen;
  }
  const pool = local;
  const neural = pool.find((v) => /natural|neural/i.test(v.name || ''));
  if (neural) return neural;
  for (const hint of VOICE_LOUDNESS_ORDER) {
    const match = pool.find((v) => hint.test(v.name || ''));
    if (match) return match;
  }
  return pool.find((v) => !/\bgeorge\b|\bzira\b/i.test(v.name || '')) || pool[0];
}

function readStorage(key, fallback) {
  try {
    return localStorage.getItem(key) ?? fallback;
  } catch {
    return fallback;
  }
}

function writeStorage(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* Storage unavailable. */
  }
}

function listLocalVoices(language) {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return [];
  try {
    const voices = window.speechSynthesis.getVoices().filter((voice) =>
      voice.localService === true && (voice.lang || '').toLowerCase().split(/[-_]/)[0] === language);
    const unique = new Map();
    for (const voice of voices) {
      const id = voice.voiceURI || voice.name;
      if (id && !unique.has(id)) unique.set(id, voice);
    }
    return [...unique.values()];
  } catch {
    return [];
  }
}

export function shouldFallbackAfterFetchError(isCurrentRequest, timedOut, aborted) {
  return Boolean(isCurrentRequest && (timedOut || !aborted));
}

export function useCompanionSpeech({
  audio,
  language = 'en',
  localOnly = false,
  autoReadKey = AUTO_READ_KEY,
  defaultStyle = 'robot',
  voiceStyleKey = VOICE_STYLE_KEY,
}) {
  const browserSpeechSupported = typeof window !== 'undefined' && 'speechSynthesis' in window &&
    typeof window.SpeechSynthesisUtterance === 'function';
  const webAudioClass = typeof window !== 'undefined' ? (window.AudioContext || window.webkitAudioContext) : null;
  const htmlAudioSupported = typeof window !== 'undefined' && typeof window.Audio === 'function' &&
    typeof URL?.createObjectURL === 'function';
  const supported = browserSpeechSupported || typeof webAudioClass === 'function' || htmlAudioSupported;

  const [status, setStatus] = useState('idle');
  const [engine, setEngine] = useState('idle');
  const [speechLevel, setSpeechLevel] = useState(0);
  const [activeTurnId, setActiveTurnId] = useState(null);
  const [autoReadState, setAutoReadState] = useState(() => ({
    key: autoReadKey,
    value: readStorage(autoReadKey, 'false') === 'true',
  }));
  const [narrator, saveNarrator] = useNarrator();
  const autoRead = autoReadKey === AUTO_READ_KEY ? narrator : autoReadState.key === autoReadKey
    ? autoReadState.value
    : readStorage(autoReadKey, 'false') === 'true';

  const [styleState, setStyleState] = useState(() => ({
    key: voiceStyleKey,
    value: normalizeVoiceStyle(readStorage(voiceStyleKey, defaultStyle), defaultStyle),
  }));
  const voiceStyle = styleState.key === voiceStyleKey
    ? styleState.value
    : normalizeVoiceStyle(readStorage(voiceStyleKey, defaultStyle), defaultStyle);

  const [voices, setVoices] = useState(() => listLocalVoices(language));
  const voiceKey = language === 'en' ? VOICE_KEY : VOICE_KEY + '.' + language;
  const [rate, setRateState] = useState(() => {
    const saved = Number(readStorage('nvip.ask.rate', '0.98'));
    return Number.isFinite(saved) ? Math.max(0.65, Math.min(1.35, saved)) : 0.98;
  });
  const rateRef = useRef(rate);
  const voiceStyleRef = useRef(voiceStyle);
  const [voiceState, setVoiceState] = useState(() => ({ key: voiceKey, value: readStorage(voiceKey, '') }));
  const selectedVoiceUri = voiceState.key === voiceKey ? voiceState.value : readStorage(voiceKey, '');
  const [errorMessage, setErrorMessage] = useState('');

  const narrationOwnerRef = useRef(Symbol('companion-speech'));
  const current = useRef(null);
  const audioRef = useRef(audio);
  const autoReadRef = useRef(autoRead);
  const selectedVoiceRef = useRef(selectedVoiceUri);
  const backendUnavailableLangsRef = useRef(new Set());
  const synthContextRef = useRef(null);

  useEffect(() => { audioRef.current = audio; }, [audio]);
  useEffect(() => { selectedVoiceRef.current = selectedVoiceUri; }, [selectedVoiceUri]);
  useEffect(() => { autoReadRef.current = autoRead; }, [autoRead]);
  useEffect(() => { voiceStyleRef.current = voiceStyle; }, [voiceStyle]);

  useEffect(() => {
    if (!browserSpeechSupported) return undefined;
    const syncVoices = () => setVoices(listLocalVoices(language));
    syncVoices();
    const synth = window.speechSynthesis;
    const timers = [];
    if (listLocalVoices(language).length === 0) {
      timers.push(setTimeout(syncVoices, 250), setTimeout(syncVoices, 1000));
    }
    if ('onvoiceschanged' in synth) {
      synth.addEventListener?.('voiceschanged', syncVoices);
    }
    return () => {
      timers.forEach(clearTimeout);
      if ('onvoiceschanged' in synth) {
        synth.removeEventListener?.('voiceschanged', syncVoices);
      }
    };
  }, [browserSpeechSupported, language]);

  const teardownBackendNodes = useCallback((request) => {
    if (!request) return;
    if (request.meterFrame) cancelAnimationFrame(request.meterFrame);
    request.meterFrame = 0;
    if (request.cadenceFrame) cancelAnimationFrame(request.cadenceFrame);
    request.cadenceFrame = 0;
    if (request.source) {
      request.source.onended = null;
      try { request.source.stop(); } catch { /* Already stopped. */ }
      request.source = null;
    }
    if (request.graphCleanup) {
      try { request.graphCleanup(); } catch { /* Ignore cleanup error. */ }
      request.graphCleanup = null;
    }
    request.gainNode = null;
    if (request.htmlAudio) {
      request.htmlAudio.onended = null;
      request.htmlAudio.onerror = null;
      try { request.htmlAudio.pause(); } catch { /* Ignore. */ }
      try { request.htmlAudio.removeAttribute('src'); request.htmlAudio.load(); } catch { /* Ignore. */ }
      request.htmlAudio = null;
    }
    if (request.objectUrl) {
      try { URL.revokeObjectURL(request.objectUrl); } catch { /* Ignore. */ }
      request.objectUrl = null;
    }
  }, []);

  const release = useCallback(() => {
    const request = current.current;
    current.current = null;
    if (request) {
      clearTimeout(request.timer);
      request.abortController?.abort();
      request.prefetchAbortController?.abort();
      teardownBackendNodes(request);
      if (request.utterance) {
        try { window.speechSynthesis.cancel(); } catch { /* Already stopped. */ }
      }
      audioRef.current.stopNarration(narrationOwnerRef.current);
    }
    return request;
  }, [teardownBackendNodes]);

  const stop = useCallback(() => {
    release();
    setStatus('idle');
    setEngine('idle');
    setSpeechLevel(0);
    setActiveTurnId(null);
    setErrorMessage('');
  }, [release]);

  const setAutoRead = useCallback((enabled) => {
    autoReadRef.current = enabled;
    if (autoReadKey === AUTO_READ_KEY) { saveNarrator(enabled); return; }
    setAutoReadState({ key: autoReadKey, value: enabled });
    writeStorage(autoReadKey, String(enabled));
  }, [autoReadKey, saveNarrator]);

  const setSelectedVoiceUri = useCallback((uri) => {
    selectedVoiceRef.current = uri;
    setVoiceState({ key: voiceKey, value: uri });
    writeStorage(voiceKey, uri);
  }, [voiceKey]);

  const ensureSynthContext = useCallback(() => {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (typeof AudioCtx !== 'function') return null;
    try {
      let ctx = synthContextRef.current;
      if (!ctx || ctx.state === 'closed') {
        ctx = new AudioCtx();
        synthContextRef.current = ctx;
      }
      return ctx;
    } catch {
      return null;
    }
  }, []);

  // A delayed answer arrives after the original submit gesture on mobile browsers.
  const prepareAnswer = useCallback(() => {
    stop();
    if (localOnly || !autoReadRef.current || !resolveSpeechVolume(audioRef.current.preferences)) return;
    const ctx = ensureSynthContext();
    if (ctx && (ctx.state === 'suspended' || ctx.state === 'interrupted')) {
      void Promise.resolve(ctx.resume()).catch(() => {});
    }
  }, [stop, localOnly, ensureSynthContext]);

  const startWebSpeech = useCallback((position, deferAfterCancel = false) => {
    const engineRef = audioRef.current;
    const volume = resolveSpeechVolume(engineRef.preferences);
    let voice;
    try {
      voice = browserSpeechSupported && pickPreferredVoice(window.speechSynthesis.getVoices(), selectedVoiceRef.current, language);
    } catch { /* Voice discovery disabled. */ }

    const missing = !voice
      ? 'No on-device speech voice is available. You can still read the answer and citations.'
      : !engineRef.preferences.enabled || !volume
        ? 'Enable NVIP sound and raise companion voice volume to hear spoken answers.'
        : '';

    if (missing) {
      release();
      setActiveTurnId(position.turnId);
      setStatus('error');
      setEngine('idle');
      setSpeechLevel(0);
      setErrorMessage(missing);
      return false;
    }

    const request = {
      ...position,
      mode: 'webSpeech',
      volume,
      utterance: null,
      timer: null,
      cadenceFrame: 0,
      paused: false,
      cuePlayed: Boolean(position.cuePlayed),
    };
    current.current = request;

    function stopCadence() {
      if (request.cadenceFrame) {
        cancelAnimationFrame(request.cadenceFrame);
        request.cadenceFrame = 0;
      }
    }

    function fail() {
      if (current.current !== request) return;
      stopCadence();
      release();
      setSpeechLevel(0);
      setEngine('idle');
      setStatus('error');
      setErrorMessage('Speech playback stopped. Try listening again.');
    }

    function speakChunk() {
      if (current.current !== request) return;
      if (request.index >= request.chunks.length) {
        stopCadence();
        release();
        setSpeechLevel(0);
        setEngine('idle');
        setStatus('ended');
        return;
      }
      let utterance;
      try {
        utterance = new window.SpeechSynthesisUtterance(request.chunks[request.index]);
      } catch {
        fail();
        return;
      }
      const profile = resolveWebSpeechProfile(voiceStyleRef.current, rateRef.current);
      request.utterance = utterance;
      utterance.voice = voice;
      utterance.volume = volume;
      utterance.lang = voice.lang;
      utterance.rate = profile.rate;
      utterance.pitch = profile.pitch;
      setStatus('starting');
      setEngine('browser');
      setSpeechLevel(0);

      const isCurrent = () => current.current === request && request.utterance === utterance;
      let startedAtMs = 0;
      let boundaryBoost = 0;
      let lastLevel = 0.35;
      let lastTick = 0;

      const tickCadence = (now) => {
        if (!isCurrent()) return;
        if (now - lastTick >= 75) {
          lastTick = now;
          boundaryBoost = Math.max(0, boundaryBoost - 0.14);
          const next = sampleSyntheticSpeechLevel(now - startedAtMs, boundaryBoost);
          if (Math.abs(next - lastLevel) >= 0.03) {
            lastLevel = next;
            setSpeechLevel(next);
          }
        }
        request.cadenceFrame = requestAnimationFrame(tickCadence);
      };

      utterance.onstart = () => {
        if (!isCurrent()) return;
        clearTimeout(request.timer);
        if (!request.cuePlayed && !localOnly && profile.style === 'robot') {
          request.cuePlayed = true;
          const ctx = synthContextRef.current;
          if (ctx?.state === 'running') playRobotCommCue(ctx, volume);
        }
        startedAtMs = performance.now();
        lastTick = startedAtMs;
        setStatus('speaking');
        setSpeechLevel(0.38);
        stopCadence();
        if (typeof requestAnimationFrame === 'function') {
          request.cadenceFrame = requestAnimationFrame(tickCadence);
        }
      };
      utterance.onboundary = () => {
        if (!isCurrent()) return;
        boundaryBoost = 0.36;
        lastLevel = 0.84;
        setSpeechLevel(0.84);
      };
      utterance.onend = () => {
        if (!isCurrent()) return;
        clearTimeout(request.timer);
        stopCadence();
        request.utterance = null;
        request.index++;
        speakChunk();
      };
      utterance.onerror = () => { if (isCurrent()) fail(); };
      request.timer = setTimeout(fail, 5000);
      try {
        if (window.speechSynthesis.paused) window.speechSynthesis.resume?.();
        window.speechSynthesis.speak(utterance);
      } catch { fail(); }
    }

    if (deferAfterCancel) {
      setStatus('starting');
      request.timer = setTimeout(speakChunk, 60);
    } else {
      speakChunk();
    }
    return true;
  }, [browserSpeechSupported, release, language, localOnly]);

  const fetchBackendChunk = useCallback(async (text, request, { style, signal, timeoutMs }) => {
    let timedOut = false;
    const timer = timeoutMs
      ? setTimeout(() => { timedOut = true; signal?.controller?.abort?.(); }, timeoutMs)
      : null;
    try {
      const response = await fetch('/api/research/speak', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-NVIP-Request': '1' },
        body: JSON.stringify({
          text,
          rate: rateRef.current,
          style,
          language,
        }),
        signal: signal?.signal,
      });
      if (timer) clearTimeout(timer);
      if (!response.ok) {
        if ([404, 501, 503].includes(response.status)) {
          backendUnavailableLangsRef.current.add(language);
        }
        return { ok: false, timedOut, status: response.status };
      }
      const wavBytes = await response.arrayBuffer();
      return { ok: true, timedOut: false, wavBytes, synthesizedRate: rateRef.current };
    } catch (error) {
      if (timer) clearTimeout(timer);
      return { ok: false, timedOut, error, aborted: Boolean(signal?.signal?.aborted) };
    }
  }, [language]);

  const playBackendBufferRef = useRef(null);

  const prefetchNextBackendChunk = useCallback((request) => {
    const nextIndex = (request.backendIndex || 0) + 1;
    const chunks = request.backendChunks || [];
    if (nextIndex >= chunks.length || request.nextChunkIndex === nextIndex) return;

    request.prefetchAbortController?.abort();
    const controller = new AbortController();
    request.prefetchAbortController = controller;
    request.nextChunkIndex = nextIndex;
    request.nextBuffer = null;

    request.prefetchPromise = (async () => {
      const res = await fetchBackendChunk(chunks[nextIndex], request, {
        style: 'natural',
        signal: { signal: controller.signal, controller },
        timeoutMs: 9000,
      });
      if (!res.ok || current.current !== request || controller.signal.aborted) return null;
      const ctx = ensureSynthContext();
      if (!ctx) return null;
      try {
        const buffer = await decodeAudio(ctx, res.wavBytes);
        if (current.current !== request || controller.signal.aborted) return null;
        request.nextBuffer = buffer;
        request.nextSynthesizedRate = res.synthesizedRate;
        return buffer;
      } catch {
        return null;
      }
    })();
  }, [ensureSynthContext, fetchBackendChunk]);

  const playBackendBuffer = useCallback(async (request) => {
    const ctx = ensureSynthContext();
    if (!ctx || !request.buffer) return false;
    try {
      if (ctx.state === 'suspended') {
        await Promise.race([ctx.resume(), new Promise((resolve) => setTimeout(resolve, 600))]);
      }
      if (ctx.state !== 'running' || current.current !== request) return false;

      teardownBackendNodes(request);

      const source = ctx.createBufferSource();
      source.buffer = request.buffer;
      const synthRate = request.synthesizedRate || 1;
      const playbackRate = Math.max(0.5, Math.min(2.0, rateRef.current / synthRate));
      source.playbackRate.setValueAtTime(playbackRate, ctx.currentTime);

      const volume = resolveSpeechVolume(audioRef.current.preferences);
      const gainValue = BACKEND_GAIN_BOOST * volume;
      const graph = connectVoiceGraph(ctx, source, ctx.destination, {
        style: voiceStyleRef.current,
        gainValue,
      });

      const sampleBuf = new Uint8Array(graph.analyser.fftSize);

      request.source = source;
      request.gainNode = graph.gainNode;
      request.graphCleanup = graph.cleanup;
      request.activeStyle = graph.style;
      request.playbackRate = playbackRate;
      request.startedAt = ctx.currentTime;
      request.ctx = ctx;

      if (!request.cuePlayed && (request.backendIndex || 0) === 0 && (request.offset || 0) === 0 &&
          !localOnly && graph.style === 'robot') {
        request.cuePlayed = true;
        playRobotCommCue(ctx, volume);
      }

      let lastMeterUpdate = 0;
      let lastMeterLevel = 0.35;
      const tickMeter = (now) => {
        if (current.current !== request || request.source !== source) return;
        if (now - lastMeterUpdate >= 66) {
          lastMeterUpdate = now;
          graph.analyser.getByteTimeDomainData(sampleBuf);
          let sq = 0;
          for (let i = 0; i < sampleBuf.length; i++) {
            const norm = (sampleBuf[i] - 128) / 128;
            sq += norm * norm;
          }
          const rms = Math.sqrt(sq / sampleBuf.length);
          const nextLevel = Math.round(Math.min(0.95, Math.max(0.24, rms * 3.4)) * 25) / 25;
          if (Math.abs(nextLevel - lastMeterLevel) >= 0.03) {
            lastMeterLevel = nextLevel;
            setSpeechLevel(nextLevel);
          }
        }
        request.meterFrame = requestAnimationFrame(tickMeter);
      };

      source.onended = () => {
        if (current.current !== request || request.source !== source) return;
        const nextIndex = (request.backendIndex || 0) + 1;
        const chunks = request.backendChunks || [];
        if (nextIndex < chunks.length) {
          void (async () => {
            let nextBuf = request.nextChunkIndex === nextIndex ? request.nextBuffer : null;
            if (!nextBuf && request.nextChunkIndex === nextIndex && request.prefetchPromise) {
              nextBuf = await request.prefetchPromise;
            }
            if (current.current !== request) return;
            if (!nextBuf) {
              const controller = new AbortController();
              request.abortController = controller;
              const res = await fetchBackendChunk(chunks[nextIndex], request, {
                style: 'natural',
                signal: { signal: controller.signal, controller },
                timeoutMs: BACKEND_FETCH_TIMEOUT_MS,
              });
              if (current.current !== request) return;
              if (res.ok) {
                try {
                  nextBuf = await decodeAudio(ctx, res.wavBytes);
                  request.nextSynthesizedRate = res.synthesizedRate;
                } catch {
                  nextBuf = null;
                }
              }
            }
            if (current.current !== request) return;
            if (nextBuf) {
              request.backendIndex = nextIndex;
              request.buffer = nextBuf;
              request.synthesizedRate = request.nextSynthesizedRate || rateRef.current;
              request.nextBuffer = null;
              request.nextChunkIndex = -1;
              request.prefetchPromise = null;
              request.offset = 0;
              const ok = await playBackendBufferRef.current?.(request);
              if (!ok && current.current === request) {
                const remainingText = chunks.slice(nextIndex).join(' ');
                startWebSpeech({
                  ...request,
                  chunks: splitSpeechChunks(remainingText),
                  index: 0,
                  buffer: null,
                });
              }
            } else {
              const remainingText = chunks.slice(nextIndex).join(' ');
              startWebSpeech({
                ...request,
                chunks: splitSpeechChunks(remainingText),
                index: 0,
                buffer: null,
              });
            }
          })();
          return;
        }
        release();
        setSpeechLevel(0);
        setEngine('idle');
        setStatus('ended');
      };

      const startOffset = Math.min(request.offset || 0, Math.max(0, request.buffer.duration - 0.05));
      source.start(0, startOffset);
      setStatus('speaking');
      setEngine('backend');
      setSpeechLevel(0.35);
      request.meterFrame = requestAnimationFrame(tickMeter);
      prefetchNextBackendChunk(request);
      return true;
    } catch {
      teardownBackendNodes(request);
      return false;
    }
  }, [ensureSynthContext, fetchBackendChunk, localOnly, prefetchNextBackendChunk, release, startWebSpeech, teardownBackendNodes]);

  useEffect(() => { playBackendBufferRef.current = playBackendBuffer; }, [playBackendBuffer]);

  const playBackendHtmlAudioRef = useRef(null);

  const playBackendHtmlAudio = useCallback(async (request, wavBytes) => {
    if (!htmlAudioSupported) return false;
    try {
      teardownBackendNodes(request);
      const blob = new Blob([wavBytes], { type: 'audio/wav' });
      const url = URL.createObjectURL(blob);
      const el = new window.Audio(url);
      el.volume = Math.min(1, Math.max(0, BACKEND_GAIN_BOOST * resolveSpeechVolume(audioRef.current.preferences)));
      request.htmlAudio = el;
      request.objectUrl = url;
      request.mode = 'backendHtml';

      const startedAtMs = performance.now();
      let lastTick = startedAtMs;
      let lastLevel = 0.35;
      const tickCadence = (now) => {
        if (current.current !== request || request.htmlAudio !== el) return;
        if (now - lastTick >= 75) {
          lastTick = now;
          const next = sampleSyntheticSpeechLevel(now - startedAtMs, 0);
          if (Math.abs(next - lastLevel) >= 0.03) {
            lastLevel = next;
            setSpeechLevel(next);
          }
        }
        request.cadenceFrame = requestAnimationFrame(tickCadence);
      };

      el.onended = () => {
        if (current.current !== request || request.htmlAudio !== el) return;
        const nextIndex = (request.backendIndex || 0) + 1;
        const chunks = request.backendChunks || [];
        if (nextIndex < chunks.length) {
          void (async () => {
            const controller = new AbortController();
            request.abortController = controller;
            const res = await fetchBackendChunk(chunks[nextIndex], request, {
              style: voiceStyleRef.current,
              signal: { signal: controller.signal, controller },
              timeoutMs: BACKEND_FETCH_TIMEOUT_MS,
            });
            if (current.current !== request) return;
            if (res.ok) {
              request.backendIndex = nextIndex;
              request.offset = 0;
              request.wavBytes = res.wavBytes;
              const ok = await playBackendHtmlAudioRef.current?.(request, res.wavBytes);
              if (!ok && current.current === request) {
                startWebSpeech({ ...request, chunks: splitSpeechChunks(chunks.slice(nextIndex).join(' ')), index: 0 });
              }
            } else {
              startWebSpeech({ ...request, chunks: splitSpeechChunks(chunks.slice(nextIndex).join(' ')), index: 0 });
            }
          })();
          return;
        }
        release();
        setSpeechLevel(0);
        setEngine('idle');
        setStatus('ended');
      };

      el.onerror = () => {
        if (current.current !== request || request.htmlAudio !== el) return;
        teardownBackendNodes(request);
        startWebSpeech(request);
      };

      if (request.offset > 0) {
        try { el.currentTime = request.offset; } catch { /* Ignore seek before metadata. */ }
      }
      await el.play();
      if (current.current !== request) return false;
      setStatus('speaking');
      setEngine('backend');
      setSpeechLevel(0.36);
      if (typeof requestAnimationFrame === 'function') {
        request.cadenceFrame = requestAnimationFrame(tickCadence);
      }
      return true;
    } catch {
      teardownBackendNodes(request);
      return false;
    }
  }, [fetchBackendChunk, htmlAudioSupported, release, startWebSpeech, teardownBackendNodes]);

  useEffect(() => { playBackendHtmlAudioRef.current = playBackendHtmlAudio; }, [playBackendHtmlAudio]);

  const start = useCallback((position) => {
    const wasActivelySpeaking = browserSpeechSupported && Boolean(
      current.current?.utterance && (window.speechSynthesis.speaking || window.speechSynthesis.pending),
    );
    release();
    setSpeechLevel(0);
    const engineRef = audioRef.current;
    const volume = resolveSpeechVolume(engineRef.preferences);

    if (!engineRef.preferences.enabled || !volume) {
      setActiveTurnId(position.turnId);
      setStatus('error');
      setEngine('idle');
      setErrorMessage('Enable NVIP sound and raise companion voice volume to hear spoken answers.');
      return false;
    }

    if (!engineRef.startNarration(narrationOwnerRef.current, stop, undefined, { silenceAmbient: true })) {
      setActiveTurnId(position.turnId);
      setStatus('error');
      setEngine('idle');
      setErrorMessage('Speech is unavailable while another audio activity is playing.');
      return false;
    }

    setActiveTurnId(position.turnId);
    setErrorMessage('');

    const backendChunks = position.backendChunks?.length
      ? position.backendChunks
      : splitBackendChunks(position.fullText);
    const backendIndex = position.backendIndex || 0;
    const canBackend = !localOnly &&
      !backendUnavailableLangsRef.current.has(language) &&
      typeof fetch === 'function' &&
      (typeof webAudioClass === 'function' || htmlAudioSupported) &&
      backendChunks.length > 0;
    const useBackend = Boolean(position.buffer || position.wavBytes) || canBackend;

    if (typeof webAudioClass === 'function' && (useBackend || (!localOnly && voiceStyleRef.current === 'robot'))) {
      // Create and resume the speech AudioContext synchronously during the user gesture
      // so browsers do not reject playback after async synthesis or Web Speech cueing.
      const ctx = ensureSynthContext();
      if (ctx?.state === 'suspended') {
        void Promise.resolve(ctx.resume()).catch(() => {});
      }
    }

    if (position.buffer && typeof webAudioClass === 'function') {
      const request = {
        ...position,
        backendChunks,
        backendIndex,
        mode: 'backend',
        volume,
        paused: false,
      };
      current.current = request;
      setStatus('starting');
      void playBackendBuffer(request).then((ok) => {
        if (!ok && current.current === request) startWebSpeech(position);
      });
      return true;
    }

    if (position.wavBytes && !webAudioClass && htmlAudioSupported) {
      const request = {
        ...position,
        backendChunks,
        backendIndex,
        mode: 'backendHtml',
        volume,
        paused: false,
      };
      current.current = request;
      setStatus('starting');
      void playBackendHtmlAudio(request, position.wavBytes).then((ok) => {
        if (!ok && current.current === request) startWebSpeech(position);
      });
      return true;
    }

    if (!useBackend) {
      return startWebSpeech(position, wasActivelySpeaking);
    }

    const abortController = new AbortController();
    const request = {
      ...position,
      backendChunks,
      backendIndex,
      mode: typeof webAudioClass === 'function' ? 'backend' : 'backendHtml',
      volume,
      paused: false,
      offset: position.offset || 0,
      buffer: null,
      wavBytes: null,
      abortController,
    };
    current.current = request;
    setStatus('starting');

    const requestedStyle = typeof webAudioClass === 'function' ? 'natural' : voiceStyleRef.current;

    void (async () => {
      const res = await fetchBackendChunk(backendChunks[backendIndex], request, {
        style: requestedStyle,
        signal: { signal: abortController.signal, controller: abortController },
        timeoutMs: BACKEND_FETCH_TIMEOUT_MS,
      });
      if (current.current !== request) return;
      if (!res.ok) {
        if (shouldFallbackAfterFetchError(true, res.timedOut, res.aborted)) {
          startWebSpeech(position);
        } else {
          stop();
        }
        return;
      }

      if (typeof webAudioClass === 'function') {
        try {
          const ctx = ensureSynthContext();
          if (!ctx) throw new Error('AudioContext unavailable');
          request.buffer = await decodeAudio(ctx, res.wavBytes);
          request.synthesizedRate = res.synthesizedRate;
          if (current.current !== request) return;
          const ok = await playBackendBuffer(request);
          if (!ok && current.current === request) startWebSpeech(position);
        } catch {
          if (current.current === request) startWebSpeech(position);
        }
      } else {
        request.wavBytes = res.wavBytes;
        const ok = await playBackendHtmlAudio(request, res.wavBytes);
        if (!ok && current.current === request) startWebSpeech(position);
      }
    })();

    return true;
  }, [
    browserSpeechSupported,
    ensureSynthContext,
    fetchBackendChunk,
    htmlAudioSupported,
    language,
    localOnly,
    playBackendBuffer,
    playBackendHtmlAudio,
    release,
    startWebSpeech,
    stop,
    webAudioClass,
  ]);

  const setRate = useCallback((value) => {
    const next = Math.max(0.65, Math.min(1.35, Number(value)));
    if (!Number.isFinite(next)) return;
    rateRef.current = next;
    setRateState(next);
    writeStorage('nvip.ask.rate', String(next));

    const request = current.current;
    if (request?.mode === 'backend' && request.source && request.ctx && !request.paused) {
      const elapsed = Math.max(0, request.ctx.currentTime - (request.startedAt || 0));
      request.offset = (request.offset || 0) + elapsed * (request.playbackRate || 1);
      request.startedAt = request.ctx.currentTime;
      const nextPlaybackRate = Math.max(0.5, Math.min(2.0, next / (request.synthesizedRate || 1)));
      request.playbackRate = nextPlaybackRate;
      try {
        request.source.playbackRate.setValueAtTime(nextPlaybackRate, request.ctx.currentTime);
      } catch { /* Ignore if audio node stopped. */ }
    }
  }, []);

  const setVoiceStyle = useCallback((style) => {
    const next = normalizeVoiceStyle(style, defaultStyle);
    voiceStyleRef.current = next;
    setStyleState({ key: voiceStyleKey, value: next });
    writeStorage(voiceStyleKey, next);

    // Live-swap robot vs natural Web Audio DSP immediately without losing playback position.
    const request = current.current;
    if (request?.mode === 'backend' && request.buffer && request.ctx && !request.paused && request.activeStyle !== next) {
      const elapsed = Math.max(0, request.ctx.currentTime - (request.startedAt || 0));
      request.offset = Math.min(
        Math.max(0, request.buffer.duration - 0.08),
        (request.offset || 0) + elapsed * (request.playbackRate || 1),
      );
      request.cuePlayed = true;
      void playBackendBuffer(request);
    }
  }, [defaultStyle, playBackendBuffer, voiceStyleKey]);

  const speak = useCallback((turnId, reply) => {
    const rawSpoken = prepareSpokenAnswer(reply, language);
    const fullText = enhanceSpeechText(rawSpoken, language);
    const chunks = splitSpeechChunks(fullText);
    const backendChunks = splitBackendChunks(fullText);
    return chunks.length > 0 && start({
      turnId,
      fullText,
      chunks,
      backendChunks,
      index: 0,
      backendIndex: 0,
      offset: 0,
    });
  }, [start, language]);

  const previewVoice = useCallback((customText) => {
    if (current.current?.turnId === '__preview__' && (status === 'starting' || status === 'speaking')) {
      stop();
      return false;
    }
    const langSet = PREVIEW_LINES[language] || PREVIEW_LINES.en;
    const text = customText || langSet[voiceStyleRef.current] || langSet.robot;
    return speak('__preview__', { status: 'answered', answer: text });
  }, [language, speak, status, stop]);

  const autoSpeak = useCallback((turnId, reply) => {
    if (supported && autoReadRef.current && audioRef.current.preferences.enabled) speak(turnId, reply);
  }, [speak, supported]);

  const pause = useCallback(() => {
    const active = current.current;
    if (!active) return;
    let savedOffset = active.offset || 0;
    if (active.mode === 'backend' && active.ctx && active.startedAt != null) {
      savedOffset = Math.max(0, savedOffset + (active.ctx.currentTime - active.startedAt) * (active.playbackRate || 1));
    } else if (active.mode === 'backendHtml' && active.htmlAudio) {
      savedOffset = Math.max(0, active.htmlAudio.currentTime || savedOffset);
    }
    const position = release();
    if (!position) return;
    current.current = {
      turnId: position.turnId,
      fullText: position.fullText,
      chunks: position.chunks,
      backendChunks: position.backendChunks,
      index: position.index,
      backendIndex: position.backendIndex || 0,
      buffer: position.buffer,
      wavBytes: position.wavBytes,
      synthesizedRate: position.synthesizedRate,
      cuePlayed: true,
      offset: savedOffset,
      paused: true,
    };
    setSpeechLevel(0);
    setStatus('paused');
  }, [release]);

  const resume = useCallback(() => {
    if (current.current?.paused) start(current.current);
  }, [start]);

  useEffect(() => {
    const request = current.current;
    if (!request) return;
    const nextVolume = resolveSpeechVolume(audio.preferences);
    if (request.mode === 'backend' && nextVolume > 0) {
      request.volume = nextVolume;
      if (request.gainNode && request.ctx) {
        request.gainNode.gain.setValueAtTime(BACKEND_GAIN_BOOST * nextVolume, request.ctx.currentTime);
      }
      return;
    }
    if (request.mode === 'backendHtml' && nextVolume > 0) {
      request.volume = nextVolume;
      if (request.htmlAudio) {
        request.htmlAudio.volume = Math.min(1, BACKEND_GAIN_BOOST * nextVolume);
      }
      return;
    }
    if (nextVolume > 0 && (request.paused || request.volume === nextVolume)) return;
    const timer = setTimeout(() => {
      if (current.current !== request) return;
      if (!nextVolume) stop();
      else start(request);
    }, 0);
    return () => clearTimeout(timer);
  }, [audio.preferences, start, stop]);

  useEffect(() => {
    function hide() { if (document.hidden && current.current) stop(); }
    document.addEventListener('visibilitychange', hide);
    return () => {
      document.removeEventListener('visibilitychange', hide);
      release();
      const ctx = synthContextRef.current;
      synthContextRef.current = null;
      if (ctx && ctx.state !== 'closed') {
        try { Promise.resolve(ctx.close()).catch(() => {}); } catch { /* Cleanup. */ }
      }
    };
  }, [release, stop]);

  const activeVoice = pickPreferredVoice(voices, selectedVoiceUri, language);

  return {
    supported,
    status,
    engine,
    speechLevel,
    activeTurnId,
    autoRead,
    setAutoRead,
    voiceStyle,
    setVoiceStyle,
    voices,
    rate,
    setRate,
    selectedVoiceUri: activeVoice ? (activeVoice.voiceURI || activeVoice.name) : selectedVoiceUri,
    setSelectedVoiceUri,
    errorMessage,
    speak,
    previewVoice,
    prepareAnswer,
    autoSpeak,
    pause,
    resume,
    stop,
  };
}
