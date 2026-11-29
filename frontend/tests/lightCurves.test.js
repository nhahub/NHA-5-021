import assert from 'node:assert/strict';
import { test } from 'node:test';
import Papa from 'papaparse';
import { maxRows, parseCsv, suggestMapping, validateRows } from '../src/pages/exoplanets/lightCurves/csv.js';
import { centeredPhase, displayPoints, medianFlux, phaseError, plotLimit, simulateTransit, transformPoints, transitBrightness } from '../src/pages/exoplanets/lightCurves/photometry.js';
import { photometryCsv } from '../src/pages/exoplanets/lightCurves/export.js';

function parse(text) {
  const payload = parseCsv(text);
  return validateRows(payload, suggestMapping(payload.columns));
}

test('CSV preserves zeros, optional errors, quoted flags, order, and duplicate timestamps', () => {
  const { points, counts } = parse('time,flux,flux_err,quality\n2,0,0,"a,b"\n0,12,1,0\n2,10,,flag');
  assert.deepEqual(points.map(({ time, flux, uncertainty, quality }) => [time, flux, uncertainty, quality]),
    [[2, 0, 0, 'a,b'], [0, 12, 1, '0'], [2, 10, null, 'flag']]);
  assert.equal(counts.duplicates, 1);
  assert.deepEqual(displayPoints(transformPoints(points, { view: 'original' })).map(({ time }) => time), [0, 2, 2]);
  assert.deepEqual(points.map(({ time }) => time), [2, 0, 2]);
});

test('CSV reports missing and malformed observations, validates mappings and enforces limit', () => {
  const { points, counts } = parse('time,flux,flux_err\n1,,-1\n2,Infinity,0\n3,0x10,0\n4,0,-1\n5,6');
  assert.deepEqual(counts, { shape: 1, missing: 1, invalid: 2, uncertainty: 1, duplicates: 0 });
  assert.equal(points[0].flux, 0);
  assert.equal(points[0].uncertainty, null);
  assert.throws(() => parse('time,other\n1,2'), /Choose distinct columns/);
  assert.throws(() => parseCsv('time,flux\n"oops,2'), /malformed/);
  assert.throws(() => parseCsv('time,flux\n' + '1,2\n'.repeat(maxRows + 1)), /row limit/);
  assert.equal(parseCsv('time,flux\n' + '1,2\n'.repeat(maxRows)).rows.length, maxRows);
});

test('median normalization scales flux and errors equally and rejects invalid factors', () => {
  const { points } = parse('time,flux,flux_err\n10,100,10\n10.5,90,1\n11,110,0');
  assert.equal(medianFlux(points), 100);
  const normalized = transformPoints(points, { view: 'normalized', median: 100 });
  assert.deepEqual(normalized.map((p) => p.y), [1, .9, 1.1]);
  assert.deepEqual(normalized.map((p) => p.error), [.1, .01, 0]);
  assert.equal(medianFlux([{ flux: 0, uncertainty: null }]), null);
  assert.equal(medianFlux([{ flux: Infinity, uncertainty: null }]), null);
});

test('phase is centered and requires a valid compatible ephemeris', () => {
  assert.deepEqual([10, 10.5, 11, 12, 9.5].map((time) => centeredPhase(time, 2, 10)), [0, .25, -.5, 0, -.25]);
  assert.match(phaseError({ period: 0, epoch: 10, compatible: true }, { timeUnit: 'days' }), /positive period/);
  assert.match(phaseError({ period: 2, epoch: 10, compatible: false }, { timeUnit: 'days' }), /confirm/);
  assert.match(phaseError({ period: 2, epoch: 10, compatible: true }, {}), /time unit/);
  assert.equal(phaseError({ period: 2, epoch: 10, compatible: true }, { timeUnit: 'days' }), '');
});

test('simulator matches radius, contact geometry, duration and plotted flux', () => {
  for (const [radius, percent, ppm] of [[.1, 1, 10000], [.2, 4, 40000]]) {
    assert.equal(Math.round((1 - transitBrightness(radius, 0)) * 100), percent);
    assert.equal(Math.round((1 - transitBrightness(radius, 0)) * 1e6), ppm);
    assert.equal(transitBrightness(radius, 1 + radius), 1);
    assert.ok(transitBrightness(radius, 1) < 1);
    const points = simulateTransit(radius, 3);
    assert.equal(points[40].x, -1.5);
    assert.equal(points[40].y, 1);
    assert.equal(points[120].y, 1 - radius ** 2);
    assert.equal(points.at(-1).y, 1);
    for (const point of points) assert.equal(point.y, transitBrightness(radius, 2 * point.x * (1 + radius) / 3));
  }
});

test('display samples preserve extrema and export retains all source rows and metadata', () => {
  const points = Array.from({ length: plotLimit * 2 }, (_, index) => ({
    sourceRecord: index + 1, time: index - 1, flux: index === 3701 ? -500 : 100,
    uncertainty: null, quality: index === 0 ? ' =unsafe()' : null,
  }));
  const transformed = transformPoints(points, { view: 'normalized', median: 100 });
  const sample = displayPoints(transformed);
  assert.ok(sample.length <= plotLimit);
  assert.ok(sample.some((p) => p.y === -5));
  const metadata = { timeUnit: 'days', timeSystem: 'BKJD (TDB)', offset: 2454833, fluxUnit: 'electrons/s' };
  const rows = (csv) => Papa.parse(csv, { header: true }).data;
  const original = rows(photometryCsv(points, metadata, { view: 'original' }));
  const normalized = rows(photometryCsv(transformed, metadata, { view: 'normalized', median: 100 }));
  assert.equal(normalized.length, points.length);
  assert.equal(original[0].time, '-1');
  assert.equal(original[0].quality_flag, "' =unsafe()");
  assert.equal(original[0].reference_offset_days, '2454833');
  assert.equal(original[0].plotted_flux, undefined);
  assert.equal(normalized[3701].flux, '-500');
  assert.equal(normalized[3701].plotted_flux, '-5');
  assert.equal(normalized[3701].plotted_flux_unit, 'dimensionless');
});
