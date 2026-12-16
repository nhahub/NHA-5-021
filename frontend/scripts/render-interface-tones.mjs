// Rebuild the small MP3 cues for browsers with media playback only. Requires ffmpeg.
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { renderInfall } from '../src/features/audio/infall.js';
import { tones } from '../src/features/audio/tones.js';

function mediaTone(from, to, duration, triangle) {
  const rate = 16000;
  const samples = Math.ceil(duration * rate);
  const wav = new ArrayBuffer(44 + samples * 2);
  const header = new DataView(wav);
  function text(offset, value) {
    for (let i = 0; i < value.length; i++) header.setUint8(offset + i, value.charCodeAt(i));
  }
  text(0, 'RIFF');
  header.setUint32(4, wav.byteLength - 8, true);
  text(8, 'WAVEfmt ');
  header.setUint32(16, 16, true);
  header.setUint16(20, 1, true);
  header.setUint16(22, 1, true);
  header.setUint32(24, rate, true);
  header.setUint32(28, rate * 2, true);
  header.setUint16(32, 2, true);
  header.setUint16(34, 16, true);
  text(36, 'data');
  header.setUint32(40, samples * 2, true);
  let phase = 0;
  for (let i = 0; i < samples; i++) {
    phase += 2 * Math.PI * (from + (to - from) * i / samples) / rate;
    const envelope = Math.min(1, i / (.008 * rate)) * (1 - i / samples);
    const sine = Math.sin(phase);
    const wave = triangle ? 2 * Math.asin(sine) / Math.PI : sine;
    header.setInt16(44 + i * 2, Math.round(32767 * wave * envelope), true);
  }
  return Buffer.from(wav);
}

function render(name, from, to, duration, triangle) {
  const target = fileURLToPath(new URL('../public/audio/effects/' + name + '.mp3', import.meta.url));
  execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-f', 'wav', '-i', 'pipe:0',
    '-map_metadata', '-1', '-codec:a', 'libmp3lame', '-b:a', '48k', target],
    { input: mediaTone(from, to, duration, triangle) });
}
for (const [name, [from, to, seconds]] of Object.entries(tones)) {
  if (process.argv.includes('--infall-only')) break;
  const triangle = name === 'themeTransform';
  render(name, from, to, seconds, triangle);
  if (triangle) render(name + '-dark', to, from, seconds, true);
}

for (const duration of [680, 1080, 1120]) {
  const rate = 24000;
  const samples = new Float32Array(rate * duration / 1000);
  let seed = 41;
  renderInfall(samples, rate, () => ((seed = seed * 16807 % 2147483647) / 2147483647));
  const target = fileURLToPath(new URL('../public/audio/effects/infall-' + duration + '.mp3', import.meta.url));
  execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-f', 'f32le', '-ar', String(rate),
    '-ac', '1', '-i', 'pipe:0', '-map_metadata', '-1', '-codec:a', 'libmp3lame', '-b:a', '64k', target],
    { input: Buffer.from(samples.buffer) });
}
