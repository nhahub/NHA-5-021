import assert from 'node:assert/strict';
import test from 'node:test';
import { parseCsv } from '../src/pages/analytics/builder/csv.js';
import { prepareDataset, profileDataset } from '../src/pages/analytics/builder/profiling.js';
import { categoryOptions, profileCohort, selectCohort } from '../src/pages/analytics/builder/filters.js';
import { addChart, availableFamilies, chartError, computationKey, defaultChart, moveChart, recommendedConfigs, removeChart } from '../src/pages/analytics/builder/chartConfig.js';
import { chartModel } from '../src/pages/analytics/builder/chartPresentation.js';
import { configurationJson, filteredCsv } from '../src/pages/analytics/builder/exports.js';
import { prepareAnalysis } from '../src/pages/analytics/builder/analysis.js';
import { createWorkerController } from '../src/pages/analytics/builder/workerController.js';
import { createWorkerSession } from '../src/pages/analytics/builder/workerSession.js';

const fixture = 'x,y,group,flag,day,instant,mixed\n-2,-4,Other,true,2024-01-01,2024-01-01T00:00Z,1\n' +
  '0,0,A,false,2024-01-02,2024-01-02T00:00Z,oops\n2,4,Other,TRUE,2024-01-03,2024-01-03T00:00:00.000000001Z,3\n' +
  '2,4,Other,TRUE,2024-01-03,2024-01-03T00:00:00.000000001Z,3\n4,8,B,false,2024-01-04,2024-01-04T00:00Z,4\n' +
  'NA,10,Other,true,2024-01-05,2024-01-05T00:00Z,5\nbad,12,A,true,2024-01-06,2024-01-06T00:00Z,6';
const settings = { tokens: ['NA'], overrides: { 'column-1': 'number' } };
const data = prepareDataset(parseCsv(fixture));
const source = profileDataset(data, settings);
const range = (column, min = '', max = '') => ({ kind: 'range', column: 'column-' + column, min, max });
const values = (column, values) => ({ kind: 'values', column: 'column-' + column, values });
const quality = (column, status) => ({ kind: 'quality', column: 'column-' + column, status });
const select = (...filters) => selectCohort(data, source, filters, settings.tokens);

test('numeric ranges are inclusive, allow one side, and reject malformed, unsafe or reversed bounds', () => {
  assert.deepEqual(select(range(1, '0', '2')).sourceRows, [2, 3, 4]);
  assert.deepEqual(select(range(1, '', '0')).sourceRows, [1, 2]);
  assert.deepEqual(select(range(1, '2')).sourceRows, [3, 4, 5]);
  for (const min of ['Infinity', '2 ticks', '9007199254740993']) assert.throws(() => select(range(1, min)), /finite number/);
  assert.throws(() => select(range(1, '2', '1')), /minimum must be/);
  assert.throws(() => select(range(1)), /at least one bound/);
  assert.deepEqual(select(), data);
});

test('category and Boolean choices use OR internally and combine conditions with AND', () => {
  assert.deepEqual(select(values(3, ['Other', 'A']), range(1, '0')).sourceRows, [2, 3, 4]);
  assert.deepEqual(select(values(3, ['Other'])).sourceRows, [1, 3, 4, 6]);
  assert.deepEqual(select(values(3, ['other'])).sourceRows, []);
  assert.deepEqual(select(values(4, [true])).sourceRows, [1, 3, 4, 6, 7]);
  assert.deepEqual(select(values(4, [true, false])).sourceRows, [1, 2, 3, 4, 5, 6, 7]);
  assert.throws(() => select(values(4, ['true'])), /compatible/);
});

test('temporal bounds obey dates, explicit offsets, and submillisecond order', () => {
  assert.deepEqual(select(range(5, '2024-01-02', '2024-01-03')).sourceRows, [2, 3, 4]);
  assert.deepEqual(select(range(6, '2024-01-02T19:00:00.000000001-05:00', '2024-01-03T00:00:00.000000001Z')).sourceRows, [3, 4]);
  assert.deepEqual(select(range(6, '', '2024-01-03T00:00Z')).sourceRows, [1, 2]);
  assert.throws(() => select(range(5, '1/2/2024')), /ISO date/);
  assert.throws(() => select(range(6, '2024-01-03T00:00')), /with timezone/);
});

test('quality conditions distinguish missing, invalid, compatible, and unvalidated', () => {
  assert.deepEqual(select(quality(1, 'missing')).sourceRows, [6]);
  assert.deepEqual(select(quality(1, 'invalid')).sourceRows, [7]);
  assert.deepEqual(select(quality(1, 'valid')).sourceRows, [1, 2, 3, 4, 5]);
  assert.deepEqual(select(quality(7, 'unvalidated')).sourceRows, [1, 2, 3, 4, 5, 6, 7]);
  assert.throws(() => select(quality(7, 'valid')), /available quality status/);
});

test('category search and paging expose actual high-cardinality values beyond the chart cap', () => {
  const labels = Array.from({ length: 60 }, (_, i) => 'name-' + String(i).padStart(2, '0'));
  const set = prepareDataset(parseCsv('category\nOther\n' + labels.join('\n')));
  const profile = profileDataset(set, { overrides: { 'column-1': 'category' } });
  const query = { column: 'column-1', page: 3 };
  assert.deepEqual(categoryOptions(set, profile, [], query), { values: ['name-59'], total: 61, page: 3, pages: 4 });
  assert.deepEqual(categoryOptions(set, profile, [], { ...query, search: 'OTHER' }).values, ['Other']);
  assert.deepEqual(categoryOptions(set, profile, ['Other'], { ...query, search: 'OTHER' }).values, []);
});

test('filtered summaries retain source schema, paired row IDs and duplicate observations', () => {
  const cohort = select(range(1, '0', '2'));
  const profile = profileCohort(cohort, source, settings.tokens);
  const result = prepareAnalysis(cohort, profile, settings.tokens).recommend();
  assert.equal(profile.cells, 21);
  assert.equal(profile.duplicates, 1);
  assert.deepEqual(profile.preview.map(({ row }) => row), [2, 3, 4]);
  assert.deepEqual([result.numeric[0].min, result.numeric[0].max, result.numeric[0].median], [0, 2, 2]);
  assert.ok(Math.abs(result.numeric[0].mean - 4 / 3) < 1e-10);
  assert.deepEqual(result.correlations.pairs[1].slice(0, 3), [0, 1, 3]);
  assert.ok(Math.abs(result.correlations.pairs[1][3] - 1) < 1e-10);
  assert.deepEqual(result.categories[0].entries.map(({ label, count }) => [label, count]), [['Other', 2], ['A', 1]]);
  assert.equal(result.charts.find(({ kind }) => kind === 'histogram').bins.reduce((n, bin) => n + bin.count, 0), 3);
  assert.deepEqual(result.charts.find(({ kind }) => kind === 'scatter').points.map(({ row }) => row), [2, 3, 4]);
  assert.equal(data.rows.length, 7);
  assert.equal(source.records, 7);
});

test('chart eligibility, ordering, stable identity, restore, and both filtered chart states', () => {
  const columns = source.columns;
  let config = { ...defaultChart('histogram', columns), bins: 2, id: 'measurement', title: 'Secret title' };
  assert.equal(chartError(config, columns), null);
  assert.match(chartError({ ...config, columns: ['column-7'] }, columns), /compatible/);
  assert.match(chartError({ ...config, bins: 31 }, columns), /bin count/);
  assert.match(chartError({ ...defaultChart('scatter', columns), columns: ['column-1', 'column-1'] }, columns), /distinct/);
  assert.deepEqual(availableFamilies([{ activeType: 'unknown', id: 'column-1' }]), ['quality']);
  assert.equal(computationKey(config), computationKey({ ...config, title: 'Different title' }));
  assert.notEqual(computationKey(config), computationKey({ ...config, bins: 3 }));
  let charts = [{ ...config, id: 'other' }, config];
  assert.equal(moveChart(charts, 1, -1)[0].id, 'measurement');
  assert.equal(removeChart(charts, 'other').length, 1);
  for (let i = 0; i < 9; i++) charts = addChart(charts, { ...config, id: String(i) });
  assert.equal(charts.length, 6);
  const cohort = select(range(1, '0', '2'));
  const plan = prepareAnalysis(cohort, profileCohort(cohort, source, settings.tokens), settings.tokens);
  const [custom] = plan.customize([config]).charts;
  assert.equal(custom.id, 'measurement');
  assert.deepEqual(custom.bins.map(({ count }) => count), [1, 2]);
  assert.ok(recommendedConfigs(plan.recommend().charts, columns).every(({ id, title }) => id.startsWith('recommended-') && !title));
  const empty = select(range(1, '100'));
  const unavailable = prepareAnalysis(empty, profileCohort(empty, source, settings.tokens), settings.tokens).customize([config]);
  assert.match(unavailable.charts[0].unavailable, /no eligible/);
  assert.equal(unavailable.numeric[0].mean, null);
  config = { ...config, columns: ['column-7'] };
  assert.match(plan.customize([config]).charts[0].unavailable, /compatible/);
});

test('percentage and grouped count presentations reuse chart data', () => {
  const labels = new Map([['column-1', 'Reading (cm)'], ['column-3', 'Group']]);
  const freq = { kind: 'frequency', columns: ['column-3'], entries: [{ id: 'one', label: 'Other', count: 2, share: 0.4 }] };
  assert.deepEqual(chartModel(freq, labels, { presentation: 'percent' }).traces[0].y, [40]);
  const groups = { kind: 'grouped', columns: ['column-3', 'column-1'], entries: [{ label: 'A', mean: 5, median: 4, count: 3 }] };
  assert.deepEqual(chartModel(groups, labels, { aggregation: 'median' }).traces[0].y, [4]);
  assert.deepEqual(chartModel(groups, labels, { aggregation: 'count' }).traces[0].y, [3]);
});

test('CSV preserves serialized raw data, repeat headers and blank records while escaping unsafe cells', async () => {
  const rows = prepareDataset(parseCsv('=Header,reading,id,note,note\n+X,-2,0012,"embedded, comma","said ""hi""\nagain"\n' +
    ' -TEXT, -3.5 ,9007199254740993,"\t@bad",\n+X,-2,0012,"embedded, comma","said ""hi""\nagain"'));
  const profile = profileDataset(rows, { overrides: { 'column-2': 'number' } });
  const blob = filteredCsv(rows, profile);
  const decoded = await blob.text();
  assert.match(decoded, /^'=Header,reading,id,note,note\r\n/);
  const reread = parseCsv(decoded);
  assert.deepEqual(reread.rows, [
    ["'+X", '-2', '0012', 'embedded, comma', 'said "hi"\nagain'],
    ["' -TEXT", ' -3.5 ', '9007199254740993', "'\t@bad", ''],
    ["'+X", '-2', '0012', 'embedded, comma', 'said "hi"\nagain'],
  ]);
  assert.equal(rows.rows[0][0], '+X');
  const single = prepareDataset(parseCsv('a\n""\nx'));
  assert.deepEqual(parseCsv(await filteredCsv(single, profileDataset(single)).text()).rows, [[''], ['x']]);
  assert.throws(() => filteredCsv(rows, profile, [], 2), /too large/);
  assert.throws(() => filteredCsv({ ...rows, rows: [] }, profile), /at least one/);
});

test('configuration JSON is positional, ordered, versioned and allowlisted', () => {
  const columns = [{ id: 'column-1', activeType: 'number', name: 'private name' }];
  const result = configurationJson(columns, [
    { kind: 'histogram', columns: ['column-1'], bins: 7, title: 'secret title', points: [42] },
    { kind: 'grouped', columns: ['column-2', 'column-1'], aggregation: 'count', label: 'private label' },
  ]);
  assert.deepEqual(result, {
    schemaVersion: 1, columns: [{ id: 'column-1', activeType: 'number' }],
    charts: [{ kind: 'histogram', columns: ['column-1'], bins: 7 }, { kind: 'grouped', columns: ['column-2', 'column-1'], aggregation: 'count' }],
  });
});

test('worker exports only the current selected revision and filter reset restores all rows', async () => {
  const run = createWorkerSession();
  await run({ operation: 'import', file: new File([fixture], 'private.csv'), settings });
  const { revision, selectedProfile } = await run({ operation: 'analyze', settings: { filters: [range(1, '2', '2')] } });
  assert.equal(selectedProfile.records, 2);
  const csv = await run({ operation: 'csv', settings: { revision } });
  assert.equal(parseCsv(await csv.csv.text()).rows.length, 2);
  const reset = await run({ operation: 'analyze', settings: { filters: [] } });
  assert.equal(reset.selectedProfile, null);
  await assert.rejects(run({ operation: 'csv', settings: { revision } }), /Refresh/);
  await run({ operation: 'profile', settings: { tokens: [] } });
  await assert.rejects(run({ operation: 'csv', settings: { revision: reset.revision } }), /Refresh/);
});

test('a reprofile or replacement suppresses pending export data and old worker replies', () => {
  const notifications = [], workers = [];
  const controller = createWorkerController(() => {
    const worker = { requests: [], postMessage(request) { this.requests.push(request); }, terminate() { this.stopped = true; } };
    workers.push(worker);
    return worker;
  }, (update) => notifications.push(update));
  const file = new File(['x\n1'], 'sample.csv');
  const send = (worker, index, result) => worker.onmessage({ data: { id: worker.requests[index].id, result } });
  controller.importFile(file);
  const [worker] = workers;
  send(worker, 0, {});
  controller.exportCsv(7);
  controller.reprofile({ tokens: ['x'] });
  send(worker, 1, { csv: new Blob(['private']) });
  assert.equal(worker.requests[2].operation, 'profile');
  assert.ok(!notifications.some(({ csv }) => csv));
  controller.importFile(file);
  assert.equal(worker.stopped, true);
  send(worker, 2, { profile: 'obsolete' });
  assert.equal(notifications.at(-1).phase, 'working');
  assert.equal(notifications.at(-1).operation, 'import');
});
