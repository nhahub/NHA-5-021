import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { Readable } from 'node:stream';
import test from 'node:test';
import { catalog, generateSnapshot, satelliteEvaluation, snapshotUrl } from '../scripts/generate-analytics-snapshot.mjs';
import { measurementStatus } from '../scripts/analytics-cohorts.mjs';
import { barTrace, countSeries, measurementCohort, percent } from '../src/pages/analytics/analyticsData.js';

const snapshot = JSON.parse(await readFile(snapshotUrl, 'utf8'));
const sum = (values) => Object.values(values).reduce((total, value) => total + value, 0);

test('checked-in snapshot reproduces from its original repository sources', async () => {
  assert.deepEqual(await generateSnapshot(snapshot.generatedOn), snapshot);
  assert.equal(snapshot.schemaVersion, 2);
  assert.ok(Buffer.byteLength(JSON.stringify(snapshot)) < 30_000);
});

test('catalog and priority cohorts reconcile independently with the Task 08A counts', () => {
  const [kepler, tess] = snapshot.catalogs;
  assert.deepEqual([kepler.records, kepler.hosts, tess.records, tess.hosts], [9564, 8214, 8148, 7826]);
  assert.deepEqual(kepler.dispositions, { CONFIRMED: 2748, CANDIDATE: 1977, 'FALSE POSITIVE': 4839 });
  assert.deepEqual(tess.dispositions, { PC: 4824, FP: 1314, CP: 814, KP: 606, APC: 488, FA: 100, Unknown: 2 });
  assert.equal(kepler.source.releaseDate, null);
  assert.equal(tess.source.releaseDate, '2026-10-01');
  for (const { records, dispositions } of snapshot.catalogs) assert.equal(sum(dispositions), records);
  assert.equal(snapshot.priority.records, 11457);
  assert.deepEqual(snapshot.priority.missions.map(({ records, categories }) => [records, ...Object.values(categories)]),
    [[4725, 69, 4548, 108], [6732, 42, 6292, 398]]);
  for (const { records, categories, coverage } of snapshot.priority.missions) {
    assert.equal(sum(categories), records);
    assert.equal(sum(coverage), records);
  }
});

test('completeness partitions each original catalog with exclusive categories and correct units', () => {
  const [kepler, tess] = snapshot.catalogs;
  const counts = ({ measurements }, property) => measurements.map(({ cohorts }) => cohorts.all[property]);
  assert.deepEqual(counts(kepler, 'missing'), [0, 0, 363, 363, 321]);
  assert.deepEqual(counts(tess, 'missing'), [112, 4, 0, 520, 184]);
  assert.deepEqual(counts(kepler, 'aboveMaximum'), [8, 0, 0, 1880, 0]);
  assert.deepEqual(counts(tess, 'aboveMaximum'), [21, 0, 0, 107, 0]);
  assert.deepEqual(counts(kepler, 'nonpositive'), [0, 0, 1, 0, 1]);
  assert.deepEqual(counts(tess, 'nonpositive'), [0, 0, 0, 0, 0]);
  for (const mission of snapshot.catalogs) {
    assert.deepEqual(mission.measurements.map(({ unit }) => unit), ['days', 'hours', 'ppm', 'Earth radii', 'Earth flux']);
    for (const { cohorts } of mission.measurements) {
      for (const [code, { missing, invalid, available, screened, nonpositive, aboveMaximum }] of Object.entries(cohorts)) {
        assert.equal(missing + invalid + available.count, code === 'all' ? mission.records : mission.dispositions[code]);
        assert.equal(nonpositive + aboveMaximum + screened.count, available.count);
        assert.equal(sum(available.bins), available.count);
        assert.equal(sum(screened.bins), screened.count);
      }
      assert.equal(sum(Object.values(mission.dispositions)), mission.records);
    }
  }
  assert.equal(measurementStatus(' ', null), 'missing');
  assert.equal(measurementStatus('0', null), 'nonpositive');
  assert.equal(measurementStatus('-1', null), 'nonpositive');
  assert.equal(measurementStatus('Infinity', 25), 'invalid');
  assert.equal(measurementStatus('0xAB', null), 'invalid');
  assert.equal(measurementStatus('1e-999', null), 'invalid');
  assert.equal(measurementStatus('2.5e1', 25), 'passed');
});

test('processing stages and benchmark entities keep their separate denominators', () => {
  assert.deepEqual(snapshot.lightCurves.map(({ count }) => count), [17594, 1000, 1231, 1437, 87]);
  assert.equal(new Set(snapshot.lightCurves.map(({ entity }) => entity)).size, 5);
  assert.equal(snapshot.earth.dynamicEarthNet.pairs, 900);
  assert.equal(sum(snapshot.earth.dynamicEarthNet.splits), 900);
  assert.equal(sum(snapshot.earth.landsat.splits), 2385);
  const { benchmark } = snapshot.earth;
  assert.deepEqual([benchmark.pairs, benchmark.locations, benchmark.vegetationCorrect, benchmark.waterCorrect], [120, 10, 60, 76]);
  assert.equal(percent(benchmark.meanIou, 1), '13.81%');
});

const fixtureHeader = 'id,host,status,koi_period,koi_duration,koi_depth,koi_prad,koi_insol';
const readFixture = (rows, header = fixtureHeader) => catalog('Synthetic', 'fixture.csv', 'id', 'host', 'status',
  { CP: 'Confirmed', PC: 'Candidate', Unknown: 'Missing' }, 0, Readable.from([[header, ...rows].join('\n')]));

test('independent fixture checks hosts, classifications, inclusive bins, constant and empty cohorts', async () => {
  const mission = await readFixture([
    '1,A,CP,1,2,200,25,0', '2,A,CP,1000,2,200,26,1', '3,B,CP,1001,2,200,-2,1',
    '4,C,PC,0,2,200,,1', '5,C,PC,no,2,200,1,1', '6,C,PC,,2,200,2,1',
  ]);
  assert.deepEqual([mission.records, mission.hosts, mission.dispositions], [6, 3, { CP: 3, PC: 3, Unknown: 0 }]);
  const [period, duration, , radius] = mission.measurements;
  const screened = measurementCohort(mission, period, 'CP', 'screened');
  assert.deepEqual(screened.distribution, { count: 2, min: 1, max: 1000, bins: [0, 1, 0, 0, 0, 0, 0, 1, 0] });
  assert.deepEqual([screened.base, screened.selected, screened.tally.aboveMaximum], [3, 2, 1]);
  assert.equal(percent(screened.selected, screened.base), '66.67%');
  assert.deepEqual([radius.cohorts.CP.nonpositive, radius.cohorts.CP.aboveMaximum, radius.cohorts.CP.screened.max], [1, 1, 25]);
  assert.deepEqual([duration.cohorts.all.screened.min, duration.cohorts.all.screened.max], [2, 2]);
  assert.equal(measurementCohort(mission, period, 'PC', 'screened').distribution.count, 0);
  assert.equal(measurementCohort(mission, period, 'PC', 'available').selected, 1);
  assert.equal(measurementCohort(mission, period, 'PC', 'catalog').selected, 3);
  assert.equal(measurementCohort(mission, period, 'Unknown', 'catalog').base, 0);
  assert.equal(measurementCohort(mission, period, 'unsupported', 'catalog'), null);
  assert.equal(percent(0, 0), 'Unavailable');
});

test('malformed input cannot produce a plausible catalog summary', async () => {
  await assert.rejects(readFixture(['1,A,CP,1']), /row width/);
  await assert.rejects(readFixture(['1,A,CP,1,2,200,1,1'], fixtureHeader.replace('koi_insol', 'koi_prad')), /Duplicate column/);
  await assert.rejects(readFixture(['1,A,CP,1,2,200,1,1'], fixtureHeader.replace('koi_insol', 'unknown')), /Missing column koi_insol/);
  await assert.rejects(readFixture(['1,A,CP,1,2,200,1,1', '1,A,CP,1,2,200,1,1']), /duplicate source identifier/);
  await assert.rejects(readFixture([]), /Empty catalog/);
});

test('historical metrics are separate from the three evaluated releases', () => {
  const { benchmark, modelReleases } = snapshot.earth;
  assert.equal(benchmark.model, 'paired-land-cover-v1');
  assert.equal(modelReleases.default, 'change-sentinel-v2');
  assert.deepEqual(modelReleases.releases.map(({ id, evaluation }) =>
    [id, evaluation.pairs, evaluation.locations, percent(evaluation.meanIou, 1), evaluation.waterThreshold]), [
    ['change-sentinel-v2', 120, 10, '13.08%', 0.7], ['change-imagenet-v2', 120, 10, '14.17%', 0.55],
    ['change-yolo-v2', 120, 10, '9.72%', 0.85],
  ]);
  assert.equal(satelliteEvaluation({ model_id: 'pending-v3' }), null);
  assert.throws(() => satelliteEvaluation({ model_id: 'malformed-v3', benchmark: {} }), /Malformed/);
  assert.equal(snapshot.exoplanetModels.version, 'nvip-exoplanet-demo-v1');
  assert.deepEqual(snapshot.exoplanetModels.models.map(({ evaluation }) => evaluation.n), [2018, 40]);
});

test('grouped chart data retains the actual counts and separate cohort denominators', () => {
  const traces = snapshot.priority.missions.map(({ mission, records, categories }) =>
    barTrace(countSeries(mission, Object.keys(categories), Object.values(categories), records, '--analytics'), true, '#d9b979'));
  assert.deepEqual(traces.map(({ y }) => y[2]), ['insufficient evidence', 'insufficient evidence']);
  assert.deepEqual(traces.map(({ customdata }) => customdata[2]), ['108 / 4,725', '398 / 6,732']);
  assert.deepEqual(traces.map(({ x }) => x[2].toFixed(2)), ['2.29', '5.91']);
});
