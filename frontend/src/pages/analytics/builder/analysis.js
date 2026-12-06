import { prepareChart, frequency } from './chartPreparation.js';
import { interpretNonmissing, isMissing } from './profiling.js';
import { recommendCharts } from './recommendations.js';
import { chartLimits, describeNumbers, pearson } from './statistics.js';
import { chartError } from './chartConfig.js';

const analysisTypes = new Set(['number', 'boolean', 'category', 'date', 'datetime']);

export function analyzeDataset(dataset, profile, { tokens = [] } = {}) {
  return prepareAnalysis(dataset, profile, tokens).recommend();
}

export function prepareAnalysis(dataset, profile, tokens = []) {
  const missing = new Set(tokens);
  const numeric = [], categories = [], temporal = [];
  for (const [index, column] of profile.columns.entries()) {
    const { activeType } = column;
    if (!analysisTypes.has(activeType)) continue;
    const typed = dataset.rows.map((row) => isMissing(row[index], missing) ? null : interpretNonmissing(row[index], activeType));
    if (activeType === 'number') {
      const values = Float64Array.from(typed, (value) => value ?? NaN);
      const sorted = typed.filter(Number.isFinite).sort((a, b) => a - b);
      const stats = describeNumbers(sorted);
      numeric.push({ ...column, index, values, sorted, stats });
    } else if (activeType === 'category' || activeType === 'boolean') {
      categories.push({ ...column, index, values: typed, frequency: frequency(typed) });
    } else {
      temporal.push({ ...column, index, values: typed });
    }
  }
  const pairs = [];
  for (const [i, x] of numeric.entries()) {
    for (let j = i; j < numeric.length; j++) {
      const y = numeric[j];
      const { n, r } = pearson(x.values, y.values);
      pairs.push([i, j, n, i === j && r !== null ? 1 : r]);
    }
  }
  const cohort = ({ id, observations, valid, missing, invalid }) => ({ id, observations, valid, missing, invalid });
  const summaries = {
    numeric: numeric.map((column) => ({ ...cohort(column), ...column.stats })),
    categories: categories.map((column) => ({ ...cohort(column), ...column.frequency })),
    correlations: { keys: numeric.map(({ id }) => id), pairs },
  };
  const typedColumns = new Map([...numeric, ...categories, ...temporal].map((column) => [column.id, column]));
  const quality = ({ id, missing, invalid, unvalidated }) => ({ id, missing, invalid, unvalidated });
  const chart = (candidate) => prepareChart({ ...candidate, sourceRows: dataset.sourceRows });

  return {
    recommend() {
      const recommendations = recommendCharts({ numeric, categories, temporal, profile, pairs });
      return { ...summaries, charts: recommendations.map((candidate) => chart(candidate.kind === 'quality' ? {
        ...candidate, entries: candidate.entries.map((entry) => quality(profile.columns.find(({ id }) => id === entry.id))),
      } : candidate)) };
    },
    customize(configs) {
      const charts = configs.slice(0, chartLimits.charts).map((config) => {
        const error = chartError(config, profile.columns);
        if (error) return { ...config, unavailable: error };
        const columns = config.columns.map((id) => typedColumns.get(id));
        const candidate = { kind: config.kind, columns, reason: 'User-configured chart.', bins: config.bins };
        if (config.kind === 'quality') {
          const selected = config.columns.length ? profile.columns.filter(({ id }) => id === config.columns[0]) : profile.columns;
          candidate.columns = [];
          candidate.count = profile.records;
          candidate.entries = selected.slice(0, chartLimits.categories).map(quality);
          candidate.omitted = Math.max(0, selected.length - chartLimits.categories);
        } else if (config.kind === 'histogram') candidate.count = columns[0].valid;
        else if (config.kind === 'frequency') candidate.count = columns[0].frequency.valid;
        const spec = { ...chart(candidate), id: config.id, columns: config.columns };
        return spec.count ? spec : { ...spec, unavailable: 'This chart has no eligible observations in the selected cohort.' };
      });
      return { ...summaries, charts };
    },
  };
}
