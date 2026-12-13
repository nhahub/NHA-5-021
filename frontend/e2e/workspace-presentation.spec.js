import { expect } from '@playwright/test';
import { enterDestination, mockCatalog, preview, syntheticCandidate, test, workspaceLink } from './helpers/navigation.js';

test('catalog shows submitted filters and keyboard navigation keeps the exact candidate context', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 850 });
  await mockCatalog(page);
  await preview(page);
  await enterDestination(page, 'Exoplanet Explorer');
  await workspaceLink(page, 'Exoplanet Catalog');
  const form = page.getByRole('form', { name: 'Catalog filters' });
  await form.getByRole('searchbox').fill(syntheticCandidate);
  await form.getByRole('combobox', { name: 'Mission' }).selectOption('Kepler');
  const chips = page.getByRole('list', { name: 'Applied catalog filters' });
  await expect(chips).toHaveCount(0);
  await form.getByRole('button', { name: 'Search' }).press('Enter');
  await expect(chips).toContainText('Mission Kepler');
  await expect(page.getByRole('status').filter({ hasText: '1 record returned' })).toBeAttached();
  await expect(page.getByRole('region', { name: 'Scrollable catalog results' })).toHaveAttribute('tabindex', '0');
  await page.getByRole('link', { name: syntheticCandidate + ', Kepler' }).press('Enter');
  await expect(page).toHaveURL(/mission=Kepler$/);
  const sections = page.getByRole('navigation', { name: 'Candidate measurements' });
  await expect(page.locator('[data-route-transition]')).toHaveCount(0);
  await sections.getByRole('link', { name: 'Transit measurements' }).press('Enter');
  await expect(page.getByRole('region', { name: 'Transit measurements' })).toBeFocused();
  await page.getByRole('link', { name: 'Back to Catalog' }).click();
  await expect(chips).toContainText(syntheticCandidate);
  await form.getByRole('button', { name: 'Reset filters' }).click();
  await expect(chips).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
});

test('dashboard workflow links follow the available results and retain native keyboard focus', async ({ page }) => {
  await preview(page, 'Researcher');
  await enterDestination(page, 'Analytics & Insights');
  await workspaceLink(page, 'Dashboard Builder');
  const workflow = page.getByRole('navigation', { name: 'Dashboard workflow' });
  await expect(workflow.getByRole('link', { name: 'Export' })).toHaveCount(0);
  await page.locator('#builder-file').setInputFiles('e2e/fixtures/basic.csv');
  await workflow.getByRole('link', { name: 'Profile' }).press('Enter');
  await expect(page.getByRole('heading', { name: 'Source dataset overview' })).toBeFocused();
  await workflow.getByRole('link', { name: 'Filter' }).press('Enter');
  await expect(page.getByRole('heading', { name: 'Filters', exact: true })).toBeFocused();
  await page.getByRole('button', { name: 'Generate dashboard', exact: true }).click();
  await workflow.getByRole('link', { name: 'Export' }).press('Enter');
  await expect(page.getByRole('heading', { name: 'Selected cohort and downloads' })).toBeFocused();
});
