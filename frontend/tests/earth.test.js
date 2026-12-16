import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { test } from 'node:test';
import { assessedCover, classes, comparisonError, createBody, maxFiles, runChange, validateChange } from '../src/pages/earth/changeApi.js';
import { resultCsv, resultExport } from '../src/pages/earth/exports.js';
import { referencePair } from '../src/pages/earth/observations.js';
import { fileFormat, inputError, inspectFile, revealClip, swapInputs } from '../src/pages/earth/uploads.js';

const before = { date: '2018-04-01', width: 1024, height: 1024, name: 'first.jpg', format: 'jpg', size: 3, blob: new Blob(['123']) };
const after = { ...before, date: '2019-04-01', name: 'second.png', format: 'png', blob: new Blob(['456']) };
const mask = { ...before, blob: new Blob(['789']), format: 'png' };
const image = (type) => `data:image/${type};base64,${'A'.repeat(40)}`;
const geometry = { before_dimensions: [1024, 1024], after_dimensions: [1024, 1024],
  comparison_dimensions: [1024, 1024], earlier_resized: false, aspect_ratio_adjusted: false };
const fixture = {
  model_id: 'test release', model_sha256: 'a'.repeat(64), runtime_artifact_sha256: 'b'.repeat(64),
  grid_size: 2, valid_pixels: 2, quality_mask_applied: true, source_dimensions: [1024, 1024], input_geometry: geometry,
  changes: Object.fromEntries(Object.keys(classes).map((key) => [key, { pixels: 0, percent: 0 }])),
  net: { vegetation: { percentage_points: -25, direction: 'loss' }, water: { percentage_points: 0, direction: 'stable' } },
  overlay_png: image('png'), mask_png: image('png'), previews: { before: image('jpeg'), after: image('jpeg') },
};

test('withheld water never appears as measured zero in the legend or downloads', () => {
  const result = { ...fixture, water_assessment: 'inconclusive' };
  const { layers, transitions } = assessedCover(result);
  assert.deepEqual(layers, ['vegetation']);
  assert.deepEqual(transitions.map(([key]) => key), ['vegetation_gain', 'vegetation_loss']);
  const report = resultExport({ result });
  assert.equal(report.water_assessment, 'inconclusive');
  assert.equal(report.net.water, undefined);
  assert.equal(report.changes.water_loss, undefined);
  assert.match(resultCsv(result), /water_assessment,inconclusive/);
  assert.doesNotMatch(resultCsv(result), /net_water|water_gain|water_loss/);
  assert.equal(assessedCover(fixture).transitions.length, 4);
});

test('reference pair has exact original bytes and dates', async () => {
  for (const [role, year] of [['before', '2018'], ['after', '2019']]) {
    const original = await readFile(new URL(`../../AI/static/examples/satellite-${year}.jpg`, import.meta.url));
    const asset = await readFile(new URL(`../public/imagery/dynamic-earthnet-${year}.jpg`, import.meta.url));
    assert.equal(referencePair[role].date, `${year}-04-01`);
    assert.equal(referencePair[role].size, asset.length);
    assert.equal(createHash('sha256').update(asset).digest('hex'), createHash('sha256').update(original).digest('hex'));
    assert.equal(fileFormat(asset), 'jpg');
  }
});

test('input constraints cover missing files, alignment, byte budget, dates and mask size', async () => {
  assert.match(inputError({ before }, true, false), /both/);
  assert.match(inputError({ before, after }, false, false), /Confirm/);
  assert.equal(inputError({ before, after, valid_mask: mask }, true, false), '');
  assert.match(inputError({ before, after, valid_mask: { ...mask, width: 99 } }, true, false), /mask dimensions/);
  assert.match(inputError({ before: { ...before, size: maxFiles }, after }, true, false), /upload budget/);
  const swapped = swapInputs({ before, after, valid_mask: mask });
  assert.equal(swapped.before.date, '2019-04-01');
  assert.equal(swapped.after.date, '2018-04-01');
  assert.equal(swapped.valid_mask, mask);
  assert.match(inputError(swapped, true, false), /date/);
  assert.throws(() => fileFormat(Buffer.from('garbage')), /supported/);
  await assert.rejects(inspectFile(new Blob([new Uint8Array(maxFiles + 1)]), 'before'), /upload budget/);
});

test('multipart retains original bytes and order with no date field or manual boundary', async (t) => {
  const inputs = { before, after, valid_mask: mask };
  const body = createBody(inputs);
  assert.deepEqual([...body.keys()], ['before', 'after', 'valid_mask']);
  assert.equal(await body.get('before').text(), '123');
  assert.equal(await body.get('after').text(), '456');
  assert.equal(await body.get('valid_mask').text(), '789');
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json(fixture));
  assert.deepEqual(await runChange(inputs, new AbortController().signal), fixture);
  const [url, options] = fetch.mock.calls[0].arguments;
  assert.equal(url, '/api/v1/images/predict-change?previews=1');
  assert.equal(options.headers.has('Content-Type'), false);
  assert.equal(options.method, 'POST');
});

test('results validate required fields and exports preserve signs, zeroes, counts and units', () => {
  assert.deepEqual(validateChange(fixture), fixture);
  assert.throws(() => validateChange({ ...fixture, valid_pixels: 5 }), /incomplete/);
  assert.throws(() => validateChange({ ...fixture, overlay_png: 'https://example.com/overlay.png' }), /invalid/);
  assert.throws(() => validateChange({ ...fixture, net: {} }), /invalid/);
  const payload = resultExport({ result: fixture, inputs: { before: { date: before.date } }, timestamp: 'fixture', origin: { kind: 'test' } });
  assert.equal(payload.net.vegetation.percentage_points, -25);
  assert.equal(payload.net.water.percentage_points, 0);
  assert.equal(payload.excluded_cells, 2);
  assert.equal(payload.units.net, 'percentage points');
  assert.equal(payload.overlay_png, undefined);
  assert.match(resultCsv(fixture), /net_water,0,percentage_points,2/);
  assert.match(resultCsv(fixture), /excluded_cells,2,analysis_cells,4/);
});

test('selected model travels with the upload and the response must identify it', async (t) => {
  const expected = 'change-example-v2';
  const stub = t.mock.method(globalThis, 'fetch', async () => Response.json({ ...fixture, model_id: expected }));
  const signal = new AbortController().signal;
  const result = await runChange({ before, after }, signal, expected);
  assert.equal(result.model_id, expected);
  assert.equal(stub.mock.calls[0].arguments[0], '/api/v1/images/predict-change?previews=1&model=' + expected);
  await assert.rejects(() => runChange({ before, after }, signal, 'different'), /different satellite model/);
});

test('swipe boundaries and ordered change legend match the service contract', () => {
  assert.equal(revealClip(0), 'inset(0 100% 0 0)');
  assert.equal(revealClip(50), 'inset(0 50% 0 0)');
  assert.equal(revealClip(100), 'inset(0 0% 0 0)');
  assert.deepEqual(Object.values(classes).map(({ bit, color }) => [bit, color]),
    [[1, '#3bd46d'], [2, '#ef9c42'], [4, '#28b8ff'], [8, '#cc66ff']]);
  assert.match(comparisonError({ status: 503 }), /disabled/);
  assert.match(comparisonError({ status: 429 }), /another comparison/);
  assert.match(comparisonError(new TypeError('Could not reach the API.')), /unavailable/);
});

test('registered comparisons distinguish excluded coverage from a measured zero', () => {
  const withheld = { ...fixture, model_id: 'change-registered-v3', grid_size: 256, valid_pixels: 0,
    alignment: {grid_size: 256, method: 'phase_correlation', shift_px: [2, 0], residual_px: 0.1},
    inconclusive_reason: 'grid_translation' };
  assert.equal(validateChange(withheld), withheld);
  const shadow = {...withheld, model_id: 'change-registered-v3-1', mode_used: 'abstained', inconclusive_reason: 'smooth_exposure'};
  assert.equal(validateChange(shadow), shadow);
  assert.throws(() => validateChange({...shadow, mode_used: 'registered_predicted'}));
  const aligned = {...shadow, valid_pixels: 60000, inconclusive_reason: null, mode_used: 'registered_predicted'};
  assert.equal(validateChange(aligned), aligned);
  assert.throws(() => validateChange({...withheld, inconclusive_reason: null}));
  assert.throws(() => validateChange({...withheld, valid_pixels: 10}));
  assert.throws(() => validateChange({...withheld, alignment: {...withheld.alignment, shift_px: [NaN, 0]}}));
});
