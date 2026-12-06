import { expect } from '@playwright/test';
import { openBuilder, test } from './helpers/navigation.js';
import { button, chartRows, cohort, condition, correlation, download, editor, figure, generate, kepler, manager, saveChart, setInterpretation, stat, upload } from './helpers/dashboard.js';
import { holdNextDatasetReply, observeDatasetWorker } from './helpers/worker.js';

test('05 charts support compatible settings, exact values, ordering, limits and invalidation', async ({ page }) => {
  await openBuilder(page);
  await upload(page);
  await generate(page);
  const histogram = await editor(page, /Numeric histogram/);
  await expect(histogram.getByLabel('Measurement').locator('option')).toHaveText([/orbital_period/, /planet_radius/]);
  await histogram.getByLabel('Measurement').selectOption('column-3');
  await histogram.getByLabel(/Histogram bins/).fill('2');
  await histogram.getByLabel('Chart title').fill('Period bins');
  await saveChart(page, histogram);
  expect(await chartRows(figure(page, 'Period bins'))).toEqual([['[10, 30)', '2'], ['[30, 50]', '3']]);

  let grouped = await editor(page, /Grouped comparison/);
  await grouped.getByLabel('Grouping column').selectOption('column-2');
  await grouped.getByLabel('Measurement').selectOption('column-4');
  await grouped.getByLabel('Chart title').fill('Mission radii');
  for (const [aggregation, label, values] of [
    ['mean', 'Mean · planet_radius', [4, 4]],
    ['median', 'Median · planet_radius', [4, 4]],
    ['count', 'Valid paired observations', [3, 2]],
  ]) {
    await grouped.getByLabel('Group measure').selectOption(aggregation);
    await saveChart(page, grouped);
    const chart = figure(page, 'Mission radii');
    await expect(chart.locator('.ytitle')).toHaveText(label);
    await expect.poll(() => chart.locator('.analytics-plot').evaluate((node) => node.data?.[0].y)).toEqual(values);
    expect(await chartRows(chart)).toEqual([['Kepler', '3', '4', '4'], ['TESS', '2', '4', '4']]);
    grouped = await editor(page, /Mission radii/);
  }

  let frequency = await editor(page, /^2\. Category or Boolean frequency$/);
  await frequency.getByRole('combobox', { name: 'Category', exact: true }).selectOption('column-2');
  await frequency.getByLabel('Chart title').fill('Mission frequencies');
  for (const [presentation, label, values] of [
    ['count', 'Observations', [3, 2]], ['percent', 'Percentage of valid rows', [60, 40]],
  ]) {
    await frequency.getByLabel('Frequency display').selectOption(presentation);
    await saveChart(page, frequency);
    const chart = figure(page, 'Mission frequencies');
    await expect(chart.locator('.ytitle')).toHaveText(label);
    await expect.poll(() => chart.locator('.analytics-plot').evaluate((node) => node.data?.[0].y)).toEqual(values);
    expect(await chartRows(chart)).toEqual([['Kepler', 'Source category', '3', '60.00%'], ['TESS', 'Source category', '2', '40.00%']]);
    frequency = await editor(page, /Mission frequencies/);
  }

  const chartManager = manager(page);
  const before = await chartManager.locator('summary').allTextContents();
  const order = before.findIndex((entry) => entry.endsWith('Period bins'));
  const current = await editor(page, /Period bins/);
  const direction = order === 0 ? 'down' : 'up';
  await button(current, 'Move ' + direction + ' chart ' + (order + 1)).click();
  await expect(chartManager.locator('summary').nth(order === 0 ? 1 : order - 1)).toContainText('Period bins');
  const removable = await editor(page, /Numeric scatter/);
  await removable.getByRole('button', { name: /Remove chart/ }).click();
  await expect(chartManager.locator('summary').filter({ hasText: 'Numeric scatter' })).toHaveCount(0);
  await chartManager.getByLabel('Chart to add').selectOption('scatter');
  await button(chartManager, 'Add chart').click();
  await expect(chartManager.locator('summary').filter({ hasText: 'Numeric scatter' })).toHaveCount(1);
  const remaining = 6 - await chartManager.locator('summary').count();
  for (let index = 0; index < remaining; index++) await button(chartManager, 'Add chart').click();
  await expect(chartManager).toContainText('6 of 6 charts.');
  await expect(button(chartManager, 'Add chart')).toBeDisabled();

  await kepler(page);
  await cohort(page, 3);
  expect(await chartRows(figure(page, 'Period bins'))).toEqual([['[10, 30)', '1'], ['[30, 50]', '2']]);
  expect(await chartRows(figure(page, 'Mission radii'))).toEqual([['Kepler', '3', '4', '4']]);
  const empty = await condition(page, 'column-3', 'range', 2);
  await empty.getByLabel('Minimum').fill('100');
  await cohort(page, 0);
  const unavailable = page.getByRole('article').filter({ has: page.getByRole('heading', { name: 'Mission radii' }) });
  await expect(unavailable).toContainText('no eligible observations');
  await expect(button(unavailable, 'Download chart PNG')).toHaveCount(0);
  await button(page, 'Remove condition 2').click();
  await cohort(page, 3);
  await button(chartManager, 'Restore recommendations').click();
  await expect(chartManager.locator('summary').filter({ hasText: 'Period bins' })).toHaveCount(0);

  await page.getByLabel(/Additional missing tokens/).fill('30');
  await button(page, 'Apply missing tokens').click();
  await expect(chartManager).toHaveCount(0);
  await generate(page);
  await stat(page, 'orbital_period', { Valid: 2, Missing: 1 });
  await setInterpretation(page, 'orbital_period', 'text');
  await expect(chartManager).toHaveCount(0);
  await generate(page);
  await expect(page.getByRole('table', { name: 'Numeric summaries by active column' })).not.toContainText('orbital_period');
});

test('05 statistical and chart edge cases report unavailable results honestly', async ({ page }) => {
  await openBuilder(page);
  await upload(page, 'statistical-edges.csv');
  await generate(page);
  await stat(page, 'constant', { Mean: 7, 'Sample variance': 0 });
  await correlation(page, 'constant', 'ascending', 3, 'Unavailable');
  await correlation(page, 'ascending', 'descending', 3, -1);
  await page.getByLabel(/Additional missing tokens/).fill('NA');
  await button(page, 'Apply missing tokens').click();
  await generate(page);
  await stat(page, 'optional', { Valid: 2, Missing: 1, Mean: 8.5 });
  await upload(page, 'unsupported.csv');
  await generate(page);
  await expect(page.getByText(/do not support a meaningful automatic chart/)).toBeVisible();
  await expect(page.getByText(/No columns have a numeric interpretation/)).toBeVisible();
  await upload(page, 'high-cardinality.csv');
  await setInterpretation(page, 'station', 'category');
  await generate(page);
  const group = await condition(page, 'column-2', 'values');
  await button(group, 'Find categories').click();
  await expect(group.getByRole('status')).toContainText('26 matches · Page 1 of 2');
  await button(group, 'Next categories').click();
  await group.getByRole('checkbox', { name: '"Station-26"' }).check();
  await cohort(page, 1, 26);
  await stat(page, 'value', { Mean: 26 });

  await upload(page, 'grouped.csv');
  await generate(page);
  const grouped = await editor(page, /Grouped comparison/);
  const chart = figure(page, 'reading by mission');
  expect(await chartRows(chart)).toEqual([['Kepler', '3', '4', '2'], ['TESS', '2', '6', '6']]);
  await expect.poll(() => chart.locator('.analytics-plot').evaluate((node) => node.data?.[0].y)).toEqual([4, 6]);
  await grouped.getByLabel('Group measure').selectOption('median');
  await saveChart(page, grouped);
  await expect.poll(() => chart.locator('.analytics-plot').evaluate((node) => node.data?.[0].y)).toEqual([2, 6]);
});

test('06 PNG download matches the current rendered chart and is gated by availability', async ({ page }, info) => {
  await observeDatasetWorker(page);
  await openBuilder(page);
  await upload(page);
  await generate(page);
  const form = await editor(page, /Numeric histogram/);
  await form.getByLabel('Chart title').fill('Selected period distribution');
  await form.getByLabel(/Histogram bins/).fill('2');
  await saveChart(page, form);
  const chart = figure(page, 'Selected period distribution');
  const control = button(chart, 'Download chart PNG');
  await expect(control).toBeEnabled();
  const original = await download(page, control, info, 'unfiltered.png');
  await kepler(page);
  const reply = await holdNextDatasetReply(page);
  await button(page, 'Apply filters').click();
  await reply.wait();
  await expect(control).toHaveCount(0);
  await reply.release();
  await cohort(page, 3, 5, null);
  expect(await chartRows(chart)).toEqual([['[10, 30)', '1'], ['[30, 50]', '2']]);
  await expect(control).toBeEnabled();
  const exported = await download(page, control, info, 'filtered.png');
  expect(exported.filename).toBe('nvip-chart.png');
  expect(exported.bytes.subarray(0, 8).toString('hex')).toBe('89504e470d0a1a0a');
  expect(exported.bytes.subarray(12, 16).toString()).toBe('IHDR');
  expect(exported.bytes.subarray(-8, -4).toString()).toBe('IEND');
  const dimensions = await page.evaluate(async (base64) => {
    const image = new Image();
    image.src = 'data:image/png;base64,' + base64;
    await image.decode();
    return [image.naturalWidth, image.naturalHeight];
  }, exported.bytes.toString('base64'));
  expect(dimensions[0]).toBeGreaterThanOrEqual(640);
  expect(dimensions[1]).toBe(420);
  expect(exported.bytes.equals(original.bytes)).toBe(false);
  await info.attach('exported-filtered-png', { path: exported.target, contentType: 'image/png' });
  await info.attach('rendered-filtered-chart', { body: await chart.screenshot(), contentType: 'image/png' });
  const range = await condition(page, 'column-3', 'range', 2);
  await range.getByLabel('Minimum').fill('100');
  await cohort(page, 0);
  await expect(control).toHaveCount(0);
});
