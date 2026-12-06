import { expect, test } from '@playwright/test';
import { downloadBytes, openWorkspace } from './browser.js';

test('Light Curve Lab maps local photometry, folds phases, exports and simulates a transit', async ({ page }) => {
  await openWorkspace(page, '/exoplanets/light-curves');
  await page.getByRole('button', { name: 'Upload Your Own Light Curve' }).click();
  await page.getByLabel(/choose or drop a csv file/i).setInputFiles({
    name: 'synthetic-transit.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from('timestamp_day,intensity,sigma,flag\n0,100,1,good\n1,98,1,good\n2,100,1,good\n3,98,1,good\n4,100,1,good\n'),
  });
  for (const [label, column] of [
    ['Time', 'timestamp_day'], ['Flux', 'intensity'], ['Flux uncertainty (optional)', 'sigma'], ['Quality flag (optional)', 'flag'],
  ]) {
    await page.getByRole('combobox', { name: label, exact: true }).selectOption({ label: column });
  }
  await page.getByRole('button', { name: 'Apply mapping' }).click();
  const chart = page.locator('.lc-plot .main-svg').first();
  await expect(chart).toBeVisible();
  await page.getByRole('combobox', { name: 'Time unit' }).selectOption('days');
  const view = page.getByRole('combobox', { name: 'Analytical view' });
  await view.selectOption('normalized');
  const csvButton = page.getByRole('button', { name: 'Download transformed CSV' });
  const normalized = (await downloadBytes(page, csvButton)).toString();
  expect(normalized).toContain('dimensionless');
  expect(normalized).toContain('normalized,1,0.98,0.01,days,dimensionless,100');
  await view.selectOption('phase');
  await expect(csvButton).toBeDisabled();
  await page.getByLabel('Period (days)').fill('2');
  await page.getByLabel('Reference epoch').fill('0');
  await page.getByRole('checkbox', { name: /My period uses/ }).check();
  const phase = (await downloadBytes(page, csvButton)).toString();
  expect(phase).toContain('phase,0,100,1,cycles,unspecified,,2,0');
  expect(phase.split('\r\n')).toHaveLength(6);
  expect((await downloadBytes(page, page.getByRole('button', { name: 'Download original valid CSV' }))).toString()).toContain('User-provided CSV,original');
  await page.getByRole('button', { name: 'Zoom', exact: true }).click();
  await page.getByRole('button', { name: 'Pan', exact: true }).click();
  await page.getByRole('button', { name: 'Reset chart view' }).click();
  const png = await downloadBytes(page, page.getByRole('button', { name: 'Download PNG' }));
  expect(png.subarray(0, 8).toString('hex')).toBe('89504e470d0a1a0a');

  await page.getByRole('button', { name: 'Transit Simulator', exact: true }).click();
  await expect(page.getByText(/Synthetic educational data/)).toBeVisible();
  await expect(page.getByRole('slider', { name: 'Total transit duration' })).toHaveValue('3');
  await expect(page.getByRole('slider', { name: 'Position along the transit path' })).toHaveValue('0');
  const radius = page.getByRole('slider', { name: /Planet-to-star radius ratio/ });
  await radius.press('End');
  await expect(radius).toHaveValue('0.35');
  await expect(page.getByText('12.25%', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Reset simulation' }).click();
  await expect(radius).toHaveValue('0.1');
  await expect(page.getByText('Synthetic relative brightness', { exact: true })).toBeVisible();
});
