const usable = (value) => Number.isFinite(value) ? value : null;

function interpolate(a, b, weight) {
  if (!weight || a === b) return a;
  const span = b - a;
  return Number.isFinite(span) ? a + span * weight : a * (1 - weight) + b * weight;
}

function quantile(sorted, fraction) {
  const position = (sorted.length - 1) * fraction;
  const index = Math.floor(position);
  return interpolate(sorted[index], sorted[Math.ceil(position)], position - index);
}

export function describeNumbers(sorted) {
  const n = sorted.length;
  if (!n) {
    return { min: null, max: null, mean: null, median: null, q1: null, q3: null, iqr: null,
      sampleVariance: null, sampleSD: null };
  }
  const min = sorted[0], max = sorted[n - 1];
  const range = max - min;
  const centered = Number.isFinite(range);
  const scale = (centered ? range : Math.max(Math.abs(min), Math.abs(max))) || 1;
  let mean = 0, m2 = 0;
  for (const [i, value] of sorted.entries()) {
    const scaled = (centered ? value - min : value) / scale;
    const delta = scaled - mean;
    mean += delta / (i + 1);
    m2 += delta * (scaled - mean);
  }
  const q1 = quantile(sorted, 0.25), q3 = quantile(sorted, 0.75);
  const scaledSD = n > 1 ? Math.sqrt(Math.max(0, m2) / (n - 1)) : null;
  const restoredSD = scaledSD === null ? null : usable(scaledSD * scale);
  const sd = restoredSD === 0 && scaledSD > 0 ? null : restoredSD;
  const variance = sd === null ? null : usable(sd * sd);
  return {
    min, max, mean: usable(centered ? interpolate(min, max, mean) : mean * scale), median: quantile(sorted, 0.5), q1, q3,
    iqr: usable(q3 - q1), sampleVariance: variance === 0 && sd > 0 ? null : variance, sampleSD: sd,
  };
}

// Arrays are aligned to source rows with NaN representing unavailable values.
export function pearson(x, y) {
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  let count = 0;
  for (let i = 0; i < x.length; i++) {
    if (!Number.isFinite(x[i]) || !Number.isFinite(y[i])) continue;
    minX = Math.min(minX, x[i]); maxX = Math.max(maxX, x[i]);
    minY = Math.min(minY, y[i]); maxY = Math.max(maxY, y[i]);
    count++;
  }
  if (count < 3 || minX === maxX || minY === maxY) return { n: count, r: null };
  const xRange = maxX - minX, yRange = maxY - minY;
  const centerX = Number.isFinite(xRange), centerY = Number.isFinite(yRange);
  const xScale = centerX ? xRange : Math.max(Math.abs(minX), Math.abs(maxX));
  const yScale = centerY ? yRange : Math.max(Math.abs(minY), Math.abs(maxY));
  let n = 0, meanX = 0, meanY = 0, xx = 0, yy = 0, xy = 0;
  for (let i = 0; i < x.length; i++) {
    if (!Number.isFinite(x[i]) || !Number.isFinite(y[i])) continue;
    const a = (centerX ? x[i] - minX : x[i]) / xScale;
    const b = (centerY ? y[i] - minY : y[i]) / yScale;
    n++;
    const dx = a - meanX, dy = b - meanY;
    meanX += dx / n;
    meanY += dy / n;
    xx += dx * (a - meanX);
    yy += dy * (b - meanY);
    xy += dx * (b - meanY);
  }
  const r = n >= 3 && xx > 0 && yy > 0 ? (xy / Math.sqrt(xx)) / Math.sqrt(yy) : NaN;
  return { n, r: Number.isFinite(r) ? Math.max(-1, Math.min(1, r)) : null };
}

export function histogram(sorted, binCount) {
  if (!sorted.length) return [];
  const min = sorted[0], max = sorted.at(-1);
  if (min === max) return [{ lower: min, upper: max, count: sorted.length, inclusive: true }];
  const target = binCount ?? Math.min(chartLimits.bins, Math.ceil(Math.log2(sorted.length)) + 1);
  const edges = [min];
  for (let i = 1; i < target; i++) {
    const value = interpolate(min, max, i / target);
    if (value > edges.at(-1) && value < max) edges.push(value);
  }
  edges.push(max);
  const bins = edges.slice(0, -1).map((lower, i) => ({
    lower, upper: edges[i + 1], count: 0, inclusive: i === edges.length - 2,
  }));
  let bin = 0;
  for (const value of sorted) {
    while (bin < bins.length - 1 && value >= bins[bin].upper) bin++;
    bins[bin].count++;
  }
  return bins;
}

export const chartLimits = Object.freeze({ charts: 6, points: 3000, categories: 20, bins: 30 });

export function sampleDisplay(rows) {
  if (rows.length <= chartLimits.points) return rows;
  return Array.from({ length: chartLimits.points }, (_, index) =>
    rows[Math.floor(index * (rows.length - 1) / (chartLimits.points - 1))]);
}
