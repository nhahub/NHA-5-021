import { isParquetName, parquetLimits } from '../../../utils/parquetReader.js';

export const limits = Object.freeze({
  bytes: 3 * 1024 * 1024, parquetBytes: parquetLimits.maxFileBytes,
  rows: 25_000, columns: 50, cells: 500_000, fieldBytes: 8 * 1024, preview: 100,
});

export function validateCsvFile(file) {
  if (!file || !/\.csv$/i.test(file.name)) throw new Error('Choose one file with a .csv extension.');
  if (!file.size) throw new Error('The file is empty. Include a header and at least one data record.');
  if (file.size > limits.bytes) throw new Error('The file exceeds 3 MiB. Reduce its size and try again.');
}

export function validateDatasetFile(file) {
  if (!file) throw new Error('Choose one CSV or Parquet file.');
  if (isParquetName(file.name)) {
    if (!file.size) throw new Error('The file is empty. Include a valid Parquet dataset.');
    if (file.size > limits.parquetBytes) throw new Error('The Parquet file exceeds 12 MiB. Reduce its size and try again.');
    return 'parquet';
  }
  if (/\.csv$/i.test(file.name)) {
    validateCsvFile(file);
    return 'csv';
  }
  throw new Error('Choose one file with a .csv or .parquet extension.');
}

export function decodeCsv(bytes) {
  if (bytes.byteLength > limits.bytes) throw new Error('The file exceeds 3 MiB.');
  try {
    return new TextDecoder('utf-8', { fatal: true }).decode(bytes);
  } catch {
    throw new Error('The file contains invalid UTF-8. Save it as UTF-8 CSV and try again.');
  }
}

const encoder = new TextEncoder();
const nonAscii = /[\u0080-\uFFFF]/;

export function parseCsv(text) {
  const rows = [];
  let headers;
  let offset = 0;
  let record = 0;
  let hasData = false;

  function separator() {
    if (text[offset] === '\r') {
      if (text[offset + 1] !== '\n') throw new Error('Record ' + record + ' has a bare carriage return. Use LF or CRLF.');
      offset++;
    }
    offset++;
  }

  function readField(column) {
    const position = 'Record ' + record + ', column ' + column;
    const start = offset;
    let value;
    if (text[offset] === '"') {
      offset++;
      const valueStart = offset;
      for (;;) {
        const close = text.indexOf('"', offset);
        if (close === -1) throw new Error(position + ' has an unclosed quoted field.');
        offset = close + 1;
        if (text[offset] !== '"') {
          value = text.slice(valueStart, close).replaceAll('""', '"');
          break;
        }
        offset++;
      }
      if (offset < text.length && !',\r\n'.includes(text[offset])) {
        throw new Error(position + ' has unexpected text after a closing quote.');
      }
    } else {
      while (offset < text.length && !',\r\n'.includes(text[offset])) {
        if (text[offset] === '"') throw new Error(position + ' has an unexpected quote. Quote the whole field.');
        offset++;
      }
      value = text.slice(start, offset);
    }
    if (value.length > limits.fieldBytes || (nonAscii.test(value) && encoder.encode(value).byteLength > limits.fieldBytes)) {
      throw new Error(position + ' exceeds the 8 KiB field limit.');
    }
    return value;
  }

  while (offset < text.length) {
    record++;
    if (text[offset] === '\r' || text[offset] === '\n') {
      separator();
      continue;
    }

    const fields = [];
    for (;;) {
      if (fields.length === limits.columns) throw new Error('Record ' + record + ' exceeds the 50-column limit.');
      fields.push(readField(fields.length + 1));
      if (text[offset] !== ',') break;
      offset++;
    }
    if (offset < text.length) separator();

    if (!headers) {
      const blank = fields.findIndex((value) => !value.trim());
      if (blank !== -1) throw new Error('Header column ' + (blank + 1) + ' is blank. Give it a name.');
      headers = fields;
      continue;
    }
    if (fields.length !== headers.length) {
      throw new Error('Record ' + record + ' has ' + fields.length + ' fields. Expected ' + headers.length + '.');
    }
    if (rows.length === limits.rows) throw new Error('The file exceeds 25,000 data rows.');
    if ((rows.length + 1) * headers.length > limits.cells) throw new Error('The file exceeds 500,000 data cells.');
    hasData ||= fields.some((value) => value.trim().length > 0);
    rows.push(fields);
  }

  if (!headers || !hasData) throw new Error('Include a header and a data record with at least one nonblank field.');
  const counts = new Map();
  for (const name of headers) counts.set(name, (counts.get(name) ?? 0) + 1);
  return {
    columns: headers.map((name, index) => ({ id: 'column-' + (index + 1), name, repeated: counts.get(name) > 1 })),
    rows,
  };
}
