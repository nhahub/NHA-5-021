export const typeLabels = Object.freeze({
  number: 'Numeric', boolean: 'Boolean', date: 'Date', datetime: 'Timestamp with timezone',
  category: 'Categorical', text: 'Text', identifier: 'Identifier', unknown: 'Requires review',
});

export function normalizeMissingTokens(value) {
  return [...new Set(value.split(/\r?\n/).map((token) => token.trim()).filter(Boolean))];
}

export function percentage(count, total) {
  return total ? (100 * count / total).toFixed(2) + '%' : '—';
}
