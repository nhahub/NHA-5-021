import assert from 'node:assert/strict';
import test from 'node:test';
import { parseCsv } from '../src/pages/analytics/builder/csv.js';
import { prepareDataset, profileDataset } from '../src/pages/analytics/builder/profiling.js';
import { analyzeDataset } from '../src/pages/analytics/builder/analysis.js';
import { describeNumbers, histogram, pearson, sampleDisplay } from '../src/pages/analytics/builder/statistics.js';
import { frequency, temporalValue } from '../src/pages/analytics/builder/chartPreparation.js';
import { chartModel, plotText } from '../src/pages/analytics/builder/chartPresentation.js';
import { createWorkerSession } from '../src/pages/analytics/builder/workerSession.js';
import { createWorkerController } from '../src/pages/analytics/builder/workerController.js';

const run = (text, settings) => {
  const data = prepareDataset(parseCsv(text));
  const profile = profileDataset(data, settings);
  return { data, profile, result: analyzeDataset(data, profile, settings) };
};
const almost = (actual, expected) => assert.ok(Math.abs(actual - expected) < 1e-10, actual + ' vs ' + expected);

test('full numeric summaries use interpolated quartiles and sample dispersion', () => {
  const stats = describeNumbers([-2, 0, 2, 2]);
  assert.deepEqual([stats.min, stats.max, stats.mean, stats.median, stats.q1, stats.q3, stats.iqr], [-2, 2, 0.5, 1, -0.5, 2, 2.5]);
  almost(stats.sampleVariance, 11 / 3);
  almost(stats.sampleSD, Math.sqrt(11 / 3));
  assert.equal(describeNumbers([0, 0]).sampleVariance, 0);
  assert.equal(describeNumbers([5]).sampleSD, null);
  assert.equal(describeNumbers([5]).median, 5);
  assert.ok(Object.values(describeNumbers([])).every((value) => value === null));
  almost(describeNumbers([9007199254740988, 9007199254740989, 9007199254740990]).sampleVariance, 1);
});

test('overflow and underflow do not masquerade as zero dispersion', () => {
  assert.equal(describeNumbers([-Number.MAX_VALUE, Number.MAX_VALUE]).sampleSD, null);
  almost(describeNumbers([-Number.MAX_VALUE, Number.MAX_VALUE]).iqr / Number.MAX_VALUE, 1);
  assert.equal(describeNumbers([-1e200, 1e200]).sampleVariance, null);
  assert.ok(describeNumbers([-1e200, 1e200]).sampleSD > 1e200);
  assert.equal(describeNumbers([1e-200, 2e-200]).sampleVariance, null);
});

test('analysis excludes IDs, text, unresolved values, missing and invalid cells and preserves source rows', () => {
  const settings = { overrides: { 'column-2': 'number', 'column-4': 'text', 'column-5': 'number' }, tokens: ['NA'] };
  const { data, profile, result } = run('id,x,mixed,label,empty\n001,-2,1,a,\n002,NA,x,b,\n003,bad,3,c,\n003,bad,3,c,\n004,0,4,d,', settings);
  assert.equal(data.duplicates, 1);
  assert.deepEqual(data.rows[0], ['001', '-2', '1', 'a', '']);
  assert.deepEqual(data.rows[1], ['002', 'NA', 'x', 'b', '']);
  assert.equal(profile.columns[2].valid, 0);
  assert.equal(profile.columns[2].unvalidated, 5);
  assert.equal(profile.preview[0].statuses[2], 'unvalidated');
  assert.deepEqual(result.numeric.map(({ id, valid, missing, invalid, mean }) => [id, valid, missing, invalid, mean]),
    [['column-2', 2, 1, 2, -1], ['column-5', 0, 5, 0, null]]);
  assert.equal(result.categories.length, 0);
});

test('frequency cohorts canonicalize booleans and preserve distinct categorical strings', () => {
  const { result } = run('flag,group\ntrue,Other\nTRUE,Other\nfalse,other\n,no',
    { overrides: { 'column-1': 'boolean', 'column-2': 'category' } });
  assert.deepEqual(result.categories[0].entries.map(({ label, count, share }) => [label, count, share]),
    [['true', 2, 2 / 3], ['false', 1, 1 / 3]]);
  assert.equal(result.categories[0].missing, 1);
  assert.equal(result.categories[1].distinct, 3);
  const tied = frequency(['A', 'B', null]);
  assert.equal(tied.tieCount, 2);
  assert.equal(tied.modalCount, 1);
});

test('frequency caps names with a separate remainder that reconciles the valid count', () => {
  const values = ['Other', 'Remaining categories', ...Array.from({ length: 25 }, (_, i) => 'item-' + i)];
  const result = frequency(values);
  assert.equal(result.entries.length, 21);
  assert.equal(result.omitted, 7);
  assert.equal(result.entries.find(({ label }) => label === 'Other').id, 'category-1');
  assert.equal(result.entries.at(-1).id, 'remainder');
  assert.equal(result.entries.at(-1).count, 7);
  assert.equal(result.entries.reduce((n, entry) => n + entry.count, 0), 27);
  almost(result.entries.reduce((n, entry) => n + entry.share, 0), 1);
});

test('histogram includes boundaries once and collapses indistinguishable bin edges', () => {
  assert.deepEqual(histogram([-1, 0, 1, 2]).map(({ count }) => count), [1, 1, 2]);
  assert.deepEqual(histogram([0, 0]), [{ lower: 0, upper: 0, count: 2, inclusive: true }]);
  assert.deepEqual(histogram([9007199254740990, 9007199254740991]),
    [{ lower: 9007199254740990, upper: 9007199254740991, count: 2, inclusive: true }]);
  const bins = histogram(Array.from({ length: 25_000 }, (_, i) => i / 10 - 100));
  assert.ok(bins.length <= 30);
  assert.equal(bins.reduce((n, bin) => n + bin.count, 0), 25_000);
});

test('Pearson handles positive, negative, zero, constant, insufficient, and pairwise missingness', () => {
  const x = [1, 2, 3, 4, NaN], ascending = [2, 4, 6, NaN, 42];
  const paired = pearson(x, ascending);
  assert.equal(paired.n, 3);
  almost(paired.r, 1);
  almost(pearson(ascending, x).r, 1);
  almost(pearson([1, 2, 3], [6, 4, 2]).r, -1);
  almost(pearson([-1, 0, 1], [1, -2, 1]).r, 0);
  assert.deepEqual(pearson([1, 2, 3], [9, 9, 9]), { n: 3, r: null });
  assert.deepEqual(pearson([1, 2, 3], [9, NaN, 7]), { n: 2, r: null });
  almost(pearson([1e-300, 2e-300, 3e-300, 1e9], [1, 2, 3, NaN]).r, 1);
});

test('scatter pairs raw rows and display sampling is deterministic with both endpoints', () => {
  const { result } = run('x,y\n1,2\n2,\n,4\n3,6\n4,8');
  const spec = result.charts.find(({ kind }) => kind === 'scatter');
  assert.equal(spec.count, 3);
  assert.deepEqual(spec.points.map(({ x, y, row }) => [x, y, row]), [[1, 2, 1], [3, 6, 4], [4, 8, 5]]);
  const rows = Array.from({ length: 4000 }, (_, i) => i);
  const sampled = sampleDisplay(rows);
  assert.deepEqual([sampled.length, sampled[0], sampled.at(-1)], [3000, 0, 3999]);
  assert.deepEqual(sampled, sampleDisplay(rows));
  const large = run('x,y\n' + rows.map((i) => i + ',' + (-2 * i)).join('\n')).result;
  assert.equal(large.charts.find(({ kind }) => kind === 'scatter').points.length, 3000);
  assert.equal(large.correlations.pairs[1][2], 4000);
  almost(large.correlations.pairs[1][3], -1);
});

test('temporal charts sort UTC instants with offsets and retain duplicate and submillisecond times', () => {
  const dataset = run('when,value\n2024-02-29T01:00:00.000000002+01:00,2\n2024-02-29T00:00:00.000000001Z,1\n2024-02-29T00:00Z,3\n2024-02-29T00:00Z,4');
  const spec = dataset.result.charts.find(({ kind }) => kind === 'temporal');
  assert.deepEqual(spec.points.map(({ row }) => row), [3, 4, 2, 1]);
  assert.equal(spec.count, 4);
  assert.equal(spec.points[2].sourceTime, '2024-02-29T00:00:00.000000001Z');
  assert.equal(temporalValue('2024-02-29').epoch, 1709164800000);
  assert.equal(dataset.data.rows[0][1], '2');
  const date = run('day,x\n2024-02-29,1\n2024-02-28,2\n2024-02-27,3');
  assert.equal(date.result.charts.find(({ kind }) => kind === 'temporal').dateOnly, true);
});

test('grouped comparison uses row pairs and reports means, medians and group sizes', () => {
  const { result } = run('group,x\nA,1\nA,2\nA,9\nA,\nB,-2\nB,0\n,20');
  const groups = result.charts.find(({ kind }) => kind === 'grouped').entries;
  assert.deepEqual(groups.map(({ label, count, mean, median }) => [label, count, mean, median]), [
    ['A', 3, 4, 2], ['B', 2, -1, -1],
  ]);
});

test('recommendations are deterministic, bounded, and honest for unsupported datasets', () => {
  const csv = 'x,y,group,f,day\n1,2,A,true,2024-01-01\n2,4,A,false,2024-01-02\n3,6,B,true,2024-01-03\n4,8,B,false,2024-01-04\n,8,B,true,2024-01-04';
  const result = run(csv).result;
  assert.deepEqual(result, run(csv).result);
  assert.deepEqual(result.charts.map(({ kind }) => kind), ['histogram', 'frequency', 'scatter', 'temporal', 'grouped', 'quality']);
  assert.deepEqual(run('id,label\n001,a\n002,a').result.charts, []);
});

test('chart HTML input is escaped while React table rows retain plain-text labels', () => {
  const name = '<a href="https://example.invalid">x</a>';
  assert.equal(plotText(name), '&lt;a href="https://example.invalid"&gt;x&lt;/a&gt;');
  assert.equal(plotText('&lt;b&gt;'), '&amp;lt;b&amp;gt;');
  const model = chartModel({ kind: 'frequency', columns: ['column-1'], entries: [
    { id: 'category-1', label: name, count: 2, share: 1 },
  ] }, new Map([['column-1', name]]));
  assert.equal(model.rows[0][0], name);
  assert.match(model.traces[0].x[0], /&lt;a/);
});

test('worker analysis uses the latest accepted overrides and token policy', async () => {
  const session = createWorkerSession();
  await session({ operation: 'import', file: new File(['x\n1\nNA\n3'], 'sample.csv') });
  assert.equal((await session({ operation: 'analyze' })).analysis.numeric.length, 0);
  await session({ operation: 'profile', settings: { tokens: ['NA'] } });
  assert.equal((await session({ operation: 'analyze' })).analysis.numeric[0].mean, 2);
  await session({ operation: 'profile', settings: { tokens: ['NA'], overrides: { 'column-1': 'text' } } });
  assert.equal((await session({ operation: 'analyze' })).analysis.numeric.length, 0);
});

test('worker controller invalidates analysis during reprofile and suppresses late results after cancel', () => {
  const updates = [], requests = [];
  const worker = { postMessage: (message) => requests.push(message), terminate() { this.terminated = true; } };
  const controller = createWorkerController(() => worker, (update) => updates.push(update));
  const reply = (index, result) => worker.onmessage({ data: { id: requests[index].id, result } });
  controller.importFile(new File(['x\n1'], 'sample.csv'));
  reply(0, {});
  controller.analyze();
  controller.reprofile({ overrides: { 'column-1': 'text' } });
  reply(1, { analysis: 'obsolete' });
  assert.equal(requests[2].operation, 'profile');
  assert.equal(updates.at(-1).phase, 'working');
  assert.ok(!updates.some(({ analysis }) => analysis));
  reply(2, {});
  controller.analyze();
  controller.reset('canceled');
  reply(3, { analysis: 'late' });
  assert.equal(updates.at(-1).phase, 'canceled');
  assert.equal(worker.terminated, true);
});
