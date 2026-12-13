export const VOICE_STYLE_KEY = 'nvip.ask.voiceStyle';
export const VOICE_STYLES = Object.freeze(['robot', 'natural']);

export const PREVIEW_LINES = Object.freeze({
  en: Object.freeze({
    robot: 'NVIP robot companion online. Telemetry clear and ready to assist with NASA observations.',
    natural: 'NVIP companion voice ready to assist with NASA observations and cited evidence.',
  }),
  ar: Object.freeze({
    robot: 'مساعد NVIP الآلي متصل وجاهز لمساعدتك في الاستكشاف العلمي.',
    natural: 'صوت مساعد NVIP جاهز لمساعدتك في الاستكشاف العلمي.',
  }),
});

const EN_PRONUNCIATION_RULES = [
  [/\s+([.,;:!?])/g, '$1'],
  [/\bNVIP\b/g, 'N V I P'],
  [/\bJWST\b/g, 'James Webb Space Telescope'],
  [/\bISS\b/g, 'International Space Station'],
  [/\bCO(?:2|₂)\b/g, 'C O 2'],
  [/\bH(?:2|₂)O\b/g, 'H 2 O'],
  [/\bSO(?:2|₂)\b/g, 'S O 2'],
  [/\bCH(?:4|₄)\b/g, 'C H 4'],
  [/\bO(?:2|₂)\b/g, 'O 2'],
  [/\bN(?:2|₂)\b/g, 'N 2'],
  [/\bKOI-(\d+)\b/g, 'K O I $1'],
  [/\bTOI-(\d+)\b/g, 'T O I $1'],
  [/\bKIC\s+(\d+)\b/g, 'K I C $1'],
  [/\bTIC\s+(\d+)\b/g, 'T I C $1'],
  [/\bNDVI\b/g, 'N D V I'],
  [/\bRGB\b/g, 'R G B'],
  [/\bSNR\b/g, 'signal-to-noise ratio'],
  [/(\d+(?:\.\d+)?)\s*km\/s\b/gi, '$1 kilometers per second'],
  [/(\d+(?:\.\d+)?)\s*m\/s\b/gi, '$1 meters per second'],
  [/(\d+(?:\.\d+)?)\s*ppm\b/gi, '$1 parts per million'],
  [/(\d+(?:\.\d+)?)\s*kPa\b/g, '$1 kilopascals'],
  [/(\d+(?:\.\d+)?)\s*°C\b/g, '$1 degrees Celsius'],
  [/(\d+(?:\.\d+)?)\s*°F\b/g, '$1 degrees Fahrenheit'],
  [/(\d+(?:\.\d+)?)\s*(?:μm|µm)\b/g, '$1 micrometers'],
  [/(\d+(?:\.\d+)?)\s*nm\b/g, '$1 nanometers'],
  [/(\d+(?:\.\d+)?)\s*kg\b/g, '$1 kilograms'],
  [/(\d+(?:\.\d+)?)\s*km\b/g, '$1 kilometers'],
  [/(\d+(?:\.\d+)?)\s*AU\b/g, '$1 astronomical units'],
  [/~(\d)/g, 'about $1'],
  [/(\d+(?:\.\d+)?)\s*[–—]\s*(\d+(?:\.\d+)?)/g, '$1 to $2'],
  [/±/g, ' plus or minus '],
  [/≥/g, ' greater than or equal to '],
  [/≤/g, ' less than or equal to '],
  [/\s*[·•]\s*/g, ', '],
];

export function normalizeVoiceStyle(style, fallback = 'robot') {
  const clean = typeof style === 'string' ? style.trim().toLowerCase() : '';
  return VOICE_STYLES.includes(clean) ? clean : fallback;
}

export function enhanceSpeechText(text, language = 'en') {
  const clean = String(text ?? '').replace(/\s+/g, ' ').trim();
  if (!clean) return '';
  if (language !== 'en') {
    return clean.replace(/\s+([.,;:!?؟،])/g, '$1').replace(/\s+/g, ' ').trim();
  }
  let output = clean;
  for (const [pattern, replacement] of EN_PRONUNCIATION_RULES) {
    output = output.replace(pattern, replacement);
  }
  return output.replace(/\s+/g, ' ').trim();
}

export function splitBackendChunks(text, firstMax = 210, nextMax = 380) {
  const clean = String(text ?? '').trim();
  if (!clean) return [];
  const sentences = clean.match(/[^.!?؟]+(?:[.!?؟]+|$)/g) ?? [clean];
  const chunks = [];
  let buffer = '';
  const limitFor = () => (chunks.length === 0 ? firstMax : nextMax);

  for (const rawSentence of sentences) {
    const sentence = rawSentence.trim();
    if (!sentence) continue;
    const limit = limitFor();
    if (buffer && buffer.length + 1 + sentence.length > limit) {
      chunks.push(buffer);
      buffer = sentence;
    } else if (!buffer && sentence.length > limit) {
      const words = sentence.split(/\s+/);
      let part = '';
      for (const word of words) {
        const activeLimit = limitFor();
        if (part && part.length + 1 + word.length > activeLimit) {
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

export function resolveWebSpeechProfile(style = 'robot', rate = 0.98) {
  const safeRate = Number.isFinite(Number(rate)) ? Math.max(0.65, Math.min(1.35, Number(rate))) : 0.98;
  const resolvedStyle = normalizeVoiceStyle(style);
  return {
    style: resolvedStyle,
    rate: safeRate,
    pitch: resolvedStyle === 'robot' ? 1.06 : 1.0,
  };
}

export function sampleSyntheticSpeechLevel(elapsedMs, boundaryBoost = 0) {
  const t = Math.max(0, Number(elapsedMs) || 0) / 1000;
  const syllable = 0.5 + 0.5 * Math.sin(t * 14.5 + Math.sin(t * 3.7) * 1.4);
  const cadence = 0.5 + 0.5 * Math.sin(t * 5.2 + 0.9);
  const envelope = 0.24 + syllable * 0.36 + cadence * 0.16;
  const boost = Math.max(0, Math.min(0.42, Number(boundaryBoost) || 0));
  return Math.round(Math.min(0.95, Math.max(0.22, envelope + boost)) * 25) / 25;
}

export function playRobotCommCue(ctx, volume) {
  if (!ctx || ctx.state !== 'running' || !Number.isFinite(volume) || volume <= 0) return false;
  if (typeof ctx.createOscillator !== 'function' || typeof ctx.createGain !== 'function') return false;
  try {
    const now = ctx.currentTime;
    const peak = Math.min(0.065, Math.max(0.012, volume * 0.13));
    const notes = [
      { freq: 698.46, start: now, duration: 0.042 },
      { freq: 987.77, start: now + 0.036, duration: 0.052 },
    ];
    for (const note of notes) {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(note.freq, note.start);
      gain.gain.setValueAtTime(0.0001, note.start);
      gain.gain.exponentialRampToValueAtTime(peak, note.start + 0.008);
      gain.gain.exponentialRampToValueAtTime(0.0001, note.start + note.duration);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(note.start);
      osc.stop(note.start + note.duration + 0.01);
    }
    return true;
  } catch {
    return false;
  }
}

export function connectVoiceGraph(ctx, source, destination, { style = 'robot', gainValue = 0.4 } = {}) {
  const nodes = [source];
  const stoppables = [];
  const now = ctx.currentTime;
  const resolvedStyle = normalizeVoiceStyle(style);

  const compressor = ctx.createDynamicsCompressor();
  compressor.threshold.setValueAtTime(-20, now);
  compressor.knee.setValueAtTime(12, now);
  compressor.ratio.setValueAtTime(4, now);
  compressor.attack.setValueAtTime(0.003, now);
  compressor.release.setValueAtTime(0.12, now);
  nodes.push(compressor);

  const gainNode = ctx.createGain();
  gainNode.gain.setValueAtTime(Math.max(0, gainValue), now);
  nodes.push(gainNode);

  const analyser = ctx.createAnalyser();
  analyser.fftSize = 256;
  nodes.push(analyser);

  const canFilter = typeof ctx.createBiquadFilter === 'function';
  const canDelay = typeof ctx.createDelay === 'function';
  const canOsc = typeof ctx.createOscillator === 'function';

  if (resolvedStyle === 'robot' && canFilter && canDelay) {
    // 1. Spacecraft vocal clarity shaping: clean sub-rumble, sharpen consonants, tame upper hiss.
    const hp = ctx.createBiquadFilter();
    hp.type = 'highpass';
    hp.frequency.setValueAtTime(125, now);
    hp.Q.setValueAtTime(0.7, now);

    const presence = ctx.createBiquadFilter();
    presence.type = 'peaking';
    presence.frequency.setValueAtTime(2500, now);
    presence.Q.setValueAtTime(1.1, now);
    presence.gain.setValueAtTime(3.2, now);

    const lp = ctx.createBiquadFilter();
    lp.type = 'lowpass';
    lp.frequency.setValueAtTime(7600, now);
    lp.Q.setValueAtTime(0.7, now);

    source.connect(hp);
    hp.connect(presence);
    presence.connect(lp);
    nodes.push(hp, presence, lp);

    // 2. Parallel dry + 3-tap micro-resonator waveguide for sleek robotic/holographic character.
    const dryGain = ctx.createGain();
    dryGain.gain.setValueAtTime(0.86, now);

    const wetBus = ctx.createGain();
    wetBus.gain.setValueAtTime(0.36, now);

    const sumBus = ctx.createGain();
    sumBus.gain.setValueAtTime(0.945, now);

    lp.connect(dryGain);
    dryGain.connect(sumBus);
    nodes.push(dryGain, wetBus, sumBus);

    for (const [delayTime, tapWeight] of [[0.0052, 0.2], [0.0087, -0.14], [0.0139, 0.08]]) {
      const delay = ctx.createDelay(0.05);
      delay.delayTime.setValueAtTime(delayTime, now);
      const tapGain = ctx.createGain();
      tapGain.gain.setValueAtTime(tapWeight, now);
      lp.connect(delay);
      delay.connect(tapGain);
      tapGain.connect(wetBus);
      nodes.push(delay, tapGain);
    }
    wetBus.connect(sumBus);

    // 3. Subtle 5.5% harmonic shimmer evokes an AI mission companion without reducing speech clarity.
    if (canOsc) {
      const shimmerOsc = ctx.createOscillator();
      shimmerOsc.type = 'sine';
      shimmerOsc.frequency.setValueAtTime(88, now);
      const shimmerDepth = ctx.createGain();
      shimmerDepth.gain.setValueAtTime(0.055, now);
      shimmerOsc.connect(shimmerDepth);
      shimmerDepth.connect(sumBus.gain);
      shimmerOsc.start(now);
      nodes.push(shimmerOsc, shimmerDepth);
      stoppables.push(shimmerOsc);
    }

    sumBus.connect(compressor);
  } else if (canFilter) {
    const hp = ctx.createBiquadFilter();
    hp.type = 'highpass';
    hp.frequency.setValueAtTime(85, now);
    hp.Q.setValueAtTime(0.7, now);

    const presence = ctx.createBiquadFilter();
    presence.type = 'peaking';
    presence.frequency.setValueAtTime(2600, now);
    presence.Q.setValueAtTime(1.0, now);
    presence.gain.setValueAtTime(1.5, now);

    source.connect(hp);
    hp.connect(presence);
    presence.connect(compressor);
    nodes.push(hp, presence);
  } else {
    source.connect(compressor);
  }

  compressor.connect(gainNode);
  gainNode.connect(analyser);
  analyser.connect(destination);

  function cleanup() {
    for (const osc of stoppables) {
      try { osc.stop(); } catch { /* Already stopped. */ }
    }
    for (const node of nodes) {
      try { node.disconnect(); } catch { /* Already disconnected. */ }
    }
  }

  return { gainNode, analyser, cleanup, style: resolvedStyle };
}
