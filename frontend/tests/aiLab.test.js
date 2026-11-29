import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { test } from 'node:test';
import { analyzeError, submitAnalysis } from '../src/pages/exoplanets/aiLab/analysisApi.js';
import { encodeImage, imageBytes, inspectImage, validatePngHeader } from '../src/pages/exoplanets/aiLab/canonicalImage.js';
import { analysisExport, fieldValues, inputOrigin, referenceComparison } from '../src/pages/exoplanets/aiLab/contracts.js';
import { evaluationRow, validateFields, validateResult } from '../src/pages/exoplanets/aiLab/validation.js';

const transit = { mission: 'Kepler', period_days: ' 9.488 ', duration_hr: '2.9575', depth_ppm: '615.8' };
const prediction = { classification: 'planet-like transit', decision_score: .5692,
  model: 'rbf_svm', score_type: 'uncalibrated decision margin' };

test('tabular validates units, support, service ranges and physical transit consistency', () => {
  assert.deepEqual(validateFields('tabular', transit), {
    payload: { mission: 'Kepler', period_days: 9.488, duration_hr: 2.9575, depth_ppm: 615.8 }, errors: {},
  });
  const invalid = validateFields('tabular', { mission: 'kepler', period_days: '', duration_hr: '-1', depth_ppm: 'Infinity' });
  assert.deepEqual(Object.keys(invalid.errors), ['mission', 'period_days', 'duration_hr', 'depth_ppm']);
  assert.ok(validateFields('tabular', { ...transit, period_days: '0' }).errors.period_days);
  assert.ok(validateFields('tabular', { ...transit, depth_ppm: '1000001' }).errors.depth_ppm);
  assert.match(validateFields('tabular', { ...transit, period_days: '.1' }).errors.duration_hr, /shorter/);
  assert.match(validateFields('tabular', { ...transit, period_days: '200001' }).errors.period_days, /service accepts/);
});

test('priority preserves missing values, host magnitude zero and returned categories', () => {
  const partial = validateFields('priority', { mission: 'TESS', magnitude: '0' });
  assert.deepEqual(partial, { payload: { mission: 'TESS', planet_radius: null, insolation: null, depth_ppm: null, magnitude: 0 }, errors: {} });
  assert.ok(validateFields('priority', { mission: 'TESS', planet_radius: '0' }).errors.planet_radius);
  assert.equal(validateFields('priority', { mission: 'Kepler', planet_radius: '1.2', insolation: '1', depth_ppm: '700', magnitude: '-1' }).payload.magnitude, -1);
  const output = { score: 60, priority: 'low priority', method: 'priority-rubric-v1', evidence_coverage: .85,
    interpretation: 'Follow-up rubric', components: { small_radius: 0, moderate_irradiation: 90, transit_depth: 60, host_brightness: null } };
  assert.deepEqual(validateResult('priority', output), output);
  assert.throws(() => validateResult('priority', { ...output, evidence_coverage: 85 }), /unexpected result/);
});

test('catalog provenance, reference disagreement and JSON export stay separate from the prediction', () => {
  const record = { id: 'K00752.01', mission: 'Kepler', disposition: 'CONFIRMED', depth_ppm: null };
  const original = fieldValues('tabular', record);
  assert.equal(original.depth_ppm, '');
  assert.equal(inputOrigin(original, original, record), 'catalog-derived');
  assert.equal(inputOrigin({ ...original, depth_ppm: '1' }, original, record), 'catalog-modified');
  assert.match(referenceComparison('not_planet', prediction.classification), /Disagrees/);
  const result = validateResult('image', { ...prediction, probability: .9 });
  assert.equal(result.probability, undefined);
  assert.throws(() => validateResult('image', { ...prediction, decision_score: '0.5' }));
  const report = analysisExport({ mode: 'tabular', input: validateFields('tabular', transit).payload,
    origin: 'catalog-modified', candidate: record, result, timestamp: '2026-11-28T00:00:00.000Z' });
  assert.equal(report.units.duration_hr, 'hours');
  assert.equal(report.candidate_context.disposition, 'CONFIRMED');
  assert.equal(report.result.decision_score, .5692);
  assert.match(report.limitations[0], /uncalibrated/);
});

test('image header, format, size, decode errors and Base64 match the verified reference bytes', async () => {
  const bytes = await readFile(new URL('../src/pages/exoplanets/aiLab/examples/planet.png', import.meta.url));
  assert.doesNotThrow(() => validatePngHeader(bytes));
  assert.equal(encodeImage(bytes), bytes.toString('base64'));
  const badDimensions = Buffer.from(bytes);
  badDimensions.writeUInt32BE(120, 16);
  assert.throws(() => validatePngHeader(badDimensions), /96 × 64/);
  const color = Buffer.from(bytes);
  color[25] = 2;
  assert.throws(() => validatePngHeader(color), /grayscale/);
  const blob = new Blob([bytes], { type: 'image/png' });
  const fakeDecode = async () => { throw new Error('Corrupt data'); };
  await assert.rejects(inspectImage(blob, 'plot.jpg', fakeDecode), /PNG file/);
  await assert.rejects(inspectImage(new Blob([new Uint8Array(imageBytes + 1)]), 'large.png', fakeDecode), /1,000,000/);
  await assert.rejects(inspectImage(blob, 'plot.png', fakeDecode), /could not be decoded/);
  await assert.rejects(inspectImage(new Blob(['corrupt']), 'plot.png', fakeDecode), /valid PNG/);
});

test('evaluation does not fabricate missing metrics or rates', () => {
  assert.equal(evaluationRow({ n: 0 }), null);
  const tess = evaluationRow({ n: 2, accuracy: 1, precision: 1, recall: 1, confusion_matrix: [[0, 0], [0, 2]] });
  assert.equal(tess.f1, 1);
  assert.equal(tess.fpr, null);
  assert.equal(tess.fnr, 0);
  assert.equal(tess.balanced, null);
});

test('API posts exact contracts and rejects malformed responses and failures', async (t) => {
  let response = Response.json(prediction);
  const fetch = t.mock.method(globalThis, 'fetch', async () => response);
  const signal = new AbortController().signal;
  const input = validateFields('tabular', transit).payload;
  assert.deepEqual(await submitAnalysis('tabular', input, signal), prediction);
  assert.deepEqual(fetch.mock.calls[0].arguments[0], '/api/classify/tabular');
  assert.deepEqual(JSON.parse(fetch.mock.calls[0].arguments[1].body), input);
  response = Response.json(prediction);
  await submitAnalysis('image', { image: 'YQ==' }, signal);
  assert.equal(fetch.mock.calls[1].arguments[0], '/api/classify/image');
  assert.deepEqual(JSON.parse(fetch.mock.calls[1].arguments[1].body), { image: 'YQ==' });
  response = Response.json({ score: 4 });
  await assert.rejects(submitAnalysis('priority', { mission: 'TESS' }, signal), /unexpected result/);
  assert.equal(fetch.mock.calls[2].arguments[0], '/api/priority');
  response = new Response(null, { status: 503 });
  await assert.rejects(submitAnalysis('image', { image: 'YQ==' }, signal), (error) => /unavailable/.test(analyzeError(error)));
  assert.match(analyzeError(new DOMException('', 'TimeoutError')), /timed out/);
});
