import { expect } from '@playwright/test';
import { openBuilder, test, workspaceLink } from './helpers/navigation.js';
import { button, cohort, correlation, download, editor, generate, kepler, manager, saveChart, stat, upload } from './helpers/dashboard.js';
import { holdNextDatasetReply, observeDatasetWorker } from './helpers/worker.js';

test('10 replacement, clear and navigation dispose of the dashboard workspace', async ({ page }) => {
  await openBuilder(page);
  await upload(page);
  await generate(page);
  const histogram = await editor(page, /Numeric histogram/);
  await histogram.getByLabel('Chart title').fill('Before replacement');
  await saveChart(page, histogram);
  await kepler(page);
  await cohort(page, 3);
  await upload(page, 'quality.csv');
  await expect(page.getByRole('group', { name: 'Condition 1' })).toHaveCount(0);
  await expect(manager(page)).toHaveCount(0);
  await generate(page);
  await expect(manager(page)).not.toContainText('Before replacement');
  await cohort(page, 5, 5, null);
  await button(page, 'Clear dataset').click();
  await expect(page.getByLabel('Choose or drop a CSV or Parquet file')).toBeFocused();
  await expect(button(page, 'Generate dashboard')).toBeDisabled();
  await expect(manager(page)).toHaveCount(0);
  await upload(page);
  await generate(page);
  await workspaceLink(page, 'Scientific Analytics');
  await expect(page.getByRole('heading', { name: 'Scientific Analytics' })).toBeVisible();
  await workspaceLink(page, 'Dashboard Builder');
  await expect(page.getByRole('heading', { name: 'Intelligent Dashboard Builder' })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Source dataset overview' })).toHaveCount(0);
  await expect(button(page, 'Generate dashboard')).toBeDisabled();
});

test('10 leaving for a pending route immediately releases the uploaded dataset', async ({ page }) => {
  let release;
  const pending = new Promise((resolve) => { release = resolve; });
  await page.route('**/ExplorationPages.jsx*', async (route) => {
    await pending;
    await route.continue();
  });
  await openBuilder(page);
  await upload(page);
  await generate(page);
  try {
    const lazyRequest = page.waitForRequest('**/ExplorationPages.jsx*');
    await workspaceLink(page, 'Behind the Science');
    await lazyRequest;
    await expect(page).toHaveURL(/\/methodology$/);
    // The pending page deliberately covers its controls. Browser Back stays
    // available during that wait and must open a fresh, empty builder.
    await page.goBack();
    await expect(page).toHaveURL(/\/analytics\/builder$/);
    await expect(page.getByRole('heading', { name: 'Intelligent Dashboard Builder' })).toBeVisible();
    await expect(page.getByRole('region', { name: 'Source dataset overview' })).toHaveCount(0);
    await expect(button(page, 'Generate dashboard')).toBeDisabled();
  } finally {
    release();
  }
});

test('10 an obsolete real worker reply cannot overwrite a replacement dataset', async ({ page }) => {
  await observeDatasetWorker(page);
  await openBuilder(page);
  await upload(page);
  const reply = await holdNextDatasetReply(page);
  await button(page, 'Generate dashboard').click();
  await reply.wait();
  await upload(page, 'quality.csv');
  await generate(page);
  await stat(page, 'period', { Valid: 4, Mean: 30 });
  await reply.release();
  await expect(page.getByRole('region', { name: 'Source dataset overview' })).toContainText('quality.csv');
  await expect(page.getByRole('table', { name: 'Numeric summaries by active column' })).not.toContainText('orbital_period');
  await stat(page, 'period', { Valid: 4, Mean: 30 });
});

test('10 Researcher analytics and exports are reproducible across route visits', async ({ page }, info) => {
  const exports = {};
  for (const visit of ['first', 'second']) {
    await openBuilder(page);
    await upload(page);
    await generate(page);
    await kepler(page);
    await cohort(page, 3);
    await stat(page, 'orbital_period', { Mean: 30, Median: 30, 'Sample variance': 400, 'Sample SD': 20 });
    await stat(page, 'planet_radius', { Mean: 4, 'Sample variance': 4 });
    await correlation(page, 'orbital_period', 'planet_radius', 3, 1);
    await expect(page.getByText(/Quartiles interpolate/)).toHaveCount(1);
    const csv = await download(page, button(page, 'Download selected CSV'), info, visit + '.csv');
    const json = await download(page, button(page, 'Download configuration JSON'), info, visit + '.json');
    const png = await download(page, button(page, 'Download chart PNG').first(), info, visit + '.png');
    expect(png.bytes.subarray(0, 8).toString('hex')).toBe('89504e470d0a1a0a');
    exports[visit] = [csv.bytes.toString('utf8'), JSON.parse(json.bytes.toString('utf8'))];
  }
  expect(exports.first).toEqual(exports.second);
});

test('dashboard data stays off the network and out of persistent browser storage', async ({ page, context }, info) => {
  await openBuilder(page);
  const requests = [];
  context.on('request', (request) => requests.push({
    url: request.url(), method: request.method(), kind: request.resourceType(),
    body: (request.postDataBuffer() ?? Buffer.alloc(0)).toString('utf8'),
  }));
  const sockets = [];
  page.on('websocket', (socket) => socket.on('framesent', ({ payload }) => sockets.push(String(payload))));
  const snapshot = () => page.evaluate(async () => ({
    local: { ...localStorage }, session: { ...sessionStorage },
    databases: await indexedDB.databases(), caches: await caches.keys(),
  }));
  const before = await snapshot();
  const cookies = await context.cookies();
  const marker = 'SYNTHETIC-PRIVATE-08T';
  await upload(page, {
    name: marker + '.csv', mimeType: 'text/csv',
    buffer: Buffer.from('private_identifier,score,group\n' + marker + ',101,A\nB02,133,B\nA03,149,A\nA04,187,A\n'),
  });
  await generate(page);
  await button(page, 'Add condition').click();
  const filter = page.getByRole('group', { name: 'Condition 1' });
  await filter.getByRole('combobox', { name: 'Column', exact: true }).selectOption('column-3');
  await button(filter, 'Find categories').click();
  await filter.getByRole('checkbox', { name: '"A"' }).check();
  await cohort(page, 3, 4);
  const csv = await download(page, button(page, 'Download selected CSV'), info);
  expect(csv.bytes.toString('utf8')).toContain(marker);
  await download(page, button(page, 'Download configuration JSON'), info);
  await download(page, button(page, 'Download chart PNG').first(), info);
  expect(await snapshot()).toEqual(before);
  expect(await context.cookies()).toEqual(cookies);
  const origin = new URL(page.url()).origin;
  for (const request of requests) {
    const url = new URL(request.url);
    expect(request.method).toBe('GET');
    expect(request.body).toBe('');
    expect(url.origin).toBe(origin);
    expect(url.pathname).not.toMatch(/^\/api\//);
    expect(request.url).not.toContain(marker);
  }
  expect(sockets).toEqual([]);
  expect(page.url()).not.toContain(marker);
  await info.attach('network-and-storage-observations', {
    body: JSON.stringify({ requests, sentWebSocketFrames: sockets, storageUnchanged: true }, null, 2),
    contentType: 'application/json',
  });
});
