import assert from 'node:assert/strict';
import test from 'node:test';
import { ConnectionTimeout, loginWhenReady } from '../src/services/loginReadiness.js';

function setup(probe = async () => true) {
  const controller = new AbortController();
  let ms = 0;
  const options = { signal: controller.signal, onWaiting() {}, onReady() {} };
  const clock = { now: () => ms, sleep: async pause => { ms += pause; }, probe };
  return { controller, options, clock };
}

test('uses the page-open probe and only retries a confirmed pre-verification outage', async () => {
  const { options, clock } = setup();
  options.initial = Promise.resolve(true);
  let calls = 0;
  const user = await loginWhenReady(async () => {
    if (++calls === 1) throw { status: 503, payload: { code: 'login_not_started' } };
    return 'signed in';
  }, options, clock);
  assert.equal(calls, 2);
  assert.equal(clock.now(), 1000);
  assert.equal(user, 'signed in');
});

test('stops after 90 seconds without sending a password to a sleeping database', async () => {
  const { options, clock } = setup(async () => false);
  await assert.rejects(loginWhenReady(assert.fail, options, clock), ConnectionTimeout);
  assert.equal(clock.now(), 90_000);
});

test('leaving sign-in cancels waiting before credentials are sent', async () => {
  const { controller, options, clock } = setup(async () => false);
  clock.sleep = async () => controller.abort();
  await assert.rejects(loginWhenReady(assert.fail, options, clock), { name: 'AbortError' });
});

test('never retries a rejection, rate limit, ambiguous error or network failure', async () => {
  for (const error of [{ status: 401 }, { status: 429 }, { status: 503 }, new Error('offline')]) {
    const { options, clock } = setup();
    let attempts = 0;
    await assert.rejects(loginWhenReady(async () => {
      attempts++;
      throw error;
    }, options, clock), reason => reason === error);
    assert.equal(attempts, 1);
  }
});
