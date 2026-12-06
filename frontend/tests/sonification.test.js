import assert from 'node:assert/strict';
import test from 'node:test';
import { audibleFrequency, audioSampleLimit, prepareSequence } from '../src/pages/exoplanets/lightCurves/sonification.js';

test('bounded pitch is monotonic, stable for identical or constant readings, and responds to the settings', () => {
  const frequencies = [1, 2, 3, 3].map((value) => audibleFrequency(value, 1, 3, 330, 12));
  assert.ok(frequencies[0] < frequencies[1] && frequencies[1] < frequencies[2]);
  assert.equal(frequencies[2], frequencies[3]);
  assert.deepEqual([3, 2, 1].map((value) => audibleFrequency(value, 1, 3, 330, 12)), frequencies.slice(0, 3).reverse());
  assert.equal(audibleFrequency(1, 1, 1, 440, 18), 440);
  assert.equal(audibleFrequency(Infinity, 1, 3, 330, 12), null);
  assert.equal(audibleFrequency(0, -Number.MAX_VALUE, Number.MAX_VALUE, 330, 18), 330);
  assert.ok(audibleFrequency(3, 1, 3, 330, 18) > frequencies[2]);
  assert.ok(audibleFrequency(3, 1, 3, 440, 12) > frequencies[2]);
});

test('time and phase ordering is stable, and cadence and invalid measurements produce explicit silence', () => {
  const input = [{ x: 30, y: 4 }, { x: 1, y: 2 }, { x: 0, y: 1 }, { x: 2, y: 3 }, { x: NaN, y: 10 }];
  assert.deepEqual(prepareSequence(input).samples.map((point) => point?.x ?? null), [0, 1, 2, null, 30]);
  const folded = [{ x: .4, y: 4 }, { x: -.1, y: 2 }, { x: .1, y: NaN }, { x: -.1, y: 1 }, { x: .2, y: 3 }];
  assert.deepEqual(prepareSequence(folded, { phase: true }).samples.map((point) => point?.y ?? null), [2, 1, null, 3, 4]);
  assert.equal(prepareSequence([{ x: 0, y: Infinity }]), null);
});

test('large sequences sample real points and keep the clock bounded without altering the source', () => {
  const points = Array.from({ length: 5000 }, (_, x) => ({ x, y: x === 2500 ? NaN : x }));
  const plan = prepareSequence(points);
  assert.ok(plan.samples.length <= audioSampleLimit);
  assert.equal(plan.samples[0], points[0]);
  assert.equal(plan.samples.at(-1), points.at(-1));
  assert.equal(plan.observations, 4999);
  assert.equal(plan.rests, 1);
  assert.equal(points.length, 5000);
});
