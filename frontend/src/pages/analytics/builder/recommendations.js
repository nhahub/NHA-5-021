import { chartLimits } from './statistics.js';

function bestPaired(leftColumns, numericColumns, kind) {
  let best;
  for (const column of leftColumns) {
    for (const numeric of numericColumns) {
      let count = 0;
      const groups = new Map();
      for (let i = 0; i < column.values.length; i++) {
        const value = column.values[i];
        if (value === null || !Number.isFinite(numeric.values[i])) continue;
        count++;
        if (kind === 'grouped') groups.set(value, (groups.get(value) ?? 0) + 1);
      }
      if (count < 3 || (kind === 'grouped' && [...groups.values()].filter((size) => size >= 2).length < 2)) continue;
      if (!best || count > best.count) best = { kind, columns: [column, numeric], count };
    }
  }
  return best;
}

export function recommendCharts({ numeric, categories, temporal, profile, pairs }) {
  const chosen = [];
  const variable = numeric.filter(({ stats }) => stats.min < stats.max);
  const distribution = [...variable, ...numeric.filter(({ stats }) => stats.min === stats.max)]
    .find(({ sorted }) => sorted.length >= 2);
  if (distribution) chosen.push({
    kind: 'histogram', columns: [distribution], count: distribution.sorted.length,
    reason: distribution.stats.min === distribution.stats.max ? 'All valid values are equal. A single bar shows the observed value.' :
      'A numeric measurement has enough variation to show its distribution.',
  });

  const frequencies = categories.filter(({ frequency }) => frequency.distinct > 1 && frequency.modalCount > 1)
    .sort((a, b) => b.frequency.valid - a.frequency.valid || a.index - b.index);
  const frequency = (column) => ({
    kind: 'frequency', columns: [column], count: column.frequency.valid,
    reason: 'This column has multiple observed values. Counts show how common each is.',
  });
  if (frequencies[0]) chosen.push(frequency(frequencies[0]));

  let scatter;
  for (const pair of pairs) {
    if (pair[0] !== pair[1] && pair[3] !== null && (!scatter || pair[2] > scatter[2])) scatter = pair;
  }
  if (scatter) chosen.push({
    kind: 'scatter', columns: [numeric[scatter[0]], numeric[scatter[1]]], count: scatter[2],
    reason: 'These measurements vary across the largest available paired cohort.',
  });
  const timeChart = bestPaired(temporal, numeric, 'temporal');
  if (timeChart) chosen.push({ ...timeChart, reason: 'These observations pair an unambiguous time value with a valid measurement.' });
  const grouped = bestPaired(categories.filter(({ frequency }) => frequency.distinct > 1), numeric, 'grouped');
  if (grouped) chosen.push({ ...grouped, reason: 'At least two groups have multiple paired measurements for comparison.' });

  const issues = (column) => column.missing + column.invalid + column.unvalidated;
  const quality = profile.columns.filter(issues).sort((a, b) => issues(b) - issues(a));
  if (quality.length) chosen.push({
    kind: 'quality', columns: [], count: profile.records,
    entries: quality.slice(0, chartLimits.categories),
    omitted: Math.max(0, quality.length - chartLimits.categories),
    reason: 'Some columns contain missing or incompatible cells that affect the analytical cohorts.',
  });
  const otherFrequency = frequencies.find((column) => column.activeType !== frequencies[0].activeType);
  if (otherFrequency && chosen.length < chartLimits.charts) chosen.push(frequency(otherFrequency));
  return chosen;
}
