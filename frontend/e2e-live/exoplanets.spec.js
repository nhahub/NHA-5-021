import { expect, test } from '@playwright/test';
import { downloadBytes, openWorkspace } from './browser.js';

const catalog = '/exoplanets/catalog';
const candidate = 'TOI-700.02';
const analysis = '/exoplanets/ai-lab';

test('live catalog filters, exact navigation, missing fields and invalid candidate links', async ({ page }) => {
  await openWorkspace(page, catalog);
  const form = page.getByRole('form', { name: 'Catalog filters' });
  await form.getByRole('combobox', { name: 'Mission' }).selectOption('TESS');
  await form.getByRole('combobox', { name: 'Research priority' }).selectOption('high priority');
  await form.getByRole('button', { name: 'Search' }).click();
  const table = page.getByRole('table', { name: 'Catalog results' });
  await expect(table).toBeVisible();
  const rows = table.locator('tbody tr');
  await expect(rows.first()).toContainText('TESS');
  for (const row of await rows.all()) await expect(row).toContainText('high priority');
  await form.getByRole('searchbox').fill('NVIP-NO-MATCH-10-1');
  await form.getByRole('button', { name: 'Search' }).click();
  await expect(page.getByRole('heading', { name: 'No matching records returned' })).toBeVisible();
  await form.getByRole('searchbox').fill(candidate);
  await form.getByRole('button', { name: 'Search' }).click();
  await table.getByRole('link', { name: candidate + ', TESS', exact: true }).click();
  await expect(page).toHaveURL(/\/TOI-700\.02\?mission=TESS$/);
  await expect(page.getByRole('heading', { name: candidate })).toBeVisible();
  await expect(page.getByText('Source disposition', { exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'AI Analysis Lab' }).last()).toHaveAttribute('href', /mission=TESS/);
  const source = await page.request.get('/api/catalog', { params: { mission: 'TESS' } });
  const { results } = await source.json();
  const missing = results.find((row) => row.period_days == null || row.duration_hr == null || row.depth_ppm == null ||
    row.planet_radius == null || row.insolation == null || row.magnitude == null);
  expect(missing, 'A released record with a missing displayed measurement').toBeTruthy();
  await openWorkspace(page, catalog + '/' + missing.id + '?mission=TESS');
  await expect(page.getByRole('img', { name: 'Unavailable' }).first()).toBeVisible();
  await openWorkspace(page, catalog + '/invalid!id?mission=TESS');
  await expect(page.getByRole('heading', { name: 'Invalid candidate link' })).toBeVisible();
});

test('catalog loading and transport failure recover to the real backend', async ({ page }) => {
  let release;
  const gate = new Promise((resolve) => { release = resolve; });
  const pattern = '**/api/catalog*';
  await page.route(pattern, async (route) => {
    await gate;
    await route.abort('connectionfailed');
  });
  try {
    await openWorkspace(page, catalog);
    await expect(page.getByText('Loading catalog results…')).toBeVisible();
  } finally {
    release();
  }
  await expect(page.getByRole('alert')).toBeVisible();
  await page.unroute(pattern);
  await page.getByRole('button', { name: 'Try again' }).click();
  await expect(page.getByRole('table', { name: 'Catalog results' })).toBeVisible();
});

test('catalog-prefilled tabular inference, validation, restoration and JSON export', async ({ page }) => {
  await openWorkspace(page, analysis + '?id=' + candidate + '&mission=TESS');
  const period = page.getByRole('textbox', { name: 'Orbital period (days)' });
  await expect(period).toHaveValue(/^[0-9]+\.?[0-9]*$/);
  const original = await period.inputValue();
  await period.fill('-1');
  await page.getByRole('button', { name: 'Analyze features' }).click();
  await expect(page.getByRole('alert')).toContainText('Review the highlighted measurements');
  await page.getByRole('button', { name: 'Restore catalog values' }).click();
  await expect(period).toHaveValue(original);
  const reply = page.waitForResponse((response) => response.url().endsWith('/api/classify/tabular') && response.request().method() === 'POST');
  await page.getByRole('button', { name: 'Analyze features' }).click();
  expect((await reply).status()).toBe(200);
  await expect(page.getByRole('heading', { name: 'Analysis result' })).toBeVisible();
  await expect(page.getByRole('status').filter({ hasText: 'Analysis complete.' })).toContainText(/transit|false positive/i);
  const exported = JSON.parse((await downloadBytes(page, page.getByRole('button', { name: 'Download analysis JSON' }))).toString());
  expect(exported).toMatchObject({
    analysis: 'tabular', input_origin: 'catalog-derived', submitted_input: { mission: 'TESS', period_days: Number(original) },
    result: { model: 'rbf_svm', score_type: 'uncalibrated decision margin' },
  });
  expect(Number.isFinite(exported.result.decision_score)).toBe(true);
  await expect(page.getByText(/Reference context: TESS TOI-700\.02/)).toContainText('Source disposition:');
  await expect(page.getByText(/does not measure probability/i).first()).toBeVisible();
});

test('image inference and research prioritization both reach their own endpoints', async ({ page }) => {
  await openWorkspace(page, analysis);
  await page.getByRole('button', { name: 'Light Curve Image Classification' }).click();
  const file = page.getByLabel('Choose or drop a canonical PNG');
  await file.setInputFiles({ name: 'invalid.png', mimeType: 'image/png', buffer: Buffer.from('not a PNG') });
  await expect(page.getByRole('alert')).toBeVisible();
  await page.getByRole('button', { name: 'Planet A' }).click();
  const imageReply = page.waitForResponse((response) => response.url().endsWith('/api/classify/image'));
  await page.getByRole('button', { name: 'Analyze image' }).click();
  expect((await imageReply).status()).toBe(200);
  await expect(page.getByRole('heading', { name: 'Analysis result' })).toBeVisible();
  const image = JSON.parse((await downloadBytes(page, page.getByRole('button', { name: 'Download analysis JSON' }))).toString());
  expect(image.analysis).toBe('image');
  expect(Number.isFinite(image.result.decision_score)).toBe(true);

  await page.getByRole('button', { name: 'Research Prioritization', exact: true }).click();
  await page.getByRole('combobox', { name: 'Mission' }).selectOption('Kepler');
  await page.getByRole('textbox', { name: /Planetary radius/ }).fill('1.2');
  await page.getByRole('textbox', { name: /Insolation/ }).fill('1');
  await page.getByRole('textbox', { name: /Transit depth/ }).fill('600');
  await page.getByRole('textbox', { name: /Host magnitude/ }).fill('11');
  const priorityReply = page.waitForResponse((response) => response.url().endsWith('/api/priority'));
  await page.getByRole('button', { name: 'Analyze priority' }).click();
  expect((await priorityReply).status()).toBe(200);
  await expect(page.getByRole('heading', { name: 'Rubric components' })).toBeVisible();
  await expect(page.getByRole('status').filter({ hasText: 'Analysis complete.' })).toContainText('high priority');
  const scored = JSON.parse((await downloadBytes(page, page.getByRole('button', { name: 'Download analysis JSON' }))).toString());
  expect(scored).toMatchObject({ analysis: 'priority', result: { method: 'priority-rubric-v1', priority: 'high priority' } });
  await expect(page.getByText(/does not estimate habitability/i).first()).toBeVisible();
});
