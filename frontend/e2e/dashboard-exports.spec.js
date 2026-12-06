import { expect } from '@playwright/test';
import { openBuilder, test } from './helpers/navigation.js';
import { button, cohort, condition, download, editor, generate, kepler, previewRows, saveChart, upload } from './helpers/dashboard.js';

test.beforeEach(async ({ page }) => openBuilder(page));

const csv = (lines) => lines.join('\r\n') + '\r\n';
const basicHeader = 'observation_id,mission,orbital_period,planet_radius,confirmed,observation_date';
const keplerCsv = csv([
  basicHeader,
  '001,Kepler,10,2,true,2024-01-01',
  '003,Kepler,30,4,true,2024-01-03',
  '005,Kepler,50,6,true,2024-01-05',
]);

test('07 CSV download retains order, duplicates, quoting and records beyond the preview', async ({ page }, info) => {
  const getCsv = async (name) => {
    const file = await download(page, button(page, 'Download selected CSV'), info, name);
    expect(file.filename).toBe('nvip-selected-rows.csv');
    return file.bytes.toString('utf8');
  };
  await upload(page);
  await generate(page);
  await kepler(page);
  await cohort(page, 3);
  expect(await getCsv('kepler.csv')).toBe(keplerCsv);
  await upload(page, 'quality.csv');
  await generate(page);
  for (const [index, column] of ['column-3', 'column-4'].entries()) {
    const group = await condition(page, column, 'quality', index + 1);
    await group.getByLabel('Cell status').selectOption('valid');
  }
  await cohort(page, 3);
  expect(await getCsv('duplicates.csv')).toBe(csv(['id,mission,period,radius', '001,Kepler,10,2', '004,TESS,40,5', '004,TESS,40,5']));
  // Exact bytes keep embedded LF independent of a checkout's autocrlf setting.
  const quotedRows = ['id,note,note,value', '0001,"escaped ""quote"", comma","first\nsecond",10', '0002,plain,plain,20'];
  await upload(page, {name:'quoted.csv', mimeType:'text/csv', buffer:Buffer.from(csv(quotedRows))});
  await generate(page);
  expect(await getCsv('quoted.csv')).toBe(csv(['id,note,note,value', '0001,"escaped ""quote"", comma","first\nsecond",10', '0002,plain,plain,20']));
  const records = Array.from({ length: 121 }, (_, i) => [String(i).padStart(4, '0'), 'Marker', i + 100].join(','));
  await upload(page, { name: 'complete.csv', mimeType: 'text/csv', buffer: Buffer.from(csv(['id,mission,period', ...records])) });
  await generate(page);
  const range = await condition(page, 'column-3', 'range');
  await range.getByLabel('Minimum').fill('110');
  await cohort(page, 111, 121);
  expect(await getCsv('complete.csv')).toBe(csv(['id,mission,period', ...records.slice(10)]));
});

test('08 formula-safe CSV preserves validated negative measurements and original source', async ({ page }, info) => {
  await upload(page, 'security.csv');
  const original = await previewRows(page, true);
  await generate(page);
  const output = await download(page, button(page, 'Download selected CSV'), info, 'security-inert.csv');
  expect(output.bytes.toString('utf8')).toBe(csv([
    'id,description,measurement,reference',
    "0001,'=1+1,-10,9007199254740993",
    "0002,'+1+2,-20,9007199254740994",
    "0003,'-1+2,0,9007199254740995",
    "0004,'@SUM(1),30,9007199254740996",
    "0005,'  =2+2,40,9007199254740997",
    '0006,"Hello, world",50,9007199254740998',
  ]));
  expect(await previewRows(page, true)).toEqual(original);
  await expect(page.getByText(/Protective escaping may add an apostrophe/)).toBeVisible();
  await upload(page, 'dangerous-headers.csv');
  await generate(page);
  const headers = await download(page, button(page, 'Download selected CSV'), info, 'headers-inert.csv');
  expect(headers.bytes.toString('utf8')).toBe(csv([
    "id,'=formula,' +formula,'-formula,'@formula,'\tname",
    "0001,a,b,c,d,'\tplain",
  ]));
});

test('09 downloaded JSON preserves positional chart settings and omits private data', async ({ page }, info) => {
  await upload(page, {
    name: 'private-client-upload.csv', mimeType: 'text/csv',
    buffer: Buffer.from(keplerCsv.replaceAll('Kepler', 'PRIVATE-CATEGORY') +
      csv(['002,TESS,20,3,false,2024-01-02', '004,TESS,40,5,false,2024-01-04'])),
  });
  await generate(page);
  const histogram = await editor(page, /Numeric histogram/);
  await histogram.getByLabel(/Histogram bins/).fill('2');
  await histogram.getByLabel('Chart title').fill('Private chart title');
  await saveChart(page, histogram);
  const comparison = await editor(page, /Grouped comparison/);
  await comparison.getByLabel('Group measure').selectOption('median');
  await saveChart(page, comparison);
  const frequency = await editor(page, /^2\. Category or Boolean frequency$/);
  await frequency.getByLabel('Frequency display').selectOption('percent');
  await saveChart(page, frequency);
  const titled = await editor(page, /Private chart title/);
  await button(titled, 'Move down chart 1').click();
  const group = await condition(page, 'column-2', 'values');
  await button(group, 'Find categories').click();
  await group.getByRole('checkbox', { name: '"PRIVATE-CATEGORY"' }).check();
  await cohort(page, 3);
  const output = await download(page, button(page, 'Download configuration JSON'), info);
  expect(output.filename).toBe('nvip-dashboard-config.json');
  expect(JSON.parse(output.bytes.toString('utf8'))).toEqual({
    schemaVersion: 1,
    columns: [
      { id: 'column-1', activeType: 'identifier' }, { id: 'column-2', activeType: 'category' },
      { id: 'column-3', activeType: 'number' }, { id: 'column-4', activeType: 'number' },
      { id: 'column-5', activeType: 'boolean' }, { id: 'column-6', activeType: 'date' },
    ],
    charts: [
      { kind: 'frequency', columns: ['column-2'], presentation: 'percent' },
      { kind: 'histogram', columns: ['column-3'], bins: 2 },
      { kind: 'scatter', columns: ['column-3', 'column-4'] },
      { kind: 'temporal', columns: ['column-6', 'column-3'] },
      { kind: 'grouped', columns: ['column-2', 'column-3'], aggregation: 'median' },
      { kind: 'frequency', columns: ['column-5'], presentation: 'count' },
    ],
  });
});
