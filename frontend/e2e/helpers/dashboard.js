import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { expect } from '@playwright/test';

export const button = (page, name) => page.getByRole('button', { name, exact: true });
export const fixture = (name) => fileURLToPath(new URL('../fixtures/' + name, import.meta.url));

export async function upload(page, file = 'basic.csv') {
  await page.getByLabel(/(?:Choose or drop|Replace) (?:a )?CSV(?: or Parquet)? file/).setInputFiles(typeof file === 'string' ? fixture(file) : file);
  await expect(page.getByRole('region', { name: 'Source dataset overview' })).toContainText(typeof file === 'string' ? file : file.name);
  await expect(button(page, 'Generate dashboard')).toBeEnabled();
}

export async function generate(page) {
  await button(page, 'Generate dashboard').click();
  await expect(page.getByText('Dashboard ready.', { exact: true })).toBeVisible();
}

export async function condition(page, column, kind, index = 1) {
  await button(page, 'Add condition').click();
  const group = page.getByRole('group', { name: 'Condition ' + index, exact: true });
  await group.getByRole('combobox', { name: 'Column', exact: true }).selectOption(column);
  await group.getByRole('combobox', { name: 'Condition type' }).selectOption(kind);
  return group;
}

export async function kepler(page) {
  const group = await condition(page, 'column-2', 'values');
  await group.getByLabel('Search actual categories').fill('Kepler');
  await button(group, 'Find categories').click();
  await group.getByRole('checkbox', { name: '"Kepler"' }).check();
  return group;
}

export async function cohort(page, selected, original = 5, action = 'Apply filters') {
  if (action) await button(page, action).click();
  const counts = page.getByRole('region', { name: 'Selected cohort and downloads' });
  const number = (value) => value.toLocaleString('en-US');
  await expect(counts).toContainText(number(original) + ' original · ' + number(selected) + ' selected · ' + number(original - selected) + ' excluded');
  await expect(page.getByText('Dashboard ready.', { exact: true })).toBeVisible();
}

export async function previewRows(page, original = false) {
  const trigger = page.getByText(original ? 'Inspect original data preview' : 'Inspect selected source rows', { exact: true });
  if (await trigger.locator('..').getAttribute('open') === null) await trigger.click();
  return tableRows(trigger.locator('..').getByRole('table'));
}

export async function tableRows(table) {
  return table.locator('tbody tr').evaluateAll((rows) =>
    rows.map((row) => Array.from(row.cells, (cell) => cell.textContent)));
}

export async function stat(page, column, expected) {
  const table = page.getByRole('table', { name: 'Numeric summaries by active column' });
  const row = table.getByRole('row').filter({ has: page.getByRole('rowheader', { name: column, exact: true }) });
  await expect(row).toBeVisible();
  const headers = await table.getByRole('columnheader').allTextContents();
  for (const [metric, value] of Object.entries(expected)) {
    const cell = row.getByRole('cell').nth(headers.indexOf(metric) - 1);
    if (typeof value === 'number') {
      const text = await cell.textContent();
      expect(Number(text.replaceAll(',', '')), column + ' ' + metric).toBeCloseTo(value, 6);
    } else await expect(cell).toHaveText(value);
  }
}

export async function correlation(page, first, second, count, value) {
  const table = page.getByRole('table', { name: 'Pairwise Pearson correlations' });
  const row = table.getByRole('row').filter({ has: page.getByRole('rowheader', { name: first, exact: true }) })
    .filter({ has: page.getByRole('cell', { name: second, exact: true }) });
  await expect(row.getByRole('cell')).toHaveText([second, String(count), String(value)]);
}

export async function download(page, control, info, attachment) {
  const pending = page.waitForEvent('download');
  await control.click();
  const file = await pending;
  const target = info.outputPath(attachment ?? file.suggestedFilename());
  await file.saveAs(target);
  return { bytes: await readFile(target), filename: file.suggestedFilename(), target };
}

export function manager(page) {
  return page.getByRole('region', { name: 'Manage charts' });
}

export async function editor(page, label) {
  const summary = manager(page).locator('summary').filter({ hasText: label });
  await expect(summary).toHaveCount(1);
  const details = summary.locator('..');
  if (!(await details.getByRole('combobox', { name: 'Chart family' }).isVisible())) await summary.click();
  return details;
}

export async function saveChart(page, form) {
  await button(form, 'Apply chart settings').click();
  await expect(page.getByText('Dashboard ready.', { exact: true })).toBeVisible();
}

export function figure(page, title) {
  return page.getByRole('figure').filter({ has: page.getByRole('heading', { name: title, exact: true }) });
}

export async function chartRows(chart) {
  const table = chart.getByRole('table');
  if (!(await table.isVisible())) await chart.getByText(/View exact chart values|View displayed observations/).click();
  return tableRows(table);
}

export async function setInterpretation(page, column, type) {
  const summary = page.getByRole('region', { name: 'Column schema' }).locator('summary').filter({ hasText: column });
  const select = summary.locator('..').getByRole('combobox', { name: 'Active interpretation' });
  if (!(await select.isVisible())) await summary.click();
  await select.selectOption(type);
  await expect(button(page, 'Generate dashboard')).toBeEnabled();
}
