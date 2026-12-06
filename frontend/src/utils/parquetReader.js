import { parquetMetadata, parquetRead, parquetSchema } from 'hyparquet';
import { compressors } from 'hyparquet-compressors';

export const parquetLimits = Object.freeze({
  maxFileBytes: 12 * 1024 * 1024,
  maxRows: 25_000,
  maxColumns: 50,
  maxCells: 500_000,
  maxFieldBytes: 8 * 1024,
});

const encoder = new TextEncoder();
const textDecoder = new TextDecoder('utf-8', { fatal: true });

export function isParquetName(name = '') {
  return /\.parquet$/i.test(String(name).trim());
}

function hasParquetMagic(bytes) {
  if (bytes.byteLength < 12) return false;
  return (
    bytes[0] === 0x50 && bytes[1] === 0x41 && bytes[2] === 0x52 && bytes[3] === 0x31 &&
    bytes[bytes.byteLength - 4] === 0x50 && bytes[bytes.byteLength - 3] === 0x41 &&
    bytes[bytes.byteLength - 2] === 0x52 && bytes[bytes.byteLength - 1] === 0x31
  );
}

function formatParquetCell(value, maxFieldBytes) {
  if (value === null || value === undefined) return '';
  if (typeof value === 'bigint') return value.toString();
  if (typeof value === 'number') return Number.isFinite(value) ? String(value) : '';
  if (typeof value === 'boolean') return value ? 'true' : 'false';
  if (value instanceof Date) return Number.isNaN(value.getTime()) ? '' : value.toISOString();
  if (value instanceof Uint8Array || value instanceof ArrayBuffer) {
    const view = value instanceof ArrayBuffer ? new Uint8Array(value) : value;
    try {
      const decoded = textDecoder.decode(view);
      if (encoder.encode(decoded).byteLength > maxFieldBytes) {
        throw new Error('A Parquet cell exceeds the 8 KiB field size limit.');
      }
      return decoded;
    } catch (error) {
      if (error instanceof Error && error.message.includes('8 KiB')) throw error;
      throw new Error('Binary byte-array Parquet columns are not supported in tabular view.', { cause: error });
    }
  }
  if (typeof value === 'object') {
    throw new Error('Nested or structured Parquet values are not supported in tabular view.');
  }
  const str = String(value);
  if (str.length > maxFieldBytes && encoder.encode(str).byteLength > maxFieldBytes) {
    throw new Error('A Parquet cell exceeds the 8 KiB field size limit.');
  }
  return str;
}

export async function parseParquet(buffer, options = {}) {
  const {
    maxFileBytes = parquetLimits.maxFileBytes,
    maxRows = parquetLimits.maxRows,
    maxColumns = parquetLimits.maxColumns,
    maxCells = parquetLimits.maxCells,
    maxFieldBytes = parquetLimits.maxFieldBytes,
    minColumns = 1,
  } = options;

  if (!(buffer instanceof ArrayBuffer) || !buffer.byteLength) {
    throw new Error('The Parquet file is empty.');
  }
  if (buffer.byteLength > maxFileBytes) {
    throw new Error(`The Parquet file exceeds ${Math.round(maxFileBytes / (1024 * 1024))} MiB.`);
  }
  const bytes = new Uint8Array(buffer);
  if (!hasParquetMagic(bytes)) {
    throw new Error('Invalid Parquet file: missing PAR1 header or footer signature.');
  }

  let metadata;
  let schema;
  try {
    metadata = parquetMetadata(buffer);
    schema = parquetSchema(metadata);
  } catch {
    throw new Error('Could not read Parquet schema metadata. The file may be corrupted or unsupported.');
  }

  const rowCount = Number(metadata.num_rows);
  if (!Number.isSafeInteger(rowCount) || rowCount <= 0) {
    throw new Error('The Parquet file contains no data rows.');
  }
  if (rowCount > maxRows) {
    throw new Error(`The Parquet file contains ${rowCount.toLocaleString('en-US')} rows, exceeding the ${maxRows.toLocaleString('en-US')}-row limit.`);
  }

  const children = schema?.children ?? [];
  if (children.length < minColumns) {
    throw new Error(`Include at least ${minColumns} column${minColumns === 1 ? '' : 's'} and one data row.`);
  }
  if (children.length > maxColumns) {
    throw new Error(`The Parquet file contains ${children.length} columns, exceeding the ${maxColumns}-column limit.`);
  }
  if (rowCount * children.length > maxCells) {
    throw new Error(`The decoded dataset (${(rowCount * children.length).toLocaleString('en-US')} cells) exceeds the ${maxCells.toLocaleString('en-US')}-cell browser limit.`);
  }

  const headers = children.map((node) => {
    if (node.children?.length || node.element?.repetition_type === 'REPEATED') {
      throw new Error(`Column "${node.element?.name ?? 'unknown'}" uses a nested, list, or map structure, which is not supported.`);
    }
    const name = String(node.element?.name ?? '').trim();
    if (!name) throw new Error('Parquet column names must be nonempty.');
    return name;
  });

  if (new Set(headers.map((h) => h.toLowerCase())).size !== headers.length) {
    throw new Error('Parquet column names must be unique (case-insensitive).');
  }

  let decodedRows;
  try {
    await parquetRead({
      file: buffer,
      compressors,
      onComplete(rows) {
        decodedRows = rows;
      },
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : '';
    throw new Error(message ? `Unable to decode Parquet row groups: ${message}` : 'Unable to decode Parquet row groups.', { cause: error });
  }

  if (!Array.isArray(decodedRows) || !decodedRows.length) {
    throw new Error('The Parquet file decoded zero data rows.');
  }

  const rows = [];
  let hasData = false;
  for (let r = 0; r < decodedRows.length; r++) {
    const rawRow = decodedRows[r];
    if (!Array.isArray(rawRow) || rawRow.length !== headers.length) {
      throw new Error(`Row ${r + 1} does not match the ${headers.length}-column Parquet schema.`);
    }
    const normalized = new Array(headers.length);
    for (let c = 0; c < headers.length; c++) {
      const cell = formatParquetCell(rawRow[c], maxFieldBytes);
      if (cell.trim()) hasData = true;
      normalized[c] = cell;
    }
    rows.push(normalized);
  }

  if (!hasData) {
    throw new Error('Include at least one nonblank data cell in the Parquet dataset.');
  }

  return {
    headers,
    rows,
    metadata: {
      format: 'parquet',
      rowCount: rows.length,
      columnCount: headers.length,
    },
  };
}
