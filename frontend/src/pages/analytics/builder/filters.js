import { interpretNonmissing, isMissing } from './profiling.js';
import { temporalValue } from './chartPreparation.js';
import { limits } from './csv.js';

export const filterKinds = {
  number: ['range', 'quality'], date: ['range', 'quality'], datetime: ['range', 'quality'],
  category: ['values', 'quality'], boolean: ['values', 'quality'],
};
export const comparisonKinds = (type) => filterKinds[type] ?? ['quality'];
export function newCondition(id, column) {
  return { id, column: column.id, kind: comparisonKinds(column.activeType)[0], min: '', max: '', values: [], status: 'missing' };
}
export const qualityStates = (type) => type === 'unknown' ? ['missing', 'unvalidated'] :
  ['number', 'boolean', 'date', 'datetime'].includes(type) ? ['missing', 'valid', 'invalid'] : ['missing', 'valid'];

export function classifyCell(raw, type, tokens) {
  if (isMissing(raw, tokens)) return { status: 'missing', value: null };
  if (type === 'unknown') return { status: 'unvalidated', value: null };
  const value = interpretNonmissing(raw, type);
  return { status: value === null ? 'invalid' : 'valid', value };
}

const compareTime = (a, b) => a.epoch - b.epoch || a.nanos - b.nanos;

export function compileFilters(columns, filters, tokens = []) {
  const missing = new Set(tokens);
  return filters.map((filter, ordinal) => {
    const index = columns.findIndex(({ id }) => id === filter.column);
    const type = columns[index]?.activeType;
    const error = (message) => { throw new Error('Filter ' + (ordinal + 1) + '. ' + message); };
    if (!type || !comparisonKinds(type).includes(filter.kind)) error('Choose a condition compatible with the current column type.');
    if (filter.kind === 'quality') {
      if (!qualityStates(type).includes(filter.status)) error('Choose an available quality status.');
      return (row) => classifyCell(row[index], type, missing).status === filter.status;
    }
    if (filter.kind === 'values') {
      const options = new Set(filter.values);
      if (!options.size || (type === 'boolean' && [...options].some((value) => typeof value !== 'boolean')) ||
        (type === 'category' && [...options].some((value) => typeof value !== 'string' || isMissing(value, missing)))) {
        error('Select one or more values compatible with the current missing policy.');
      }
      return (row) => {
        const cell = classifyCell(row[index], type, missing);
        return cell.status === 'valid' && options.has(cell.value);
      };
    }
    const compare = type === 'number' ? (a, b) => a - b : compareTime;
    function boundary(raw) {
      if (!raw?.trim()) return null;
      const value = interpretNonmissing(raw, type);
      if (value === null) error('Enter a valid ' + (type === 'number' ? 'finite number' : type === 'date' ? 'ISO date' : 'ISO timestamp with timezone') + '.');
      return type === 'number' ? value : temporalValue(value);
    }
    const min = boundary(filter.min), max = boundary(filter.max);
    if (min === null && max === null) error('Enter at least one bound.');
    if (min !== null && max !== null && compare(min, max) > 0) error('The minimum must be at or below the maximum.');
    return (row) => {
      if (isMissing(row[index], missing)) return false;
      const value = interpretNonmissing(row[index], type);
      if (value === null) return false;
      const ordered = type === 'number' ? value : temporalValue(value);
      return (min === null || compare(ordered, min) >= 0) && (max === null || compare(ordered, max) <= 0);
    };
  });
}

export function selectCohort(dataset, profile, filters, tokens) {
  const predicates = compileFilters(profile.columns, filters, tokens);
  if (!predicates.length) return dataset;
  const rows = [], sourceRows = [];
  dataset.rows.forEach((row, index) => {
    if (predicates.every((predicate) => predicate(row))) {
      rows.push(row);
      sourceRows.push(index + 1);
    }
  });
  return { ...dataset, rows, sourceRows };
}

export function categoryOptions(dataset, profile, tokens, { column, search = '', page = 0 }) {
  const index = profile.columns.findIndex(({ id }) => id === column);
  if (profile.columns[index]?.activeType !== 'category') throw new Error('Choose a categorical column.');
  const missing = new Set(tokens);
  const term = search.toLowerCase();
  const values = new Set();
  for (const row of dataset.rows) {
    const value = row[index];
    if (!isMissing(value, missing) && value.toLowerCase().includes(term)) values.add(value);
  }
  const ordered = [...values].sort();
  const pages = Math.max(1, Math.ceil(ordered.length / 20));
  const shown = Math.max(0, Math.min(page, pages - 1));
  return { values: ordered.slice(shown * 20, (shown + 1) * 20), page: shown, pages, total: ordered.length };
}

export function profileCohort(cohort, sourceProfile, tokens) {
  const missingTokens = new Set(tokens);
  const preview = cohort.rows.slice(0, limits.preview).map((values, index) => ({ values, row: cohort.sourceRows[index], statuses: [] }));
  const columns = sourceProfile.columns.map((column, index) => {
    const counts = { missing: 0, invalid: 0, valid: 0, unvalidated: 0 };
    const distinct = new Set();
    cohort.rows.forEach((row, i) => {
      const raw = row[index];
      const { status } = classifyCell(raw, column.activeType, missingTokens);
      counts[status]++;
      if (status !== 'missing') distinct.add(raw);
      if (i < preview.length) preview[i].statuses.push(status);
    });
    return { ...column, ...counts, observations: cohort.rows.length, distinct: distinct.size, review: column.activeType === 'unknown' || counts.invalid > 0 };
  });
  const totals = ['missing', 'invalid', 'unvalidated'].map((key) => [key, columns.reduce((sum, column) => sum + column[key], 0)]);
  return { records: cohort.rows.length, cells: cohort.rows.length * columns.length, columns, preview,
    ...Object.fromEntries(totals), duplicates: cohort.rows.length - new Set(cohort.rows.map((row) => JSON.stringify(row))).size,
    review: columns.filter(({ review }) => review).length };
}
