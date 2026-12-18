import { apiFetch } from './api.js';

export const connectionBudget = 90_000;
export class ConnectionTimeout extends Error {}

// Warm up on the first credential edit, never on a passive page view. No polling until the user submits.
export function prepareLogin(signal) {
  return apiFetch('/web/auth/prepare', {
    method: 'POST', credentials: 'omit', cache: 'no-store',
    headers: { 'Content-Type': 'application/json', 'X-NVIP-Request': '1' },
    body: '{}', signal: AbortSignal.any([signal, AbortSignal.timeout(14_000)]),
  }).then(data => data?.ready).catch(() => undefined);
}

function delay(ms, signal) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      signal.removeEventListener('abort', cancel);
      resolve();
    }, ms);
    function cancel() {
      clearTimeout(timer);
      reject(signal.reason);
    }
    signal.addEventListener('abort', cancel, { once: true });
  });
}

// The deadline applies only to connection setup. Never abort and repeat a
// credential request whose outcome is unknown (it may have created a session).
export async function loginWhenReady(submit, { initial, signal, onReady, onWaiting }, {
  probe = prepareLogin, now = () => performance.now(), sleep = delay,
} = {}) {
  const end = now() + connectionBudget;
  const waiting = AbortSignal.any([signal, AbortSignal.timeout(connectionBudget)]);
  function checkTime() {
    signal.throwIfAborted();
    if (waiting.aborted || now() >= end) throw new ConnectionTimeout();
  }
  let ready = await (initial ?? probe(waiting));
  let attempt = 0;
  while (true) {
    checkTime();
    // A missing probe on older deployments still allows the ordinary sign-in.
    if (ready !== false) {
      onReady();
      try {
        return await submit();
      } catch (error) {
        if (error?.status !== 503 || error.payload?.code !== 'login_not_started') throw error;
      }
    }
    checkTime();
    onWaiting();
    const pause = Math.min(1000 * 2 ** attempt++, 5000, end - now());
    try {
      await sleep(pause, waiting);
    } catch (error) {
      checkTime();
      throw error;
    }
    checkTime();
    ready = await probe(waiting);
  }
}
