import { interpretNonmissing, isMissing } from './profiling.js';

function protect(value, numeric) {
  if (numeric && /^ *-(?:\d|\.)\S* *$/.test(value)) return value;
  let start = 0;
  let control = false;
  for (; start < value.length; start++) {
    const code = value.charCodeAt(start);
    if (code < 32 || (code >= 127 && code <= 159)) control = true;
    else if (!/\s/u.test(value[start])) break;
  }
  return control || '=+-@'.includes(value[start] ?? '\0') ? "'" + value : value;
}

function quote(value) {
  return !value || /[",\r\n]/.test(value) ? '"' + value.replaceAll('"', '""') + '"' : value;
}

export function filteredCsv(cohort, profile, tokens = [], maxBytes = 8 * 1024 * 1024) {
  if (!cohort.rows.length) throw new Error('Select at least one record to download a CSV.');
  const lines = [];
  const encoder = new TextEncoder();
  const missing = new Set(tokens);
  let bytes = 0;
  function append(fields) {
    const line = fields.map(quote).join(',') + '\r\n';
    bytes += encoder.encode(line).byteLength;
    if (bytes > maxBytes) throw new Error('The prepared CSV is too large to download.');
    lines.push(line);
  }
  append(cohort.columns.map(({ name }) => protect(name, false)));
  for (const row of cohort.rows) append(row.map((raw, index) => protect(raw, profile.columns[index].activeType === 'number' &&
    !isMissing(raw, missing) && interpretNonmissing(raw, 'number') !== null)));
  return new Blob(lines, { type: 'text/csv;charset=utf-8' });
}

export function configurationJson(columns, charts) {
  return {
    schemaVersion: 1,
    columns: columns.map(({ id, activeType }) => ({ id, activeType })),
    charts: charts.map(({ kind, columns, bins, presentation, aggregation }) => ({
      kind, columns: [...columns],
      ...(kind === 'histogram' ? { bins: bins ?? null } : {}),
      ...(kind === 'frequency' ? { presentation: presentation === 'percent' ? 'percent' : 'count' } : {}),
      ...(kind === 'grouped' ? { aggregation: ['mean', 'median', 'count'].includes(aggregation) ? aggregation : 'mean' } : {}),
    })),
  };
}

export function downloadLocal(blob, filename) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  try {
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
  } finally {
    anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}
