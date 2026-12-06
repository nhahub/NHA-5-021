import { readFile } from 'node:fs/promises';
import { expect } from '@playwright/test';
import { enterDestination, preview, test, workspaceLink } from './helpers/navigation.js';

async function openScientificAnalytics(page) {
  await preview(page, 'Researcher');
  await enterDestination(page, 'Analytics & Insights');
  await workspaceLink(page, 'Scientific Analytics');
  await expect(page.getByRole('heading', { name: 'Scientific Analytics', exact: true })).toBeVisible();
  return page.getByRole('region', { name: 'Explore catalog cohorts' });
}

test('Researcher cohort totals reconcile with provenance and release metrics', async ({ page }) => {
  const section = await openScientificAnalytics(page);
  await expect(section.getByRole('status')).toContainText('9,564 selected records');
  await section.getByRole('combobox', { name: 'Mission' }).selectOption('TESS');
  await section.getByRole('combobox', { name: 'Disposition' }).selectOption('CP');
  await section.getByRole('combobox', { name: 'Measurement' }).selectOption({ label: 'Planetary radius' });
  await section.getByRole('combobox', { name: 'Analysis cohort' }).selectOption('screened');
  await expect(section.getByRole('status')).toHaveText('TESS · CP · Planetary radius · 812 selected records');
  await expect(section.getByText(/8,148 mission records · 814 in disposition cohort/)).toBeVisible();
  await expect(section.getByRole('row', { name: 'Missing 2 0.25%' })).toBeVisible();
  await section.getByText('View exact values', { exact: true }).click();
  const counts = await section.getByRole('table', { name: 'Planetary radius distribution (Earth radii)' }).locator('tbody tr').evaluateAll((rows) =>
    rows.map((row) => row.cells[2].textContent));
  expect(counts.slice(0, 2)).toEqual(['0', '21']);
  expect(counts.reduce((total, count) => total + Number(count.replaceAll(',', '')), 0)).toBe(812);
  await expect(section.getByText('pl_rade', { exact: true })).toBeVisible();
  await page.getByRole('tab', { name: 'Research & Provenance' }).click();
  await page.getByText('Repository sources, releases, and SHA-256 checksums').click();
  await expect(page.locator('#analytics-provenance').getByText('Source release 2026-10-01')).toBeVisible();
  await page.getByRole('tab', { name: 'Earth Observation' }).click();
  await expect(page.getByRole('heading', { name: /Historical benchmark.*paired-land-cover-v1/ })).toBeVisible();
  const sentinel = page.getByRole('listitem').filter({ has: page.getByRole('heading', { name: /change-sentinel-v2/ }) });
  await expect(sentinel).toContainText('13.08%');
  await expect(sentinel).toContainText('Water threshold 0.7');
  await expect(page.getByText('13.81%', { exact: true })).toBeVisible();
  await page.getByRole('tab', { name: 'Stellar Photometry' }).click();
  await expect(page.getByText(/served Gold-tier light-curve product is not yet published/)).toHaveCount(1);
});

test('synthetic snapshot exercises an empty measurement and a release with no evaluation', async ({ page }) => {
  const snapshot = JSON.parse(await readFile(new URL('../src/pages/analytics/snapshot.json', import.meta.url), 'utf8'));
  const period = snapshot.catalogs[0].measurements[0].cohorts.all;
  period.missing += period.available.count;
  for (const name of ['available', 'screened']) period[name] = { count: 0, min: null, max: null, bins: period[name].bins.map(() => 0) };
  period.nonpositive = period.aboveMaximum = 0;
  snapshot.earth.modelReleases.releases[0].evaluation = null;
  await page.route('**/snapshot.json?*', (route) => route.fulfill({
    contentType: 'application/javascript', body: 'export default ' + JSON.stringify(snapshot),
  }));
  const section = await openScientificAnalytics(page);
  await section.getByRole('combobox', { name: 'Analysis cohort' }).selectOption('screened');
  await expect(section.getByRole('status')).toContainText('0 selected records');
  await expect(section.getByText('No eligible orbital period values for this cohort. A distribution is unavailable.')).toBeVisible();
  await expect(section.getByRole('figure')).toHaveCount(0);
  await page.getByRole('tab', { name: 'Earth Observation' }).click();
  const sentinel = page.getByRole('listitem').filter({ has: page.getByRole('heading', { name: /change-sentinel-v2/ }) });
  await expect(sentinel).toContainText('No verified evaluation available for this release.');
});

test.describe('Scientific Analytics on a narrow viewport', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

  test('keyboard cohort selection and exact values stay within the viewport', async ({ page }) => {
    const section = await openScientificAnalytics(page);
    const mission = section.getByRole('combobox', { name: 'Mission' });
    const tab = page.getByRole('tab', { name: 'Confirmed Planets' });
    await tab.focus();
    await page.keyboard.press('ArrowRight');
    await expect(page.getByRole('tab', { name: 'Stellar Photometry' })).toBeFocused();
    await page.keyboard.press('Home');
    await expect(page.getByRole('tab', { name: 'Exoplanet Catalogs' })).toBeFocused();
    await page.keyboard.press('Tab');
    for (let step = 0; step < 12; step++) {
      if (await mission.evaluate((element) => element === document.activeElement)) break;
      await page.keyboard.press('Tab');
    }
    await expect(mission).toBeFocused();
    expect(await mission.evaluate((element) => element.matches(':focus-visible') && getComputedStyle(element).outlineStyle !== 'none')).toBe(true);
    await page.keyboard.press('End');
    await expect(section.getByRole('status')).toContainText('TESS · All dispositions');
    await section.getByText('View exact values', { exact: true }).click();
    await expect(section.getByRole('table', { name: 'Orbital period distribution (days)' })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)).toBeLessThanOrEqual(2);
  });
});
