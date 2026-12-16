import assert from 'node:assert/strict';
import test from 'node:test';
import { initials } from '../src/context/initials.js';

test('profile initials use the first and last names across languages', () => {
  assert.equal(initials('  ada   mary lovelace '), 'AL');
  assert.equal(initials('حسن جبريل'), 'حج');
  assert.equal(initials('Élodie'), 'É');
  assert.equal(initials(''), '?');
});
