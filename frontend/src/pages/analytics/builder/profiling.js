import { limits } from './csv.js';
import { typeLabels } from './schema.js';

const numericToken = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i;
const integerToken = /^[+-]?\d+$/;
const paddedInteger = /^[+-]?0\d+$/;
const calendar = /^(\d{4})-(\d{2})-(\d{2})/;
const timestamp = /^\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d{1,9})?)?(Z|[+-](?:0\d|1[0-4]):[0-5]\d)$/;
const dateLike = /^\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}(?:$|[T\s])/;
const identifierHeader = /(?:^|[^a-z0-9])(?:id|identifier|uuid|guid|sku)(?:$|[^a-z0-9])/i;

function numericValue(value) {
  if (!numericToken.test(value)) return null;
  const number = Number(value);
  if (!Number.isFinite(number) || (Number.isInteger(number) && !Number.isSafeInteger(number))) return null;
  if (number === 0 && /[1-9]/.test(value.split(/[eE]/)[0])) return null;
  return number;
}

function validCalendar(value) {
  const match = calendar.exec(value);
  if (!match) return false;
  const [, year, month, day] = match.map(Number);
  const leapYear = year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
  const days = [31, leapYear ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  return year >= 1 && day >= 1 && day <= days[month - 1];
}

export function interpretNonmissing(raw, type) {
  const value = raw.trim();
  switch (type) {
    case 'number': return numericValue(value);
    case 'boolean': return /^true$/i.test(value) ? true : /^false$/i.test(value) ? false : null;
    case 'date': return value.length === 10 && validCalendar(value) ? value : null;
    case 'datetime': {
      const zone = timestamp.exec(value)?.[1];
      return zone && zone !== '-00:00' && !/^[+-]14:(?!00$)/.test(zone) && validCalendar(value) ? value : null;
    }
    default: return raw;
  }
}

export function isMissing(raw, tokens) {
  const trimmed = raw.trim();
  return !trimmed || tokens.has(trimmed);
}

function inspectColumn(dataset, column, index, tokens, override, preview) {
  const kinds = new Map();
  const detected = { number: 0, boolean: 0, date: 0, datetime: 0, numericLike: 0, integers: 0, padded: 0,
    unsafe: 0, dateLike: 0, compact: 0, short: 0 };
  const features = Object.keys(detected);
  let missing = 0, invalid = 0, unvalidated = 0;
  for (const row of dataset.rows) {
    const raw = row[index];
    if (isMissing(raw, tokens)) {
      missing++;
      continue;
    }
    if (kinds.has(raw)) continue;
    const value = raw.trim();
    const number = numericValue(value);
    const traits = {
      number: number !== null, boolean: interpretNonmissing(raw, 'boolean') !== null,
      date: interpretNonmissing(raw, 'date') !== null, datetime: interpretNonmissing(raw, 'datetime') !== null,
      numericLike: numericToken.test(value), integers: integerToken.test(value),
      padded: paddedInteger.test(value),
      unsafe: integerToken.test(value) && !Number.isSafeInteger(Number(value)),
      dateLike: dateLike.test(value), compact: value.length <= 128 && /^[\p{L}\p{N}_.:+/-]+$/u.test(value),
      short: value.length <= 80 && !/[\r\n]/.test(value),
    };
    kinds.set(raw, traits);
    for (const key of features) detected[key] += Number(traits[key]);
  }

  const inferred = inferType(column.name, detected, kinds.size, dataset.rows.length - missing);
  const activeType = Object.hasOwn(typeLabels, override) ? override : inferred.type;
  for (const [rowIndex, row] of dataset.rows.entries()) {
    const traits = kinds.get(row[index]);
    const status = !traits ? 'missing' : activeType === 'unknown' ? 'unvalidated' :
      traits[activeType] === false ? 'invalid' : 'valid';
    if (status === 'invalid') invalid++;
    if (status === 'unvalidated') unvalidated++;
    if (rowIndex < preview.length) preview[rowIndex].statuses.push(status);
  }
  return {
    ...column, inferredType: inferred.type, activeType, reason: inferred.reason, overridden: activeType !== inferred.type,
    observations: dataset.rows.length, missing, invalid, unvalidated, valid: dataset.rows.length - missing - invalid - unvalidated,
    distinct: kinds.size, review: activeType === 'unknown' || invalid > 0,
  };
}

function inferType(name, counts, distinct, nonmissing) {
  const result = (type, reason) => ({ type, reason });
  if (!nonmissing) return result('unknown', 'All values are missing under the current policy.');
  const header = name.replace(/([a-z0-9])([A-Z])/g, '$1 $2');
  if (counts.compact === distinct && identifierHeader.test(header)) {
    return result('identifier', 'The header suggests identifiers and the values have a compact token form.');
  }
  if (counts.integers === distinct && (counts.padded || counts.unsafe)) {
    return result('identifier', 'Integer-like values include leading zeros or exceed the safe integer range.');
  }
  if (counts.boolean === distinct) return result('boolean', 'Every nonmissing value is true or false.');
  if (counts.date === distinct) return result('date', 'Every nonmissing value is an ISO calendar date.');
  if (counts.datetime === distinct) return result('datetime', 'Every nonmissing value is an ISO timestamp with an explicit timezone.');
  if (counts.number === distinct && !counts.padded) return result('number', 'Every nonmissing value is a supported finite number.');
  if (counts.dateLike || counts.numericLike || counts.boolean) {
    return result('unknown', 'Values mix types or include unsupported numbers, invalid dates, or ambiguous timestamps.');
  }
  if (counts.short === distinct && distinct <= 20 && distinct <= Math.max(4, nonmissing / 2)) {
    return result('category', 'Few distinct short values relative to the number of records.');
  }
  return result('text', 'Values are longer or have too many distinct spellings for automatic categorization.');
}

export function prepareDataset(dataset) {
  const distinctRows = new Set(dataset.rows.map((row) => JSON.stringify(row)));
  return { ...dataset, duplicates: dataset.rows.length - distinctRows.size };
}

export function profileDataset(dataset, { overrides = {}, tokens = [] } = {}) {
  const missingTokens = new Set(tokens);
  const preview = dataset.rows.slice(0, limits.preview).map((values) => ({ values, statuses: [] }));
  const columns = dataset.columns.map((column, index) => inspectColumn(dataset, column, index, missingTokens, overrides[column.id], preview));
  return {
    records: dataset.rows.length, cells: dataset.rows.length * columns.length,
    missing: columns.reduce((total, column) => total + column.missing, 0),
    invalid: columns.reduce((total, column) => total + column.invalid, 0),
    unvalidated: columns.reduce((total, column) => total + column.unvalidated, 0),
    review: columns.filter((column) => column.review).length,
    duplicates: dataset.duplicates, columns, preview,
  };
}

