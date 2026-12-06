export const audioSampleLimit = 96;

export function prepareSequence(points, { phase = false } = {}) {
  const ordered = points.filter(({ x }) => Number.isFinite(x)).sort((a, b) => a.x - b.x);
  const usable = ordered.filter(({ y }) => Number.isFinite(y));
  if (!usable.length) return null;
  let min = Infinity;
  let max = -Infinity;
  for (const { y } of usable) { min = Math.min(min, y); max = Math.max(max, y); }
  const intervals = phase ? [] : usable.slice(1).map((point, index) => point.x - usable[index].x)
    .filter((gap) => Number.isFinite(gap) && gap > 0).sort((a, b) => a - b);
  const cadence = intervals.length >= 3 ? intervals[Math.floor((intervals.length - 1) / 2)] : null;
  const frames = [];
  let prior = null;
  for (const point of ordered) {
    if (!Number.isFinite(point.y)) {
      if (frames.at(-1) !== null) frames.push(null);
      prior = null;
      continue;
    }
    if (prior && cadence && (point.x - prior.x) / cadence > 3) frames.push(null);
    frames.push(point);
    prior = point;
  }
  const observations = frames.filter(Boolean).length;
  // Sample real observations at evenly spaced indices and retain a rest between
  // successive selected observations whenever their intervening sequence has a gap.
  const reservedRests = Math.min(frames.length - observations, Math.floor(audioSampleLimit / 2));
  const take = Math.min(observations, audioSampleLimit - reservedRests);
  let seen = 0;
  let selected = 0;
  let gap = false;
  const samples = [];
  for (const point of frames) {
    if (!point) { gap = true; continue; }
    const target = take === 1 ? 0 : Math.round(selected * (observations - 1) / (take - 1));
    if (seen++ !== target) continue;
    if (gap && samples.length) samples.push(null);
    samples.push(point);
    gap = false;
    selected++;
  }
  return { samples, min, max, observations, audible: take, rests: samples.length - take };
}

export function audibleFrequency(value, min, max, reference, semitones) {
  if (!Number.isFinite(value)) return null;
  const span = max - min;
  const fraction = min === max ? .5 : Number.isFinite(span) ? (value - min) / span :
    (value / 2 - min / 2) / (max / 2 - min / 2);
  return reference * 2 ** ((Math.max(0, Math.min(1, fraction)) - .5) * semitones / 12);
}
