import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { createInterface } from 'node:readline';
import { once } from 'node:events';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { route } from '../src/worker.mjs';

const python = process.env.NVIP_TEST_PYTHON;
const directory = fileURLToPath(new URL('../../', import.meta.url));
const asset = name => readFile(new URL('../../AI/static/examples/' + name, import.meta.url));
const origin = 'https://pilot.example.test';
const remote = 'https://nvip-fixture.azurewebsites.net';
const models = ['planet-like transit', 'likely false positive'];

test('Worker reaches the native classification, satellite and signed guide routes', {
  skip: !python && 'Set NVIP_TEST_PYTHON to a Python with the native model dependencies',
  timeout: 90000,
}, async t => {
  const secret = randomBytes(32).toString('hex');
  const program = [
    'from AI.pilot_server import PilotServer, load_satellite_model',
    'with PilotServer(("127.0.0.1", 0), load_satellite_model()) as server:',
    '    print(server.server_port, flush=True)',
    '    server.serve_forever()',
  ].join('\n');
  const child = spawn(python, ['-Bu', '-c', program], {
    cwd: directory, env: { ...process.env, NVIP_STAGING_EDGE_SECRET: secret },
    stdio: ['ignore', 'pipe', 'inherit'], windowsHide: true,
  });
  const exited = once(child, 'exit');
  t.after(async () => { if (child.exitCode === null) child.kill(); await exited; });
  const lines = createInterface({ input: child.stdout });
  const ready = await Promise.race([
    once(lines, 'line').then(([s]) => Number(s)),
    exited.then(() => { throw Error('Native server exited before becoming ready'); }),
  ]);
  assert.ok(Number.isInteger(ready) && ready > 0);
  const transport = globalThis.fetch;
  const direct = await transport('http://127.0.0.1:' + ready + '/api/metrics');
  assert.equal(direct.status, 401);
  await direct.arrayBuffer();
  t.mock.method(globalThis, 'fetch', (address, init) => {
    const url = new URL(address);
    assert.equal(url.origin, remote);
    return transport(new URL(url.pathname + url.search, 'http://127.0.0.1:' + ready), init);
  });
  const env = { PUBLIC_ORIGIN: origin, INFERENCE_ORIGIN: remote, INFERENCE_SECRET: secret,
    SCIENCE_LIMIT: { limit: async () => ({ success: true }) } };
  const provider = async () => ({ status: 200, data: {
    user: { id: 'native-fixture', emailVerified: true },
    session: { userId: 'native-fixture', createdAt: '2025-01-01', expiresAt: '2099-01-01' },
  } });
  const sql = async stmt => {
    if (stmt.includes('password_changed')) return [{ changed: null }];
    if (stmt.includes('WHERE auth_subject=')) return [{ user_id: 'fixture', active: true, role: 'researcher' }];
    throw Error('Unexpected database call in native smoke test');
  };
  async function post(path, data) {
    const form = data instanceof FormData;
    const headers = { Origin: origin, Cookie: '__Host-nvip_staging=local-fixture' };
    if (!form) headers['Content-Type'] = 'application/json';
    const request = new Request(origin + path, { method: 'POST', headers, body: form ? data : JSON.stringify(data) });
    const response = await route(request, env, { provider, sql });
    const result = await response.json();
    assert.equal(response.status, 200, path + ': ' + (result.error || response.status));
    return result;
  }
  const numeric = await post('/api/classify/tabular', { mission:'Kepler', period_days:9.488, duration_hr:2.9575, depth_ppm:615.8 });
  assert.ok(models.includes(numeric.classification));
  const picture = await post('/api/classify/image', { image:(await asset('planet.png')).toString('base64') });
  assert.ok(models.includes(picture.classification));
  const navigation = await post('/api/assistant/ask', { tool:'navigate', question:'Where is the catalog?', language:'en' });
  assert.equal(navigation.route_key, 'catalog');
  const pair = new FormData();
  for (const [role, name] of [['before','satellite-2018.jpg'], ['after','satellite-2019.jpg']]) {
    pair.set(role, new Blob([await asset(name)], {type:'image/jpeg'}), name);
  }
  const change = await post('/api/v1/images/predict-change?previews=1', pair);
  assert.match(change.model_sha256, /^[a-f0-9]{64}$/);
  assert.match(change.overlay_png, /^data:image\/png;base64,/);
  assert.ok(change.valid_pixels > 0);
  for (const key of ['vegetation_gain','vegetation_loss']) assert.ok(Number.isInteger(change.changes[key].pixels));
  if (process.env.NVIP_TEST_REPORT) {
    const summary = { environment:'Worker route and loopback Python server, real model artifacts, local identity fixture',
      tabular:numeric.classification, visual:picture.classification, navigation:navigation.route_key,
      satellite:{hash:change.model_sha256,valid_pixels:change.valid_pixels,gain:change.changes.vegetation_gain.pixels,
        loss:change.changes.vegetation_loss.pixels,inconclusive_reason:change.inconclusive_reason ?? null} };
    await writeFile(process.env.NVIP_TEST_REPORT, JSON.stringify(summary,null,2)+'\n');
  }
});
