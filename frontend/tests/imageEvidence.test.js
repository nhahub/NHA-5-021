import assert from 'node:assert/strict';
import test from 'node:test';
import { validateResult } from '../src/pages/exoplanets/aiLab/validation.js';
import { referenceComparison } from '../src/pages/exoplanets/aiLab/contracts.js';

test('inconclusive image results retain their reason and do not count as catalog disagreements', () => {
  const response = { classification: 'inconclusive', model: 'rbf_svm', score_type: 'uncalibrated decision margin',
    decision_score: 0.6, review_reason: 'Central dip unresolved.' };
  assert.deepEqual(validateResult('image', response), response);
  assert.throws(() => validateResult('tabular', response));
  assert.throws(() => validateResult('image', { ...response, review_reason: '' }));
  assert.equal(referenceComparison('planet', response.classification), 'Insufficient evidence for a reference comparison');
});
