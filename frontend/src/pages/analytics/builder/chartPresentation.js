const formatted = new Intl.NumberFormat('en-US', { maximumSignificantDigits: 8 });
export const displayNumber = (value) => value === null ? 'Unavailable' :
  value !== 0 && (Math.abs(value) < 1e-4 || Math.abs(value) >= 1e9) ? value.toExponential(6) : formatted.format(value);

// Plotly supports a subset of HTML in chart text. Escape user text before it reaches Plotly.
export const plotText = (value) => String(value).replace(/[\r\n\t]/g, ' ').replaceAll('&', '&amp;')
  .replaceAll('<', '&lt;').replaceAll('>', '&gt;');

export function chartModel(spec, names, config = {}) {
  const [first, second] = spec.columns.map((id) => names.get(id));
  const label = (entry, index) => (index + 1) + '. ' + entry.label;
  const bar = (x, y, name, customdata, hovertemplate) => ({ type: 'bar', x, y, name, customdata, hovertemplate });
  const name = (id) => names.get(id);
  const categoryBar = (entries, metrics) => metrics.map(([key, title]) => {
    const x = entries.map(label).map(plotText);
    return bar(x, entries.map((entry) => entry[key]), title, entries.map((entry) => entry.count ?? spec.count),
      '%{x}<br>%{y:.8g}<br>Contributing rows: %{customdata}<extra>%{fullData.name}</extra>');
  });
  if (spec.kind === 'histogram') {
    const bins = spec.bins.map(({ lower, upper, inclusive }) => lower === upper ? String(lower) : '[' + lower + ', ' + upper + (inclusive ? ']' : ')'));
    return {
      title: 'Distribution of ' + first, x: first + ' bins', y: 'Observations',
      traces: [bar(bins.map((_, i) => 'Bin ' + (i + 1)), spec.bins.map(({ count }) => count), 'Count',
        bins, '%{x}<br>%{customdata}<br>%{y} observations<extra></extra>')],
      headers: ['Bin boundaries', 'Count'], rows: spec.bins.map(({ count }, i) => [bins[i], count]),
    };
  }
  if (spec.kind === 'frequency') {
    const percent = config.presentation === 'percent';
    return {
    title: 'Frequency of ' + first, x: first, y: percent ? 'Percentage of valid rows' : 'Observations',
    traces: [bar(spec.entries.map(label).map(plotText), spec.entries.map(({ count, share }) => percent ? 100 * share : count), percent ? 'Share' : 'Count',
      spec.entries.map(({ share, count }) => count + ' observations · ' + (100 * share).toFixed(2) + '% of valid rows'), '%{x}<br>%{customdata}<extra></extra>')],
    headers: ['Category', 'Kind', 'Count', 'Share of valid'], rows: spec.entries.map(({ id, label: value, count, share }) =>
      [value, id === 'remainder' ? 'Remainder' : 'Source category', count, (100 * share).toFixed(2) + '%']),
    };
  }
  if (spec.kind === 'grouped') {
    const metric = { mean: 'Mean', median: 'Median', count: 'Valid paired observations' };
    const aggregation = config.aggregation ?? 'mean';
    return {
    title: second + ' by ' + first, x: first, y: metric[aggregation] + (aggregation === 'count' ? '' : ' · ' + second),
    traces: categoryBar(spec.entries, [[aggregation, metric[aggregation]]]),
    headers: ['Group', 'Paired rows', 'Mean', 'Median'],
    rows: spec.entries.map(({ label: value, count, mean, median }) => [value, count, mean ?? 'Unavailable', median ?? 'Unavailable']),
    };
  }
  if (spec.kind === 'quality') return {
    title: 'Data quality', x: 'Column', y: 'Cells', legend: true,
    traces: categoryBar(spec.entries.map((entry) => ({ ...entry, label: name(entry.id) })), [['missing', 'Missing'], ['invalid', 'Invalid'], ['unvalidated', 'Unvalidated']]),
    headers: ['Column', 'Selected observations', 'Missing', 'Invalid', 'Unvalidated'],
    rows: spec.entries.map(({ id, missing, invalid, unvalidated }) => [name(id), spec.count, missing, invalid, unvalidated]),
  };
  const temporal = spec.kind === 'temporal';
  return {
    title: temporal ? second + ' over ' + first : second + ' versus ' + first,
    x: first + (temporal && !spec.dateOnly ? ' (UTC)' : ''), y: second, date: temporal, dateOnly: spec.dateOnly,
    traces: [{
      type: 'scatter', mode: 'markers', x: spec.points.map(({ x }) => x), y: spec.points.map(({ y }) => y),
      customdata: spec.points.map(({ row, sourceTime }) => temporal ? [row, plotText(sourceTime)] : [row]),
      hovertemplate: (temporal ? '%{customdata[1]}' : '%{x:.8g}') + '<br>%{y:.8g}<br>Source row %{customdata[0]}<extra></extra>',
    }],
    headers: ['Source row', first, second], rows: spec.points.map(({ row, x, y, sourceTime }) => [row, sourceTime ?? x, y]),
  };
}
