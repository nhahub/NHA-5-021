import { expect } from '@playwright/test';
import { preview, test } from './helpers/navigation.js';

test('the decorative headline progresses and the stored pause restores the semantic headline', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 960 });
  await page.emulateMedia({ colorScheme: 'dark', reducedMotion: 'no-preference' });
  await page.goto('/');
  const stardust = page.locator('.stardust-headline');
  await expect(stardust).toHaveAttribute('aria-hidden', 'true');
  await expect(page.getByRole('heading', { level: 1 })).toHaveAccessibleName('Beyond observation. Into discovery.');
  await expect(stardust).toHaveAttribute('data-phrase', '0');
  const scene = page.locator('.saturn-scene');
  await expect(scene).toHaveCSS('animation-play-state', 'running');
  await expect.poll(() => stardust.evaluate(canvas => {
    const hero = canvas.parentElement.getBoundingClientRect();
    const title = canvas.parentElement.querySelector('h1').getBoundingClientRect();
    if (Math.abs(canvas.clientWidth - hero.width) > 2 || Math.abs(canvas.clientHeight - hero.height) > 2
      || canvas.width * canvas.height > 1_350_000) return false;
    const sample = document.createElement('canvas');
    sample.width = 288;
    sample.height = 192;
    const context = sample.getContext('2d');
    context.drawImage(canvas, 0, 0, sample.width, sample.height);
    const farRight = Math.ceil((title.right - hero.left + 90) / hero.width * sample.width);
    return context.getImageData(farRight, 0, sample.width - farRight, sample.height).data
      .some((value, index) => index % 4 === 3 && value > 6);
  }), { intervals: [100, 180, 240], timeout: 20000 }).toBe(true);
  await expect(stardust).not.toHaveAttribute('data-phrase', '0', { timeout: 20000 });
  await expect(page.getByRole('button', { name: 'Pause ambient motion' })).toHaveCount(0);
  await page.getByRole('link', { name: 'Accessibility', exact: true }).press('Enter');
  await page.getByRole('checkbox', { name: 'Reduce motion' }).check();
  await page.getByRole('link', { name: 'NVIP home' }).click();
  await expect(page.locator('.static-headline')).toHaveCSS('opacity', '1');
  await expect(page.locator('.hero-saturn')).toHaveCSS('opacity', '1');
  await expect(scene).toHaveCSS('animation-name', 'none');
  await expect(page.locator('.ambient-sky--landing')).toHaveAttribute('data-motion', 'paused');
  await page.reload();
  await expect(page.locator('.ambient-sky--landing')).toHaveAttribute('data-motion', 'paused');
  await page.getByRole('link', { name: 'Accessibility', exact: true }).click();
  await expect(page.getByRole('checkbox', { name: 'Reduce motion' })).toBeChecked();
});

test('the responsive Cassini mosaic drifts slowly, suspends offscreen and keeps its animation under device motion reduction', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ colorScheme: 'dark', reducedMotion: 'no-preference' });
  await page.goto('/');
  const image = page.locator('.hero-saturn');
  await expect.poll(() => image.evaluate(element => element.currentSrc)).toContain('cassini-saturn-jewel-mobile.webp');
  const scene = page.locator('.saturn-scene');
  const rotation = page.locator('.saturn-clouds');
  await expect(scene).toHaveCSS('animation-duration', '56s');
  const initial = await scene.evaluate(element => getComputedStyle(element).transform);
  await expect.poll(() => scene.evaluate(element => getComputedStyle(element).transform)).not.toBe(initial);
  await expect(rotation).toHaveAttribute('data-ready', 'true');
  await expect.poll(() => rotation.evaluate(video => video.currentTime)).toBeGreaterThan(.1);
  expect(await rotation.evaluate(video => video.playbackRate)).toBe(.45);
  await page.locator('#destinations').scrollIntoViewIfNeeded();
  await expect(scene).toHaveCSS('animation-play-state', 'paused');
  await expect.poll(() => rotation.evaluate(video => video.paused)).toBe(true);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await expect(scene).toHaveCSS('animation-name', 'saturn-drift');
  await expect(scene).toHaveCSS('animation-play-state', 'paused');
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
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.goto('/#voices');
  const scene = page.getByRole('region', { name: 'The voice of starlight.' });
  const audio = scene.locator('audio');
  const level = () => scene.locator('.encounter-picture').evaluate(element => Number(element.style.getPropertyValue('--voice-level')));
  const halo = () => scene.locator('.encounter-limb').evaluate(element => Number(getComputedStyle(element).opacity));
  expect(await audio.getAttribute('src')).toBeNull();
  await scene.getByText('Read the transcript', { exact: true }).click();
  await expect(scene.getByText(/Scientists compare observations/)).toBeVisible();
  await scene.getByRole('button', { name: 'Play narration' }).click();
  await expect.poll(() => audio.evaluate((element) => element.currentTime)).toBeGreaterThan(0);
  await expect.poll(level).toBeGreaterThan(.06);
  await expect.poll(halo).toBeGreaterThan(.04);
  await audio.evaluate((element) => { element.currentTime = 3.3; });
  await expect(scene.locator('[data-speaking]')).toContainText('It is too far away');
  await audio.evaluate((element) => { element.currentTime = element.duration - .12; });
  await expect(scene.locator('.encounter-caption')).toContainText('The shadow');
  await scene.getByRole('button', { name: 'Pause narration' }).click();
  await expect.poll(() => audio.evaluate((element) => element.paused)).toBe(true);
  await expect.poll(level).toBe(0);
  await expect.poll(halo).toBe(0);
  await scene.getByRole('button', { name: 'Resume narration' }).click();
  await expect.poll(() => audio.evaluate((element) => element.paused)).toBe(false);
  await expect.poll(level).toBeGreaterThan(.06);
  await audio.evaluate((element) => { element.currentTime = element.duration - .12; });
  await expect(scene.locator('.encounter-caption')).toContainText('Evidence in the light');
  await expect.poll(level).toBeGreaterThan(.06);
  await expect(scene.getByRole('link', { name: /measured WASP-39 b transit light curves/ })).toBeVisible();
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await expect.poll(level).toBeGreaterThan(0);
  await scene.getByRole('button', { name: 'Stop narration' }).click();
  await expect.poll(() => audio.evaluate((element) => element.currentTime)).toBe(0);
  await scene.getByRole('button', { name: 'Play narration' }).click();
  const player = await audio.elementHandle();
  await page.getByRole('link', { name: 'Sign in', exact: true }).last().click();
  await expect(page).toHaveURL('/login');
  await expect.poll(() => player.evaluate(element => element.paused)).toBe(true);
});

test('orbital links stay clear of the preview and retain conventional touch navigation', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await preview(page);
  const orbit = page.getByRole('navigation', { name: 'Orbital workspace navigation' });
  const link = orbit.getByRole('link', { name: 'Earth Observation', exact: true });
  await expect(orbit.getByRole('link')).toHaveCount(4);
  await expect(page.getByText('Browse destination cards', { exact: true })).toHaveCount(0);
  await expect(orbit.getByRole('link', { name: 'Analytics & Insights' })).toHaveAttribute('href', '/analytics/scientific');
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
  await expect(link).toBeVisible();
  await link.press('Enter');
  await expect(page).toHaveURL(/\/earth\/gallery$/);
});
