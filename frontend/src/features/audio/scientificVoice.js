export function playScientificSequence(context, { frames, duration, offset, volume }, complete) {
  if (frames.length < 1 || frames.length > 96 || !Number.isFinite(duration) || duration < 8 || duration > 20 ||
    !Number.isFinite(offset) || offset < 0 || offset >= duration || !Number.isFinite(volume) || volume <= 0 || volume > 1) {
    throw new RangeError('Invalid sonification playback bounds.');
  }
  const oscillator = context.createOscillator();
  const envelope = context.createGain();
  const start = context.currentTime;
  const step = duration / frames.length;
  const peak = .075 * volume;
  const end = start + duration - offset;
  let stopped = false;

  function release() {
    if (stopped) return;
    stopped = true;
    oscillator.onended = null;
    try { oscillator.stop(); } catch { /* Already ended. */ }
    oscillator.disconnect();
    envelope.disconnect();
  }

  try {
    envelope.gain.setValueAtTime(0, start);
    for (let index = Math.floor(offset / step); index < frames.length; index++) {
      const frequency = frames[index].frequency;
      if (!Number.isFinite(frequency) || frequency < 100 || frequency > 1000) continue;
      const begins = start + Math.max(0, index * step - offset);
      const ends = start + (index + 1) * step - offset;
      const edge = Math.min(.014, (ends - begins) / 3);
      oscillator.frequency.setValueAtTime(frequency, begins);
      envelope.gain.setValueAtTime(0, begins);
      envelope.gain.linearRampToValueAtTime(peak, begins + edge);
      envelope.gain.setValueAtTime(peak, ends - edge);
      envelope.gain.linearRampToValueAtTime(0, ends);
    }
    oscillator.connect(envelope).connect(context.destination);
    oscillator.onended = () => { release(); complete(); };
    oscillator.start(start);
    oscillator.stop(end);
  } catch (error) {
    release();
    throw error;
  }
  return { stop: release, elapsed: () => Math.min(duration, offset + Math.max(0, context.currentTime - start)) };
}
