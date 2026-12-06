import { chartLimits, describeNumbers, histogram, sampleDisplay } from './statistics.js';

const ordered = (a, b) => a < b ? -1 : a > b ? 1 : 0;
const shortened = (value) => value.length > 160 ? value.slice(0, 159) + '…' : value;

export function frequency(values) {
  const counts = new Map();
  let valid = 0;
  for (const value of values) {
    if (value === null) continue;
    const label = String(value);
    counts.set(label, (counts.get(label) ?? 0) + 1);
    valid++;
  }
  const ranked = [...counts].sort(([a, n], [b, m]) => m - n || ordered(a, b));
  const named = ranked.slice(0, chartLimits.categories).map(([label, count], i) =>
    ({ id: 'category-' + (i + 1), label: shortened(label), count }));
  const omitted = ranked.length - named.length;
  if (omitted) named.push({ id: 'remainder', label: 'Remaining categories', count: ranked.slice(named.length).reduce((n, [, count]) => n + count, 0) });
  return {
    valid, distinct: ranked.length, entries: named.map((entry) => ({ ...entry, share: entry.count / valid })),
    modalCount: ranked[0]?.[1] ?? 0, tieCount: ranked.filter(([, count]) => count === ranked[0][1]).length, omitted,
  };
}

// The input has already passed strict calendar and timezone validation.
export function temporalValue(value) {
  const fraction = /\.(\d+)/.exec(value)?.[1]?.padEnd(9, '0') ?? '000000000';
  const normalized = value.length === 10 ? value + 'T00:00:00Z' :
    value.replace(/\.\d+/, '.' + fraction.slice(0, 3));
  return { epoch: Date.parse(normalized), nanos: Number(fraction.slice(3)) };
}

export function prepareChart(candidate) {
  const { kind, columns } = candidate;
  const spec = {
    kind, columns: columns.map(({ id }) => id), reason: candidate.reason, count: candidate.count,
  };
  if (kind === 'histogram') return { ...spec, bins: histogram(columns[0].sorted, candidate.bins) };
  if (kind === 'frequency') return { ...spec, entries: columns[0].frequency.entries, omitted: columns[0].frequency.omitted };
  if (kind === 'quality') return { ...spec, entries: candidate.entries, omitted: candidate.omitted };
  const [x, y] = columns;
  if (kind === 'grouped') {
    const groups = new Map();
    for (let i = 0; i < x.values.length; i++) {
      if (x.values[i] === null || !Number.isFinite(y.values[i])) continue;
      const key = String(x.values[i]);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(y.values[i]);
    }
    const ranked = [...groups].sort(([a, av], [b, bv]) => bv.length - av.length || ordered(a, b));
    const entries = ranked.slice(0, chartLimits.categories).map(([label, values], i) => {
      values.sort((a, b) => a - b);
      const { mean, median } = describeNumbers(values);
      return { id: 'group-' + (i + 1), label: shortened(label), count: values.length, mean, median };
    });
    return { ...spec, count: ranked.reduce((sum, [, values]) => sum + values.length, 0), entries, omitted: ranked.length - entries.length };
  }
  const points = [];
  for (let i = 0; i < x.values.length; i++) {
    if (!Number.isFinite(y.values[i])) continue;
    const left = x.values[i];
    if (kind === 'temporal' && left !== null) {
      const { epoch, nanos } = temporalValue(left);
      points.push({ x: epoch, nanos, y: y.values[i], row: candidate.sourceRows?.[i] ?? i + 1, sourceTime: left });
    } else if (kind === 'scatter' && Number.isFinite(left)) {
      points.push({ x: left, y: y.values[i], row: candidate.sourceRows?.[i] ?? i + 1 });
    }
  }
  if (kind === 'temporal') points.sort((a, b) => a.x - b.x || a.nanos - b.nanos || a.row - b.row);
  return { ...spec, count: points.length, dateOnly: x.activeType === 'date', points: sampleDisplay(points) };
}
