import Papa from 'papaparse';

export const maxBytes = 3 * 1024 * 1024;
export const maxParquetBytes = 12 * 1024 * 1024;
export const maxRows = 25000;

export function numberValue(input) {
  const value = String(input ?? '').trim();
  if (!/^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(value)) return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}

export function parseCsv(text) {
  const { data, errors } = Papa.parse(text, { delimiter: ',', skipEmptyLines: 'greedy', preview: maxRows + 2 });
  if (errors.length) throw new Error('The CSV contains malformed quoting or records.');
  const [header, ...rows] = data;
  if (!header || header.length < 2 || !rows.length) throw new Error('Include a header, time and flux columns, and at least one data row.');
  if (rows.length > maxRows) throw new Error('The CSV exceeds the 25,000-row limit.');
  const columns = header.map((name) => name.trim());
  if (columns.some((name) => !name) || new Set(columns.map((name) => name.toLowerCase())).size !== columns.length) {
    throw new Error('Column headers must be nonempty and unique.');
  }
  return { columns, rows };
}

const aliases = {
  time: ['time', 'bjd', 'bkjd', 'btjd', 'time_bjd', 'bjd_tdb', 'timestamp'],
  flux: ['flux', 'flux_norm', 'flux_detrend', 'pdcsap_flux', 'sap_flux', 'relative_flux'],
  uncertainty: ['flux_err', 'flux_err_norm', 'flux_err_detrend', 'flux_error', 'uncertainty', 'pdcsap_flux_err', 'sap_flux_err'],
  quality: ['quality', 'quality_flag', 'sap_quality'],
};

export function suggestMapping(columns) {
  return Object.fromEntries(Object.entries(aliases).map(([role, names]) => {
    const matches = columns.flatMap((name, index) => names.includes(name.toLowerCase()) ? [String(index)] : []);
    return [role, matches.length === 1 ? matches[0] : ''];
  }));
}

export function validateRows({ columns, rows }, mapping) {
  const chosen = Object.values(mapping).filter((value) => value !== '');
  if (!mapping.time || !mapping.flux || new Set(chosen).size !== chosen.length ||
      chosen.some((index) => !/^\d+$/.test(index) || !columns[Number(index)])) {
    throw new Error('Choose distinct columns for time, flux, and any optional fields.');
  }
  const points = [];
  const counts = { shape: 0, missing: 0, invalid: 0, uncertainty: 0, duplicates: 0 };
  const seen = new Set();
  rows.forEach((row, index) => {
    if (row.length !== columns.length) { counts.shape++; return; }
    const timeText = row[mapping.time];
    const fluxText = row[mapping.flux];
    if (!timeText.trim() || !fluxText.trim()) { counts.missing++; return; }
    const time = numberValue(timeText);
    const flux = numberValue(fluxText);
    if (time === null || flux === null) { counts.invalid++; return; }
    const errorText = row[mapping.uncertainty]?.trim();
    const uncertainty = numberValue(errorText);
    const validError = uncertainty !== null && uncertainty >= 0;
    if (errorText && !validError) counts.uncertainty++;
    if (seen.has(time)) counts.duplicates++;
    seen.add(time);
    points.push({ sourceRecord: index + 1, time, flux, uncertainty: validError ? uncertainty : null,
      quality: row[mapping.quality] || null });
  });
  return { points, counts };
}
