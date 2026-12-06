export function medianFlux(points) {
  const values = points.map(({ flux }) => flux).sort((a, b) => a - b);
  const middle = Math.floor(values.length / 2);
  const median = values.length % 2 ? values[middle] : values[middle - 1] / 2 + values[middle] / 2;
  return Number.isFinite(median) && median > 0 &&
    points.every(({ flux, uncertainty }) => Number.isFinite(flux / median) &&
      (uncertainty === null || Number.isFinite(uncertainty / median))) ? median : null;
}

export function centeredPhase(time, period, epoch) {
  const cycles = (time - epoch) / period;
  const fraction = cycles % 1;
  return fraction >= .5 ? fraction - 1 : fraction < -.5 ? fraction + 1 : fraction || 0;
}

export function phaseError({ period, epoch, compatible }, { timeUnit }) {
  if (!Number.isFinite(period) || period <= 0 || !Number.isFinite(epoch)) return 'Enter a finite epoch and a positive period.';
  if (!timeUnit || !compatible) return 'Choose a time unit and confirm the epoch and period use compatible timestamp metadata.';
  return '';
}

export function transformPoints(points, { view, median, period, epoch }) {
  return points.map((point) => ({
    ...point,
    x: view === 'phase' ? centeredPhase(point.time, period, epoch) : point.time,
    y: view === 'normalized' ? point.flux / median : point.flux,
    error: view === 'normalized' && point.uncertainty !== null ? point.uncertainty / median : point.uncertainty,
  }));
}

export const plotLimit = 3000;

export function displayPoints(points) {
  const sorted = [...points].sort((a, b) => a.x - b.x);
  if (sorted.length <= plotLimit) return sorted;
  const result = [sorted[0]];
  const buckets = (plotLimit - 2) / 2;
  for (let index = 0; index < buckets; index++) {
    const start = 1 + Math.floor(index * (sorted.length - 2) / buckets);
    const stop = 1 + Math.floor((index + 1) * (sorted.length - 2) / buckets);
    let min = start;
    let max = start;
    for (let j = start + 1; j < stop; j++) {
      if (sorted[j].y < sorted[min].y) min = j;
      if (sorted[j].y > sorted[max].y) max = j;
    }
    result.push(sorted[Math.min(min, max)]);
    if (min !== max) result.push(sorted[Math.max(min, max)]);
  }
  return [...result, sorted.at(-1)];
}

export function transitBrightness(radius, position, impact = 0) {
  const distance = Math.hypot(position, impact);
  if (distance >= 1 + radius) return 1;
  if (distance <= 1 - radius) return 1 - radius ** 2;
  const clamp = (value) => Math.max(-1, Math.min(1, value));
  const area = Math.acos(clamp((distance ** 2 + 1 - radius ** 2) / (2 * distance))) +
    radius ** 2 * Math.acos(clamp((distance ** 2 + radius ** 2 - 1) / (2 * distance * radius))) -
    .5 * Math.sqrt(Math.max(0, (-distance + 1 + radius) * (distance + 1 - radius) *
      (distance - 1 + radius) * (distance + 1 + radius)));
  return 1 - Math.max(0, area) / Math.PI;
}

export function simulateTransit(radius, duration, impact = 0) {
  const halfChord = Math.sqrt(Math.max(0, (1 + radius) ** 2 - impact ** 2));
  const span = halfChord > 0 ? halfChord : 1 + radius;
  return Array.from({ length: 241 }, (_, index) => {
    const x = (index - 120) * duration / 160;
    return { x, y: transitBrightness(radius, 2 * x * span / duration, impact) };
  });
}
