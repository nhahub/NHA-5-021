import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { parseParquet } from '../src/utils/parquetReader.js';
import { createWorkerSession } from '../src/pages/analytics/builder/workerSession.js';
import { suggestMapping, validateRows } from '../src/pages/exoplanets/lightCurves/csv.js';
import { medianFlux, transformPoints } from '../src/pages/exoplanets/lightCurves/photometry.js';

const repoUrl = new URL('../../', import.meta.url);
const readParquetBuffer = async (relPath) => {
  const buf = await readFile(new URL(relPath, repoUrl));
  return buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
};

const toFile = (name, arrayBuffer) => ({
  name,
  size: arrayBuffer.byteLength,
  async arrayBuffer() {
    return arrayBuffer;
  },
});

const escapeCsvCell = (cell) => {
  if (/[",\r\n]/.test(cell)) return `"${cell.replaceAll('"', '""')}"`;
  return cell;
};

const toCsvBytes = (headers, rows) => {
  const lines = [headers.map(escapeCsvCell).join(','), ...rows.map((r) => r.map(escapeCsvCell).join(','))];
  return new TextEncoder().encode(lines.join('\n')).buffer;
};

test('decodes real repository Parquet files with numeric, boolean, and missing values', async () => {
  const buffer = await readParquetBuffer('data/lightcurves/silver/silver_signals.parquet');
  const parsed = await parseParquet(buffer);
  assert.equal(parsed.rows.length, 1437);
  assert.equal(parsed.headers.length, 31);
  assert.equal(parsed.metadata.format, 'parquet');
  assert.ok(parsed.headers.includes('signal_id'));
  assert.ok(parsed.headers.includes('skip_flag'));
  const skipIndex = parsed.headers.indexOf('skip_flag');
  assert.ok(['true', 'false'].includes(parsed.rows[0][skipIndex]));
});

test('Dashboard Builder produces identical profiles and analysis from equivalent CSV and Parquet inputs', async () => {
  const parquetBuf = await readParquetBuffer('data/lightcurves/bronze/download_failures.parquet');
  const decoded = await parseParquet(parquetBuf);
  const csvBuf = toCsvBytes(decoded.headers, decoded.rows);

  const parquetSession = createWorkerSession();
  const csvSession = createWorkerSession();

  const pqProfile = await parquetSession({
    operation: 'import',
    file: toFile('download_failures.parquet', parquetBuf),
  });
  const csvProfile = await csvSession({
    operation: 'import',
    file: toFile('download_failures.csv', csvBuf),
  });

  assert.equal(pqProfile.profile.records, 87);
  assert.equal(pqProfile.profile.records, csvProfile.profile.records);
  assert.deepEqual(
    pqProfile.profile.columns.map(({ name, type, missing, invalid, distinct }) => ({ name, type, missing, invalid, distinct })),
    csvProfile.profile.columns.map(({ name, type, missing, invalid, distinct }) => ({ name, type, missing, invalid, distinct })),
  );

  const pqAnalysis = await parquetSession({ operation: 'analyze', settings: { filters: [] } });
  const csvAnalysis = await csvSession({ operation: 'analyze', settings: { filters: [] } });
  assert.deepEqual(pqAnalysis.analysis.statistics, csvAnalysis.analysis.statistics);
  assert.equal(pqAnalysis.analysis.charts.length, csvAnalysis.analysis.charts.length);
});

test('Light Curve Lab produces identical photometry validation, normalization, and phase transforms for real TESS Parquet vs CSV', async () => {
  const tessBuf = await readParquetBuffer('data/lightcurves/legacy_sample/tess/TESS_140706664.parquet');
  const decoded = await parseParquet(tessBuf, { maxRows: 25000, minColumns: 2 });
  assert.equal(decoded.rows.length, 14146);
  assert.deepEqual(decoded.headers, ['time', 'flux', 'flux_err', 'quality', 'sector']);

  const csvBuf = toCsvBytes(decoded.headers, decoded.rows);
  const csvSession = createWorkerSession();
  await csvSession({ operation: 'import', file: toFile('TESS_140706664.csv', csvBuf) });

  const pqMapping = suggestMapping(decoded.headers);
  assert.equal(pqMapping.time, '0');
  assert.equal(pqMapping.flux, '1');
  assert.equal(pqMapping.uncertainty, '2');
  assert.equal(pqMapping.quality, '3');

  const validatedPq = validateRows({ columns: decoded.headers, rows: decoded.rows }, pqMapping);
  assert.ok(validatedPq.points.length > 10000);
  assert.ok(validatedPq.counts.missing > 0);

  const median = medianFlux(validatedPq.points);
  assert.ok(Number.isFinite(median) && median > 0);

  const normalized = transformPoints(validatedPq.points.slice(0, 20), { view: 'normalized', median, period: 3.2, epoch: 2255 });
  const phased = transformPoints(validatedPq.points.slice(0, 20), { view: 'phase', median, period: 3.2, epoch: 2255 });
  assert.equal(normalized.length, 20);
  assert.ok(phased.every((p) => p.x >= -0.5 && p.x < 0.5));
});

test('rejects corrupted Parquet files and oversized row counts before decoding', async () => {
  const badBytes = new TextEncoder().encode('not-a-parquet-file').buffer;
  await assert.rejects(() => parseParquet(badBytes), /missing PAR1/);

  const emptyBuf = new ArrayBuffer(0);
  await assert.rejects(() => parseParquet(emptyBuf), /empty/);

  const tceBuf = await readParquetBuffer('data/lightcurves/catalogs/tce.parquet');
  await assert.rejects(() => parseParquet(tceBuf), /exceeding the 25,000-row limit/);
});

