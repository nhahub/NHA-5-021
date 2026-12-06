import assert from 'node:assert/strict';
import test from 'node:test';
import { decodeCsv, limits, parseCsv, validateCsvFile } from '../src/pages/analytics/builder/csv.js';
import { interpretNonmissing, prepareDataset, profileDataset } from '../src/pages/analytics/builder/profiling.js';
import { normalizeMissingTokens, percentage } from '../src/pages/analytics/builder/schema.js';
import { createWorkerController } from '../src/pages/analytics/builder/workerController.js';
import { createWorkerSession } from '../src/pages/analytics/builder/workerSession.js';

const file = (parts, name = 'sample.csv') => new File(parts, name);
const profile = (text, settings) => profileDataset(prepareDataset(parseCsv(text)), settings);

test('decodes UTF-8 BOM and preserves ordinary, escaped, and multiline original values', async () => {
  const input = file(['\uFEFFhead,head, Notes \r\n0012,"x,y","said ""yes""\r\nagain"\r\n\n0456,"", last \n']);
  const dataset = parseCsv(decodeCsv(await input.arrayBuffer()));
  assert.deepEqual(dataset.columns, [
    { id: 'column-1', name: 'head', repeated: true },
    { id: 'column-2', name: 'head', repeated: true },
    { id: 'column-3', name: ' Notes ', repeated: false },
  ]);
  assert.deepEqual(dataset.rows, [['0012', 'x,y', 'said "yes"\r\nagain'], ['0456', '', ' last ']]);
  assert.deepEqual(parseCsv('h\n""""').rows, [['"']]);
  assert.throws(() => decodeCsv(Uint8Array.of(0xc3, 0x28)), /invalid UTF-8/);
});

test('keeps explicit blank records and rejects missing data and structural errors with locations', () => {
  assert.deepEqual(parseCsv('h,k\r\n,\r\n\r\n"",""\n1, \r\n').rows, [['', ''], ['', ''], ['1', ' ']]);
  assert.deepEqual(parseCsv('h\n\n""\ntext').rows, [[''], ['text']]);
  for (const input of ['', '\n\n', 'a,b\n', 'a,b\n, \n']) assert.throws(() => parseCsv(input), /nonblank field/);
  assert.throws(() => parseCsv('a," "\n1,2'), /Header column 2 is blank/);
  assert.throws(() => parseCsv('a,b\n1'), /Record 2 has 1 fields. Expected 2/);
  assert.throws(() => parseCsv('a,b\n1,2,3'), /Record 2 has 3 fields. Expected 2/);
  assert.throws(() => parseCsv('a,b\n1,"bad'), /Record 2, column 2.*unclosed/);
  assert.throws(() => parseCsv('a,b\n1,b"ad'), /Record 2, column 2.*unexpected quote/);
  assert.throws(() => parseCsv('a,b\n1,"x"y'), /Record 2, column 2.*after a closing quote/);
  assert.throws(() => parseCsv('a\r1'), /bare carriage return/);
});

test('allows exactly 3 MiB and refuses larger inputs, empty files, or incorrect extensions', () => {
  const bytes = new Uint8Array(limits.bytes).fill(65);
  assert.doesNotThrow(() => validateCsvFile(file([bytes], 'x.CSV')));
  assert.equal(decodeCsv(bytes).length, limits.bytes);
  assert.throws(() => validateCsvFile(file([bytes, 'x'])), /3 MiB/);
  assert.throws(() => decodeCsv(new Uint8Array(limits.bytes + 1)), /3 MiB/);
  assert.throws(() => validateCsvFile(file([])), /empty/);
  assert.throws(() => validateCsvFile(file(['a'], 'x.tsv')), /\.csv extension/);
});

test('enforces row, column, cell, and UTF-8 field bounds without truncation', () => {
  assert.equal(parseCsv('a\n' + '1\n'.repeat(25_000)).rows.length, 25_000);
  assert.throws(() => parseCsv('a\n' + '1\n'.repeat(25_001)), /25,000/);
  const header = Array.from({ length: 50 }, (_, index) => 'c' + index).join(',');
  const data = Array(50).fill('1').join(',') + '\n';
  const exact = parseCsv(header + '\n' + data.repeat(10_000));
  assert.equal(exact.rows.length * exact.columns.length, 500_000);
  assert.throws(() => parseCsv(header + '\n' + data.repeat(10_001)), /500,000/);
  assert.throws(() => parseCsv(header + ',too many\n' + data), /50-column/);
  assert.equal(parseCsv('a\n' + 'é'.repeat(4096)).rows[0][0].length, 4096);
  assert.equal(parseCsv('a\n"' + '""'.repeat(8192) + '"').rows[0][0].length, 8192);
  assert.throws(() => parseCsv('a\n' + 'é'.repeat(4097)), /8 KiB/);
  assert.throws(() => parseCsv('a\n' + 'a'.repeat(8193)), /8 KiB/);
});

test('infers numeric, boolean, date, zoned timestamp, identifiers, categorical, text, and review', () => {
  const result = profile('n,bool,date,zoned,sample_id,padded,unsafe,group,text,mixed,local,regional,cross,empty\n' +
    '0,TRUE,2024-02-29,2024-02-29T23:59Z,12,0012,9007199254740993,A,"multi\nline",1,2024-01-01T12:00,01/02/2024,2024-01-01,\n' +
    '-2.5e2,false,2025-12-31,2025-12-31T23:59:59.25+02:00,18,0000,9007199254740991,B,another,<img src=x>,2024-01-03T12:00,02/03/2024,2024-01-01T01:00Z, ');
  assert.deepEqual(result.columns.map((column) => column.inferredType),
    ['number', 'boolean', 'date', 'datetime', 'identifier', 'identifier', 'identifier', 'category', 'text',
      'unknown', 'unknown', 'unknown', 'unknown', 'unknown']);
  assert.deepEqual(result.preview[1].values.slice(0, 10), [
    '-2.5e2', 'false', '2025-12-31', '2025-12-31T23:59:59.25+02:00', '18', '0000',
    '9007199254740991', 'B', 'another', '<img src=x>',
  ]);
  assert.equal(result.review, 5);
});

test('typed parsing prevents unsafe or nonfinite numbers and ambiguous calendar values', () => {
  for (const value of ['NaN', 'Infinity', '1e500', '1e-999', '9007199254740993', '0xff', '2 ppm']) {
    assert.equal(interpretNonmissing(value, 'number'), null, value);
  }
  assert.equal(interpretNonmissing('9007199254740991', 'number'), 9007199254740991);
  assert.equal(interpretNonmissing('0012', 'number'), 12);
  assert.equal(interpretNonmissing('-1.2e-3', 'number'), -0.0012);
  assert.equal(interpretNonmissing('0', 'number'), 0);
  assert.equal(interpretNonmissing(' FALSE ', 'boolean'), false);
  assert.equal(interpretNonmissing('1', 'boolean'), null);
  for (const value of ['1900-02-29', '2024-04-31', '2024-00-01', '0000-01-01', '2/3/2024', '2024-01-01T23:10Z']) {
    assert.equal(interpretNonmissing(value, 'date'), null, value);
  }
  assert.equal(interpretNonmissing('2000-02-29', 'date'), '2000-02-29');
  for (const value of ['2024-01-01T12:03', '2024-01-01T24:00Z', '2024-01-01T23:59-00:00', '2024-01-01T21:00+14:01']) {
    assert.equal(interpretNonmissing(value, 'datetime'), null, value);
  }
  assert.equal(interpretNonmissing('2024-01-01T12:03-05:30', 'datetime'), '2024-01-01T12:03-05:30');
});

test('reprofiles manual overrides and literal missing tokens without changing original values or duplicates', () => {
  const dataset = prepareDataset(parseCsv('sample_id,value,good\n001,0,true\n002,NA,false\n002,NA,false\n003,  ,true\n004,no,false'));
  const normal = profileDataset(dataset);
  assert.deepEqual([normal.records, normal.cells, normal.missing, normal.invalid, normal.duplicates, normal.review], [5, 15, 1, 0, 1, 1]);
  const overrides = { 'column-2': 'number' };
  const overridden = profileDataset(dataset, { overrides });
  assert.equal(overridden.invalid, 3);
  assert.deepEqual(overridden.preview.map(({ statuses }) => statuses[1]), ['valid', 'invalid', 'invalid', 'missing', 'invalid']);
  const tokens = normalizeMissingTokens(' NA \r\nNA\n N/A\n\n');
  assert.deepEqual(tokens, ['NA', 'N/A']);
  const adjusted = profileDataset(dataset, { overrides, tokens });
  assert.deepEqual([adjusted.missing, adjusted.invalid, adjusted.duplicates], [3, 1, 1]);
  assert.equal(percentage(adjusted.cells - adjusted.missing, adjusted.cells), '80.00%');
  assert.equal(percentage(0, 0), '—');
  assert.deepEqual(adjusted.columns.map(({ missing, invalid, valid, distinct }) => [missing, invalid, valid, distinct]), [
    [0, 0, 5, 4], [3, 1, 1, 2], [0, 0, 5, 2],
  ]);
  assert.deepEqual(adjusted.preview.map(({ values }) => values), dataset.rows);
  assert.deepEqual(profileDataset(dataset), normal);
  assert.equal(profile('x\nNA\nna\nN/A\nnull\nNone\nNaN', { tokens: ['NA'] }).missing, 1);
});

test('uses every row for inference and preserves exact positional duplicates without delimiter collisions', () => {
  const result = profile('a,b\n' + '0,1\n'.repeat(100) + 'text,2\n');
  assert.equal(result.records, 101);
  assert.equal(result.preview.length, 100);
  assert.equal(result.columns[0].inferredType, 'unknown');
  assert.equal(result.columns[0].distinct, 2);
  assert.equal(result.duplicates, 99);
  const exact = profile('x,y\n"a,b",c\na,"b,c"\n"a,b",c\n" a,b",c');
  assert.equal(exact.duplicates, 1);
});

test('worker session retains authoritative data and only exposes a bounded preview and profile', async () => {
  const run = createWorkerSession();
  await assert.rejects(() => run({ operation: 'profile' }), /Choose a CSV/);
  const result = await run({ operation: 'import', file: file(['v\n' + '1\n'.repeat(105) + 'NA']) });
  assert.equal(result.profile.records, 106);
  assert.equal(result.profile.preview.length, 100);
  assert.equal(result.profile.rows, undefined);
  const profile = await run({ operation: 'profile', settings: { tokens: ['NA'] } });
  assert.equal(profile.profile.columns[0].inferredType, 'number');
  assert.equal(profile.profile.missing, 1);
});

function controllerFixture() {
  const workers = [], updates = [];
  const controller = createWorkerController(() => {
    const worker = { requests: [], postMessage(message) { this.requests.push(message); },
      terminate() { this.terminated = true; } };
    workers.push(worker);
    return worker;
  }, (value) => updates.push(value));
  const respond = (worker, index, result = {}) => worker.onmessage({ data: { id: worker.requests[index].id, result } });
  return { workers, updates, controller, respond };
}

test('worker controller suppresses late results after replacement, cancellation, and disposal', () => {
  const { workers, updates, controller, respond } = controllerFixture();
  controller.importFile(file(['x\n1']));
  controller.importFile(file(['x\n2']));
  assert.equal(workers[0].terminated, true);
  respond(workers[0], 0);
  assert.equal(updates.at(-1).phase, 'working');
  controller.reset();
  respond(workers[1], 0);
  assert.equal(workers[1].terminated, true);
  assert.equal(updates.at(-1).phase, 'idle');
  controller.importFile(file(['x\n3']));
  const size = updates.length;
  controller.dispose();
  respond(workers[2], 0);
  assert.equal(workers[2].terminated, true);
  assert.equal(updates.length, size);
});

test('worker controller coalesces edits and publishes only the newest request', () => {
  const { workers, updates, controller, respond } = controllerFixture();
  controller.importFile(file(['x\n1']));
  const [worker] = workers;
  respond(worker, 0);
  controller.reprofile({ tokens: ['A'] });
  controller.reprofile({ tokens: ['B'] });
  controller.reprofile({ tokens: ['C'] });
  respond(worker, 1);
  assert.equal(updates.at(-1).phase, 'working');
  assert.deepEqual(worker.requests[2].settings, { tokens: ['C'] });
  respond(worker, 1);
  assert.equal(updates.at(-1).phase, 'working');
  respond(worker, 2, { profile: 'latest' });
  assert.equal(updates.at(-1).profile, 'latest');
});
