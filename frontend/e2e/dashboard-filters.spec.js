import { expect } from '@playwright/test';
import { openBuilder, test } from './helpers/navigation.js';
import { button, cohort, condition, correlation, generate, kepler, previewRows, setInterpretation, stat, upload } from './helpers/dashboard.js';

test.beforeEach(async ({ page }) => openBuilder(page));

test('01 categorical filtering recalculates statistics and preserves source rows', async ({ page }) => {
  await upload(page);
  const original = await previewRows(page, true);
  await generate(page);
  await kepler(page);
  await cohort(page, 3);
  expect((await previewRows(page)).map((row) => row.slice(1, 4))).toEqual([
    ['001', 'Kepler', '10'], ['003', 'Kepler', '30'], ['005', 'Kepler', '50'],
  ]);
  await stat(page, 'orbital_period', { Mean: 30, Median: 30, 'Sample variance': 400, 'Sample SD': 20 });
  await stat(page, 'planet_radius', { Mean: 4, 'Sample variance': 4 });
  await correlation(page, 'orbital_period', 'planet_radius', 3, 1);
  expect(await previewRows(page, true)).toEqual(original);
});

test('02 numeric ranges combine with categories and reject invalid boundaries', async ({ page }) => {
  await upload(page);
  await generate(page);
  await kepler(page);
  const range = await condition(page, 'column-3', 'range', 2);
  const min = range.getByLabel('Minimum');
  const max = range.getByLabel('Maximum');
  await min.fill('30');
  await max.fill('50');
  await cohort(page, 2);
  expect((await previewRows(page)).map((row) => row[1])).toEqual(['003', '005']);
  await stat(page, 'orbital_period', { Mean: 40, Median: 40, 'Sample variance': 200, 'Sample SD': 14.14213562 });
  await stat(page, 'planet_radius', { Mean: 5, 'Sample variance': 2 });
  await correlation(page, 'orbital_period', 'planet_radius', 2, 'Unavailable');
  await max.clear();
  await cohort(page, 2);
  await min.clear();
  await max.fill('30');
  await cohort(page, 2);
  expect((await previewRows(page)).map((row) => row[1])).toEqual(['001', '003']);
  for (const value of ['bad boundary', 'Infinity', '1e309']) {
    await min.fill(value);
    await button(page, 'Apply filters').click();
    await expect(page.getByRole('alert')).toContainText('Enter a valid finite number');
    await expect(page.getByRole('region', { name: 'Selected cohort and downloads' })).toHaveCount(0);
  }
  await min.fill('40');
  await button(page, 'Apply filters').click();
  await expect(page.getByRole('alert')).toContainText('minimum must be at or below the maximum');
  await min.clear();
  await max.clear();
  await button(page, 'Apply filters').click();
  await expect(page.getByRole('alert')).toContainText('Enter at least one bound');
});

test('03 Boolean, inclusive dates, OR, empty results, reset and zoned instants', async ({ page }) => {
  await upload(page);
  await generate(page);
  const bool = await condition(page, 'column-5', 'values');
  await bool.getByRole('checkbox', { name: 'true' }).check();
  await cohort(page, 3);
  await bool.getByRole('checkbox', { name: 'true' }).uncheck();
  await bool.getByRole('checkbox', { name: 'false' }).check();
  await cohort(page, 2);
  await cohort(page, 5, 5, 'Reset filters');
  const dates = await condition(page, 'column-6', 'range');
  await dates.getByLabel('Minimum').fill('2024-01-02');
  await dates.getByLabel('Maximum').fill('2024-01-04');
  await cohort(page, 3);
  expect((await previewRows(page)).map((row) => row[1])).toEqual(['002', '003', '004']);
  await cohort(page, 5, 5, 'Reset filters');
  const categories = await kepler(page);
  await categories.getByLabel('Search actual categories').clear();
  await button(categories, 'Find categories').click();
  await categories.getByRole('checkbox', { name: '"TESS"' }).check();
  await cohort(page, 5);
  const range = await condition(page, 'column-3', 'range', 2);
  await range.getByLabel('Minimum').fill('100');
  await cohort(page, 0);
  await expect(page.getByText(/No records match/)).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Descriptive statistics' })).toHaveCount(0);
  await expect(button(page, 'Download selected CSV')).toBeDisabled();
  await cohort(page, 5, 5, 'Reset filters');
  await upload(page, 'zoned.csv');
  await generate(page);
  const instant = await condition(page, 'column-2', 'range');
  await instant.getByLabel('Minimum').fill('2024-01-02T00:00:00Z');
  await instant.getByLabel('Maximum').fill('2024-01-02T00:00:00Z');
  await cohort(page, 2, 4);
  expect((await previewRows(page)).map((row) => row[1])).toEqual(['002', '003']);
});

test('04 quality filters retain duplicates and distinguish invalid from unvalidated', async ({ page }) => {
  await upload(page, 'quality.csv');
  await generate(page);
  const period = await condition(page, 'column-3', 'quality');
  await period.getByLabel('Cell status').selectOption('missing');
  await cohort(page, 1);
  await period.getByLabel('Cell status').selectOption('valid');
  await cohort(page, 4);
  await cohort(page, 5, 5, 'Reset filters');
  const radius = await condition(page, 'column-4', 'quality');
  await radius.getByLabel('Cell status').selectOption('missing');
  await cohort(page, 1);
  await radius.getByLabel('Cell status').selectOption('valid');
  await cohort(page, 4);
  const combined = await condition(page, 'column-3', 'quality', 2);
  await combined.getByLabel('Cell status').selectOption('valid');
  await cohort(page, 3);
  expect((await previewRows(page)).map((row) => row[1])).toEqual(['001', '004', '004']);
  await stat(page, 'period', { Mean: 30 });
  await stat(page, 'radius', { Mean: 4 });
  await correlation(page, 'period', 'radius', 3, 1);
  await upload(page, 'mixed.csv');
  await generate(page);
  const unknown = await condition(page, 'column-2', 'quality');
  await unknown.getByLabel('Cell status').selectOption('unvalidated');
  await cohort(page, 5);
  await setInterpretation(page, 'period', 'number');
  await unknown.getByLabel('Cell status').selectOption('invalid');
  await cohort(page, 1);
  expect((await previewRows(page))[0][1]).toBe('003');
});
