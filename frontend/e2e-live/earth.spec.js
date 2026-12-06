import { readFile } from 'node:fs/promises';
import { expect, test } from '@playwright/test';
import { downloadBytes, openWorkspace } from './browser.js';

const route = '/api/v1/images/predict-change';
const backend = process.env.NVIP_LIVE_BACKEND ?? 'http://127.0.0.1:8000';
const galleryModel = 'change-registered-v3-1';
const sample = (year) => new URL(`../public/imagery/dynamic-earthnet-${year}.jpg`, import.meta.url);
const mask = new URL('./fixtures/quality-mask.png', import.meta.url);
const pngSize = (uri) => {
  const png = Buffer.from(uri.split(',')[1], 'base64');
  expect(png.subarray(0, 8).toString('hex')).toBe('89504e470d0a1a0a');
  return [png.readUInt32BE(16), png.readUInt32BE(20)];
};

function verifyModelInventory(health) {
  expect(health.satellite_change).toBe(true);
  expect(health.satellite_default_model).toBe(galleryModel);
  const ids = health.satellite_models.map(({ id }) => id);
  expect(ids).toEqual([galleryModel]);
  return ids;
}

async function upload(name, mimeType, file) {
  return { name, mimeType, buffer: await readFile(file) };
}

test('original satellite JPEG upload returns JSON 400 for an unknown model', async ({ request }) => {
  const form = new FormData();
  for (const [field, year] of [['before', 2018], ['after', 2019]]) {
    form.append(field, new Blob([await readFile(sample(year))], { type: 'image/jpeg' }), `${field}.jpg`);
  }
  const path = `${route}?model=unknown`;
  const uploadRequest = new Request(backend + path, { method: 'POST', body: form });
  const data = Buffer.from(await uploadRequest.arrayBuffer());
  const headers = { 'content-type': uploadRequest.headers.get('content-type') };
  const results = [];
  for (const target of [backend + path, path]) {
    for (let attempt = 0; attempt < 6; attempt++) {
      const response = await request.post(target, { headers, data, timeout: 10_000 });
      results.push({ status: response.status(), type: response.headers()['content-type'], body: await response.text() });
    }
  }
  console.log(`Original satellite multipart: ${data.length} bytes, direct then proxy statuses: ${results.map(({ status }) => status).join(', ')}`);
  for (const result of results) {
    expect(result.status, JSON.stringify(result)).toBe(400);
    expect(result.type).toContain('application/json');
    expect(JSON.parse(result.body)).toEqual({ error: 'Unknown satellite model.' });
  }
});

test('satellite discovery, vegetation inference, mask and HTTP validation', async ({ request }) => {
  test.setTimeout(180_000);
  const health = await (await request.get('/api/health')).json();
  verifyModelInventory(health);

  const before = await upload('earlier.jpg', 'image/jpeg', sample(2018));
  const after = await upload('later.jpg', 'image/jpeg', sample(2019));
  const valid_mask = await upload('coverage.png', 'image/png', mask);
  for (const [index, id] of [galleryModel, 'vegetation-change'].entries()) {
    const path = `${route}?previews=1${index ? `&model=${id}` : ''}`;
    const options = {
      multipart: index === 1 ? { before, after, valid_mask } : { before, after },
      timeout: 55_000,
    };
    const direct = await request.post(backend + path, options);
    expect(direct.status()).toBe(200);
    const directResult = await direct.json();
    const response = await request.post(path, options);
    expect(response.status(), response.ok() ? id : await response.text()).toBe(200);
    const result = await response.json();
    expect(result.model_id).toBe(id);
    expect(result.runtime_artifact_sha256).toMatch(/^[a-f0-9]{64}$/);
    expect(result.quality_mask_applied).toBe(index === 1);
    expect(result).toMatchObject({
      model_id: directResult.model_id, quality_mask_applied: directResult.quality_mask_applied,
      changes: directResult.changes, net: directResult.net, valid_pixels: directResult.valid_pixels,
    });
    expect(result.input_geometry).toMatchObject({ earlier_resized: false, comparison_dimensions: [1024, 1024] });
    expect(result.grid_size).toBe(256);
    expect(result.valid_pixels).toBeGreaterThan(0);
    expect(result.valid_pixels).toBeLessThanOrEqual(index === 1 ? 49_152 : 65_536);
    expect(pngSize(result.mask_png)).toEqual([256, 256]);
    expect(pngSize(result.overlay_png)).toEqual([1024, 1024]);
    for (const key of ['before', 'after']) {
      expect(Buffer.from(result.previews[key].split(',')[1], 'base64').subarray(0, 3).toString('hex')).toBe('ffd8ff');
    }
    for (const name of ['vegetation', 'water']) {
      const gain = result.changes[`${name}_gain`];
      const loss = result.changes[`${name}_loss`];
      for (const change of [gain, loss]) {
        expect(change.pixels).toBeGreaterThanOrEqual(0);
        expect(change.pixels).toBeLessThanOrEqual(result.valid_pixels);
        expect(change.percent).toBeCloseTo(100 * change.pixels / result.valid_pixels);
      }
      expect(result.net[name].percentage_points).toBeCloseTo(gain.percent - loss.percent);
    }
    console.log(JSON.stringify({ id, validPixels: result.valid_pixels, net: result.net }));
  }
  const multipartHeaders = { 'content-type': 'multipart/form-data; boundary=nvip-test' };
  const unsupported = { name: 'image.svg', mimeType: 'image/svg+xml', buffer: Buffer.from('<svg/>') };
  for (const [path, options, status] of [
    [`${route}?model=unknown`, { multipart: { before, after } }, 400],
    [route, { multipart: { before } }, 400],
    [route, { multipart: { after } }, 400],
    [route, { headers: multipartHeaders, data: 'missing multipart boundaries' }, 400],
    [route, { multipart: { before: unsupported, after } }, 400],
    [route, { data: {} }, 415],
    [route, { multipart: { before, after, valid_mask: before } }, 400],
    [route, { headers: multipartHeaders, data: Buffer.alloc(16 * 1024 * 1024 + 1) }, 413],
  ]) {
    for (const target of [backend + path, path]) {
      const response = await request.post(target, { ...options, timeout: 15_000 });
      expect(response.status(), target).toBe(status);
      expect(response.headers()['content-type']).toContain('application/json');
      expect((await response.json()).error).toEqual(expect.any(String));
    }
  }
});

test('satellite browser upload, alignment, failure recovery and comparison controls', async ({ page }) => {
  test.setTimeout(150_000);
  await openWorkspace(page, '/earth/change-detection');
  const selector = page.getByRole('combobox', { name: 'Change detection model' });
  await expect(selector).toHaveValue(galleryModel);
  await expect(selector.locator('option')).toHaveCount(1);
  await page.getByLabel(/choose, drop or paste earlier observation/i).setInputFiles({
    name: 'invalid.jpg', mimeType: 'image/jpeg', buffer: Buffer.from('invalid raster'),
  });
  await expect(page.getByText('Choose a supported JPEG, PNG or WebP file.')).toBeVisible();
  await page.getByLabel(/choose, drop or paste earlier observation/i).setInputFiles(await upload('before.jpg', 'image/jpeg', sample(2018)));
  const webp = await page.evaluate(async () => {
    const image = new Image();
    image.src = '/imagery/dynamic-earthnet-2019.jpg';
    await image.decode();
    const canvas = document.createElement('canvas');
    canvas.width = image.naturalWidth;
    canvas.height = image.naturalHeight;
    canvas.getContext('2d').drawImage(image, 0, 0);
    return canvas.toDataURL('image/webp').split(',')[1];
  });
  await page.getByLabel(/choose, drop or paste later observation/i).setInputFiles({
    name: 'after.webp', mimeType: 'image/webp', buffer: Buffer.from(webp, 'base64'),
  });
  await page.getByText('Optional joint quality mask', { exact: true }).click();
  await page.getByLabel(/choose, drop or paste joint quality mask/i).setInputFiles(await upload('coverage.png', 'image/png', mask));
  const analyze = page.getByRole('button', { name: 'Run comparison' });
  await expect(analyze).toBeEnabled();
  await analyze.click();
  await expect(page.getByRole('alert')).toContainText(/confirm.*alignment/i);
  await page.getByRole('checkbox', { name: /I verified/ }).check();
  await expect(page.getByText(/does not perform geographic registration/)).toBeVisible();
  await page.route(`**${route}?*`, (transfer) => transfer.abort(), { times: 1 });
  await analyze.click();
  await expect(page.getByRole('alert')).toContainText(/unavailable or inference failed/);

  const pending = page.waitForResponse((response) => response.url().includes(route), { timeout: 90_000 });
  await analyze.click();
  await expect(page.getByText('The scientific service is processing the pair…')).toBeVisible();
  expect((await pending).status()).toBe(200);
  const result = page.getByRole('region', { name: 'Estimated change' });
  await expect(result.getByRole('heading', { name: 'Estimated change' })).toBeVisible({ timeout: 90_000 });
  await expect(page.getByRole('status').filter({ hasText: 'Comparison complete.' })).toContainText('comparable analysis cells');
  await expect(result.getByText(/georeferencing/)).toBeVisible();
  const opacity = result.getByRole('slider', { name: /Overlay opacity/ });
  const initialOpacity = Number(await opacity.inputValue());
  await opacity.press('ArrowLeft');
  await expect(opacity).toHaveValue(String(initialOpacity - 1));
  await result.getByRole('button', { name: 'Service previews' }).click();
  await expect(result.getByRole('button', { name: 'Side by side' })).toHaveAttribute('aria-pressed', 'true');
  await result.getByRole('button', { name: 'Swipe reveal' }).click();
  const swipe = result.getByRole('slider', { name: 'Reveal earlier observation' });
  await swipe.press('End');
  await expect(swipe).toHaveValue('100');
  const exported = JSON.parse(await downloadBytes(page, result.getByRole('button', { name: /JSON/ })));
  expect(exported.model_id).toBe(galleryModel);
  expect(exported.quality_mask_applied).toBe(true);
  expect(exported.input_formats).toMatchObject({ before: { format: 'JPEG' }, after: { format: 'WEBP' } });
});

test('gallery runs each advertised model in place on both archived observations', async ({ page, request }) => {
  test.setTimeout(150_000);
  const ids = verifyModelInventory(await (await request.get('/api/health')).json());
  await openWorkspace(page, '/earth/gallery');
  const galleryTitle = page.getByRole('heading', {name:'Satellite Gallery', level:1});
  await expect(galleryTitle).toBeVisible();
  const selector = page.getByLabel('Change detection model');
  await expect(selector).toHaveValue(galleryModel);
  expect(await selector.locator('option').evaluateAll((options) => options.map(({ value }) => value))).toEqual(ids);
  for (const model of ids) {
    await selector.selectOption(model);
    const inference = page.waitForResponse(response =>
      response.request().method() === 'POST' && new URL(response.url()).pathname === route);
    await page.getByRole('button', {name:'Run model on this pair'}).click();
    const response = await inference;
    expect(response.status()).toBe(200);
    const output = await response.json();
    expect(output.model_id).toBe(model);
    expect(output.alignment.grid_size).toBe(256);
    expect(output.water_assessment).toBe('inconclusive');
    if (output.inconclusive_reason) expect(output.valid_pixels).toBe(0);
    else expect(output.valid_pixels).toBeGreaterThan(0);
    if (output.inconclusive_reason) {
      await expect(page.getByRole('heading', { name: 'Comparison inconclusive' })).toBeVisible();
      await expect(page.getByRole('button', { name: 'Experimental land-cover overlay' })).toHaveCount(0);
      continue;
    }
    await expect(page.locator('.earth-results .earth-toolbar .earth-code')).toHaveText(model);
    if (output.structural_change) {
      await expect(page.locator('.earth-overlay-stage img').last()).toHaveAttribute('src', output.structural_overlay_png);
    }
    await page.getByRole('button', { name: 'Experimental land-cover overlay' }).click();
    await expect(page.locator('.earth-overlay-stage img').last()).toHaveAttribute('src', output.overlay_png);
    await expect(page).toHaveURL(/\/earth\/gallery$/);
  }
});
