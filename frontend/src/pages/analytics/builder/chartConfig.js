import { chartLimits } from './statistics.js';

export const chartFamilies = {
  histogram: { label: 'Numeric histogram', roles: [['Measurement', ['number']]] },
  frequency: { label: 'Category or Boolean frequency', roles: [['Category', ['category', 'boolean']]] },
  scatter: { label: 'Numeric scatter', roles: [['X measurement', ['number']], ['Y measurement', ['number']]] },
  temporal: { label: 'Temporal observations', roles: [['Time', ['date', 'datetime']], ['Measurement', ['number']]] },
  grouped: { label: 'Grouped comparison', roles: [['Grouping column', ['category', 'boolean']], ['Measurement', ['number']]] },
  quality: { label: 'Data quality', roles: [] },
};

export function compatibleColumns(columns, kind, index) {
  const types = chartFamilies[kind]?.roles[index]?.[1];
  return types ? columns.filter(({ activeType }) => types.includes(activeType)) : columns;
}

export function chartError(config, columns) {
  const family = chartFamilies[config.kind];
  if (!family) return 'Choose a supported chart family.';
  if (config.kind === 'quality') {
    if (config.columns.length > 1 || config.columns.some((id) => !columns.some((column) => column.id === id))) return 'Choose an available quality column.';
  } else if (config.columns.length !== family.roles.length || new Set(config.columns).size !== config.columns.length ||
    config.columns.some((id, index) => !compatibleColumns(columns, config.kind, index).some((column) => column.id === id))) {
    return 'Choose distinct columns with compatible active types.';
  }
  if (config.kind === 'histogram' && config.bins != null && (!Number.isInteger(config.bins) || config.bins < 1 || config.bins > chartLimits.bins)) return 'Enter a whole bin count from 1 to 30.';
  return null;
}

export function defaultChart(kind, columns) {
  const selected = [];
  for (const [index] of chartFamilies[kind].roles.entries()) {
    selected.push(compatibleColumns(columns, kind, index).find(({ id }) => !selected.includes(id))?.id ?? '');
  }
  return { kind, columns: selected, bins: null, title: '', presentation: 'count', aggregation: 'mean' };
}

export const availableFamilies = (columns) => Object.keys(chartFamilies).filter((kind) => !chartError(defaultChart(kind, columns), columns));
export const computationKey = ({ kind, columns, bins }) => JSON.stringify([kind, columns, kind === 'histogram' ? bins ?? null : null]);

export function moveChart(configs, index, offset) {
  const target = index + offset;
  if (index < 0 || index >= configs.length || target < 0 || target >= configs.length) return configs;
  const next = [...configs];
  [next[index], next[target]] = [next[target], next[index]];
  return next;
}

export function addChart(configs, config) {
  return configs.length >= chartLimits.charts || configs.some(({ id }) => id === config.id) ? configs : [...configs, config];
}

export const removeChart = (configs, id) => configs.filter((config) => config.id !== id);

const abbreviate = (value, limit) => value.length > limit ? value.slice(0, limit - 1) + '…' : value;

export function columnNames(columns, metadata) {
  const labels = new Map(), frequencies = new Map();
  for (const { id, name } of columns) {
    const { label, unit } = metadata[id] ?? {};
    const display = abbreviate(label?.trim() || name, 160) + (unit?.trim() ? ' (' + abbreviate(unit.trim(), 80) + ')' : '');
    labels.set(id, display);
    frequencies.set(display, (frequencies.get(display) ?? 0) + 1);
  }
  return new Map([...labels].map(([id, label]) => [id, frequencies.get(label) > 1 ? label + ' · ' + id : label]));
}

export function recommendedConfigs(charts, columns) {
  return charts.map(({ kind, columns: selected }, index) => ({
    ...defaultChart(kind, columns), id: 'recommended-' + (index + 1), columns: selected,
  }));
}
