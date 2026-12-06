export const measurements = [
  ['Orbital period', 'days', 'koi_period', 'pl_orbper', [0, 1, 3, 10, 30, 100, 365, 1000], 1000],
  ['Transit duration', 'hours', 'koi_duration', 'pl_trandurh', [0, 1, 2, 4, 8, 16, 32], null],
  ['Transit depth', 'ppm', 'koi_depth', 'pl_trandep', [0, 100, 300, 1000, 3000, 10000, 100000], null],
  ['Planetary radius', 'Earth radii', 'koi_prad', 'pl_rade', [0, 1, 2, 4, 8, 16, 25], 25],
  ['Insolation', 'Earth flux', 'koi_insol', 'pl_insol', [0, 0.1, 1, 10, 100, 1000, 10000], null],
];

const numericToken = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i;

export function measurementStatus(raw, maximum) {
  const token = raw.trim();
  if (!token) return 'missing';
  const value = Number(token);
  if (!numericToken.test(token) || !Number.isFinite(value) ||
      (value === 0 && /[1-9]/.test(token.split(/[eE]/)[0]))) return 'invalid';
  if (value <= 0) return 'nonpositive';
  return maximum !== null && value > maximum ? 'aboveMaximum' : 'passed';
}

export function createMeasurementTally(edges) {
  const distribution = () => ({ count: 0, min: null, max: null, bins: Array(edges.length + 1).fill(0) });
  return { missing: 0, invalid: 0, nonpositive: 0, aboveMaximum: 0, available: distribution(), screened: distribution() };
}

export function tallyMeasurement(tally, raw, edges, maximum) {
  const status = measurementStatus(raw, maximum);
  if (status !== 'passed') tally[status]++;
  if (status === 'missing' || status === 'invalid') return;
  const value = Number(raw);
  // Upper-inclusive bins keep an exact ceiling with values passing that ceiling.
  const boundary = edges.findIndex((edge) => value <= edge);
  const bin = boundary === -1 ? edges.length : boundary;
  const add = (distribution) => {
    distribution.count++;
    distribution.min = distribution.min === null ? value : Math.min(value, distribution.min);
    distribution.max = distribution.max === null ? value : Math.max(value, distribution.max);
    distribution.bins[bin]++;
  };
  add(tally.available);
  if (status === 'passed') add(tally.screened);
}
