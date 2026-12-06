import { expect } from '@playwright/test';
import { preview, test } from './helpers/navigation.js';

test('the decorative headline progresses and the stored pause restores the semantic headline', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark', reducedMotion: 'no-preference' });
  await page.goto('/');
  const stardust = page.locator('.stardust-headline');
  await expect(stardust).toHaveAttribute('aria-hidden', 'true');
  await expect(page.getByRole('heading', { level: 1 })).toHaveAccessibleName('Beyond observation. Into discovery.');
  await expect(stardust).toHaveAttribute('data-phrase', '0');
  const scene = page.locator('.saturn-scene');
  await expect(scene).toHaveCSS('animation-play-state', 'running');
  await expect(stardust).toHaveAttribute('data-phrase', '1');
  await page.getByRole('button', { name: 'Pause ambient motion' }).click();
  await expect(page.locator('.static-headline')).toHaveCSS('opacity', '1');
  await expect(page.locator('.hero-saturn')).toHaveCSS('opacity', '1');
  await expect(scene).toHaveCSS('animation-name', 'none');
  await expect(page.locator('.ambient-sky--landing')).toHaveAttribute('data-motion', 'paused');
  await page.reload();
  await expect(page.getByRole('button', { name: 'Resume ambient motion' })).toBeVisible();
});

test('the responsive Cassini mosaic drifts slowly, suspends offscreen and preserves a static reduced-motion view', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ colorScheme: 'dark', reducedMotion: 'no-preference' });
  await page.goto('/');
  const image = page.locator('.hero-saturn');
  await expect.poll(() => image.evaluate(element => element.currentSrc)).toContain('cassini-saturn-jewel-mobile.webp');
  const scene = page.locator('.saturn-scene');
  await expect(scene).toHaveCSS('animation-duration', '56s');
  const initial = await scene.evaluate(element => getComputedStyle(element).transform);
  await expect.poll(() => scene.evaluate(element => getComputedStyle(element).transform)).not.toBe(initial);
  await page.locator('#destinations').scrollIntoViewIfNeeded();
  await expect(scene).toHaveCSS('animation-play-state', 'paused');
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await expect(scene).toHaveCSS('animation-name', 'none');
});

test('desktop scrolling traverses the model and stepping manually keeps the same photometry', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.goto('/#overview');
  const scene = page.getByRole('region', { name: 'Some discoveries begin with a shadow.' });
  const control = scene.getByRole('slider');
  await scene.getByText('A shadow crosses.', { exact: true }).scrollIntoViewIfNeeded();
  await page.mouse.wheel(0, 190);
  await expect(control).not.toHaveValue('-150');
  await control.press('Home');
  await expect(scene.locator('data')).toHaveText('100.00% brightness');
  for (let step = 0; step < 5; step++) await control.press('PageUp');
  await expect(control).toHaveValue('0');
  await expect(scene.locator('data')).toHaveText('98.04% brightness');
});

test('narration starts deliberately, advances captions and stops on departure', async ({ page }) => {
  await page.goto('/#voices');
  const scene = page.getByRole('region', { name: 'The voice of starlight.' });
  const audio = scene.locator('audio');
  expect(await audio.getAttribute('src')).toBeNull();
  await scene.getByText('Read the transcript', { exact: true }).click();
  await expect(scene.getByText(/Scientists compare observations/)).toBeVisible();
  await scene.getByRole('button', { name: 'Play narration' }).click();
  await expect.poll(() => audio.evaluate((element) => element.currentTime)).toBeGreaterThan(0);
  await audio.evaluate((element) => { element.currentTime = 3.3; });
  await expect(scene.locator('[data-speaking]')).toContainText('It is too far away');
  await audio.evaluate((element) => { element.currentTime = element.duration - .12; });
  await expect(scene.locator('.encounter-caption')).toContainText('The shadow');
  await scene.getByRole('button', { name: 'Pause narration' }).click();
  await expect.poll(() => audio.evaluate((element) => element.paused)).toBe(true);
  await scene.getByRole('button', { name: 'Resume narration' }).click();
  await expect.poll(() => audio.evaluate((element) => element.paused)).toBe(false);
  const player = await audio.elementHandle();
  await page.getByRole('link', { name: 'Sign in', exact: true }).last().click();
  await expect(page).toHaveURL('/login');
  expect(await player.evaluate((element) => element.paused)).toBe(true);
});

test('orbital links stay clear of the preview and retain conventional touch navigation', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await preview(page);
  const orbit = page.getByRole('navigation', { name: 'Orbital workspace navigation' });
  const link = orbit.getByRole('link', { name: 'Open Earth Observation' });
  await link.focus();
  const card = page.locator('.hub-orbital-preview');
  await expect(card).toContainText('Earth Observation');
  const previewBox = await card.boundingBox();
  for (const node of await orbit.getByRole('link').all()) {
    const box = await node.boundingBox();
    const overlap = box.x < previewBox.x + previewBox.width && box.x + box.width > previewBox.x &&
      box.y < previewBox.y + previewBox.height && box.y + box.height > previewBox.y;
    expect(overlap).toBe(false);
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(card).toBeHidden();
  await link.press('Enter');
  await expect(page).toHaveURL(/\/earth$/);
});
