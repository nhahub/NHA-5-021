export const number = (value) => value.toLocaleString('en-US');
export const percent = (count, total) => total > 0 ? (100 * count / total).toFixed(2) + '%' : 'Unavailable';

export function measurementCohort(catalog, measurement, disposition, scope) {
  const tally = measurement?.cohorts[disposition];
  if (!tally || (disposition !== 'all' && !Object.hasOwn(catalog.dispositions, disposition))) return null;
  const base = disposition === 'all' ? catalog.records : catalog.dispositions[disposition];
  if (!['catalog', 'available', 'screened'].includes(scope)) return null;
  const distribution = scope === 'screened' ? tally.screened : tally.available;
  return { base, selected: scope === 'catalog' ? base : distribution.count, distribution, tally };
}

export function countSeries(name, labels, counts, denominator, color) {
  return {
    name, color,
    points: labels.map((label, index) => ({ label, count: counts[index], denominator })),
  };
}

export function barTrace(series, asPercent, color) {
  return {
    name: series.name, type: 'bar', orientation: 'h',
    x: series.points.map(({ count, denominator }) => asPercent ? 100 * count / denominator : count),
    y: series.points.map(({ label }) => label),
    customdata: series.points.map(({ count, denominator }) => number(count) + ' / ' + number(denominator)),
    marker: { color },
    hovertemplate: '%{y}<br>%{customdata}' + (asPercent ? ' (%{x:.2f}%)' : '') + '<extra>%{fullData.name}</extra>',
  };
}
