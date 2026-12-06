import { readFile } from 'node:fs/promises';
import { expect, test } from '@playwright/test';

const tabular = { mission: 'Kepler', period_days: 9.488, duration_hr: 2.9575, depth_ppm: 615.8 };
const priority = { mission: 'Kepler', planet_radius: 1.2, insolation: 1, depth_ppm: 600, magnitude: 11 };
const classification = /^(planet-like transit|likely false positive)$/;

async function body(response, status) {
  expect(response.status()).toBe(status);
  expect(response.headers()['content-type']).toContain('application/json');
  return response.json();
}

test('localhost health, evaluation manifest, bounded catalog and missing routes', async ({ request }) => {
  const health = await body(await request.get('/api/health'), 200);
  const manifest = await body(await request.get('/api/metrics'), 200);
  expect(health).toMatchObject({ status: 'ok', version: manifest.version, models: ['tabular', 'visual'] });
  expect(manifest.version).toBe('nvip-exoplanet-demo-v1');
  expect(manifest.models.tabular.test.n).toBe(2018);
  expect(manifest.models.visual.test.n).toBe(40);
  const search = await body(await request.get('/api/catalog', { params: { mission: 'TESS', priority: 'high priority' } }), 200);
  expect(search.results.length).toBeGreaterThan(0);
  expect(search.results.length).toBeLessThanOrEqual(40);
  for (const row of search.results) expect(row).toMatchObject({ mission: 'TESS', priority: 'high priority' });
  const { results } = await body(await request.get('/api/catalog', { params: { q: 'TOI-700.02', mission: 'TESS' } }), 200);
  expect(results.filter(({ id }) => id === 'TOI-700.02')).toHaveLength(1);
  expect(await body(await request.get('/api/catalog?q=TOI-700.02&mission=Kepler'), 200)).toEqual({ results: [] });
  expect(await body(await request.get('/api/catalog?q=NVIP-NO-MATCH-10-1'), 200)).toEqual({ results: [] });
  expect(await body(await request.get('/api/nvip-missing-route'), 404)).toHaveProperty('error');
});

test('localhost exoplanet endpoints run actual inference and reject invalid requests', async ({ request }) => {
  const png = await readFile(new URL('../../AI/static/examples/planet.png', import.meta.url));
  for (const [path, input] of [['/api/classify/tabular', tabular], ['/api/classify/image', { image: png.toString('base64') }]]) {
    const result = await body(await request.post(path, { data: input }), 200);
    expect(result.classification).toMatch(classification);
    expect(result.model).toBe('rbf_svm');
    expect(result.score_type).toBe('uncalibrated decision margin');
    expect(Number.isFinite(result.decision_score)).toBe(true);
    expect(await body(await request.post(path, { data: {} }), 400)).toHaveProperty('error');
  }
  const result = await body(await request.post('/api/priority', { data: priority }), 200);
  expect(result).toMatchObject({ priority: 'high priority', method: 'priority-rubric-v1', evidence_coverage: 1 });
  expect(result.score).toBeGreaterThanOrEqual(60);
  expect(result.score).toBeLessThanOrEqual(100);
  const partial = await body(await request.post('/api/priority', { data: { mission: 'TESS' } }), 200);
  expect(partial.priority).toBe('insufficient evidence');
  for (const [path, data] of [
    ['/api/classify/tabular', { ...tabular, period_days: -1 }],
    ['/api/classify/image', { image: 'invalid!' }],
    ['/api/priority', {}],
    ['/api/priority', { ...priority, mission: 'Unknown' }],
  ]) expect(await body(await request.post(path, { data }), 400)).toHaveProperty('error');
  expect((await request.post('/api/classify/tabular', { data: 'text' })).status()).toBe(415);
  expect((await request.post('/api/classify/tabular')).status()).toBe(413);
});
