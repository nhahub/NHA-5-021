import { expect } from '@playwright/test';
import { enterDestination, preview, test, workspaceLink } from './helpers/navigation.js';

for (const [role, width] of [['Explorer', 390], ['Researcher', 1440]]) {
  test(`${role} methodology keeps contextual navigation and section history`, async ({ page }) => {
    await page.setViewportSize({ width, height: 850 });
    await preview(page, role);
    await enterDestination(page, 'Exoplanet Explorer');
    await workspaceLink(page, 'Behind the Science');
    await expect(page).toHaveURL(/\/methodology$/);
    await expect(page.getByRole('navigation', { name: 'Breadcrumb' }).getByText('Behind the Science')).toHaveAttribute('aria-current', 'page');
    await expect(page.locator('[data-route-transition]')).toHaveCount(0);
    await page.getByRole('link', { name: 'Data Engineering Pipeline', exact: true }).press('Enter');
    await expect(page.getByRole('region', { name: 'Data Engineering Pipeline' })).toBeFocused();
    await page.goBack();
    await expect(page).toHaveURL(/\/methodology$/);
    await page.goBack();
    await expect(page).toHaveURL(/\/exoplanets\/catalog$/);
    await page.goForward();
    await expect(page).toHaveURL(/\/methodology$/);
  });
}

test('public navigation opens a keyboard-ready architecture with honest service states', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'About' }).click();
  await expect(page).toHaveURL(/\/methodology$/);
  await expect(page.getByRole('heading', { level: 1, name: 'Behind the Science' })).toBeVisible();
  await expect(page.locator('.methods-overview-counts').getByText('9,564', { exact: true })).toBeVisible();
  await page.getByRole('link', { name: 'System Architecture', exact: true }).click();
  const architecture = page.getByRole('region', { name: 'System Architecture', exact: true });
  await expect(architecture).toBeFocused();
  const legend = architecture.locator('dl').first();
  for (const label of ['Verified artifact', 'Configured service', 'Runtime dependent', 'Incomplete or roadmap']) {
    await expect(legend).toContainText(label);
  }
  const node = architecture.getByRole('button', { name: /Python scientific API/ });
  await node.click();
  await expect(node).toHaveAttribute('aria-pressed', 'true');
  const detail = architecture.getByRole('region', { name: 'Selected architecture component' });
  await expect(detail).toContainText('Configured service');
  await architecture.getByRole('button', { name: /Azure App Service/ }).click();
  await expect(detail).toContainText('GitHub Actions builds the frontend');
  await architecture.getByRole('button', { name: /Light-curve Gold/ }).click();
  await expect(detail).toContainText('Incomplete or roadmap');
  await architecture.getByText('Read the full architecture as text').click();
  await expect(architecture.getByText('User CSV and Parquet files stay in browser Web Workers', { exact: false })).toBeVisible();
  const protectedLink = page.getByRole('link', { name: 'Explore Scientific Analytics' });
  await protectedLink.click();
  await expect(page).toHaveURL(/\/login$/);
});

test('pipeline and searchable catalog distinguish entities and unavailable products', async ({ page }) => {
  await page.goto('/methodology#data-pipeline');
  const pipeline = page.getByRole('region', { name: 'Data Engineering Pipeline' });
  await expect(pipeline).toBeFocused();
  const domain = pipeline.getByRole('combobox', { name: 'Pipeline domain' });
  const detail = pipeline.getByRole('region', { name: 'Selected pipeline stage' });
  await domain.selectOption({ label: 'Light curves' });
  await pipeline.getByRole('button', { name: /^Gold/ }).click();
  await expect(detail).toContainText('Gold light-curve product incomplete');
  await expect(detail).toContainText('light-curve Gold serving directory is currently empty');
  await expect(pipeline.getByText('17,594', { exact: true })).toBeVisible();
  await expect(pipeline.getByText('1,231', { exact: true })).toBeVisible();
  await expect(pipeline.getByText('87', { exact: true })).toBeVisible();
  await expect(pipeline.getByText('27', { exact: true })).toBeVisible();
  await domain.selectOption({ label: 'Earth Observation imagery' });
  await pipeline.getByRole('button', { name: /^Gold/ }).click();
  await expect(detail).toContainText('Curated pair and quality indexes');
  await domain.selectOption({ label: 'Scientific literature' });
  await pipeline.getByRole('button', { name: /^Downstream/ }).click();
  await expect(detail).toContainText('Research Center services');
  await expect(detail).toContainText('Crossref /api/research/papers lookup');
  await pipeline.getByText('Read all domain pipelines as text').click();
  await expect(pipeline.getByRole('heading', { name: 'Exoplanet catalogs' })).toBeVisible();

  const catalog = page.getByRole('region', { name: 'Scientific Data & Databases' });
  await catalog.getByRole('combobox', { name: 'Dataset domain' }).selectOption('Exoplanets');
  await catalog.getByRole('combobox', { name: 'File format' }).selectOption('CSV');
  await expect(catalog.getByRole('status')).toContainText('2 of 12 datasets');
  await catalog.getByRole('searchbox', { name: 'Search datasets' }).fill('tess pl_trandep');
  const result = catalog.getByRole('article').filter({ has: page.getByRole('heading', { name: 'TESS mission catalog' }) });
  await expect(result).toBeVisible();
  await expect(result).toContainText('8,148');
  await result.getByText('Fields and provenance').click();
  await expect(result).toContainText('pl_trandep (ppm)');
  await catalog.getByRole('searchbox').fill('no-match-123');
  await expect(catalog.getByRole('status')).toHaveText('No datasets match the current filters.');
  await catalog.getByRole('button', { name: 'Clear dataset filters' }).click();
  await expect(catalog.getByRole('status')).toContainText('12 of 12 datasets');
});

test('preview roles share metrics and status, and Researcher has extra references', async ({ page }) => {
  const summaries = [];
  for (const role of ['Explorer', 'Researcher']) {
    await preview(page, role);
    await workspaceLink(page, 'Behind the Science');
    const toc = page.getByRole('navigation', { name: 'Behind the Science sections' });
    await toc.getByRole('link', { name: 'AI & Scientific Methodology' }).click();
    const evaluations = page.getByRole('table', { name: 'Offline DynamicEarthNet test evidence by release' });
    await expect(evaluations.getByRole('row', { name: /paired-land-cover-v1/ })).toContainText('13.81%');
    await expect(evaluations.getByRole('row', { name: /change-sentinel-v2/ })).toContainText('13.08%');
    summaries.push(await evaluations.getByRole('row').allTextContents());
    await expect(page.getByText(/group[s]? mission and star/)).toHaveCount(role === 'Researcher' ? 1 : 0);
    await toc.getByRole('link', { name: 'Validation & Scientific Integrity' }).click();
    const integrity = page.getByRole('region', { name: 'Validation & Scientific Integrity' });
    await expect(integrity).toBeFocused();
    await expect(integrity).toContainText('Catalog cohorts keep candidates and false positives distinct');
    await expect(integrity).toContainText('browser Web Workers without transmitting uploaded user datasets to any server');
    await expect(integrity.getByRole('heading', { name: 'Reproduce the scientific snapshot' })).toHaveCount(role === 'Researcher' ? 1 : 0);
    await page.getByRole('link', { name: 'Explore Scientific Analytics' }).click();
    if (role === 'Explorer') {
      await expect(page.getByRole('dialog')).toContainText('Analytics & Insights requires a Researcher account.');
    } else {
      await expect(page.getByRole('heading', { level: 1, name: 'Scientific Analytics' })).toBeVisible();
    }
  }
  expect(summaries[0]).toEqual(summaries[1]);
});

test.describe('narrow methodology', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

  test('architecture supports keyboard operation and responsive flow', async ({ page }) => {
    await page.goto('/methodology#system-architecture');
    const architecture = page.getByRole('region', { name: 'System Architecture', exact: true });
    await expect(architecture).toBeFocused();
    await page.keyboard.press('Tab');
    await page.keyboard.press('Tab');
    const node = architecture.getByRole('button', { name: /Deterministic snapshot builder/ });
    await expect(node).toBeFocused();
    expect(await node.evaluate((element) => element.matches(':focus-visible'))).toBe(true);
    await page.keyboard.press('Enter');
    await expect(architecture.getByRole('region', { name: 'Selected architecture component' })).toContainText('bounded cohort statistics');
    await expect(architecture.getByText('Read the full architecture as text')).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(2);
  });
});
