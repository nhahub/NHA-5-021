import { expect } from '@playwright/test';
import { storageKey } from '../src/features/audio/preferences.js';
import { preferenceKey } from '../src/features/accessibility/preferences.js';
import { preview, test } from './helpers/navigation.js';

const demoRegion = (page) => page.getByRole('region', { name: 'Some discoveries begin with a shadow.' });

test('keyboard scrubbing keeps the planet, brightness and marker in sync', async ({ page }) => {
  await preview(page);
  await page.goto('/#overview');
  const demo = demoRegion(page);
  const position = demo.getByRole('slider', { name: 'Position along the transit path' });
  const brightness = demo.locator('data');
  const geometry = demo.locator('.transit-planet');
  const marker = demo.locator('.transit-marker');
  await expect(demo.getByText('Illustrative simulation')).toBeVisible();
  await expect(page.getByText('From raw data to discovery.')).toHaveCount(0);
  await expect(demo.getByRole('link', { name: 'Light Curve Lab' })).toHaveAttribute('href', '/exoplanets/light-curves');

  await position.press('Home');
  await expect(brightness).toHaveText('100.00% brightness');
  await position.press('PageUp');
  await position.press('PageUp');
  await expect(position).toHaveValue('-90');
  const partialFlux = Number(await brightness.getAttribute('value'));
  expect(partialFlux).toBeGreaterThan(.9804);
  expect(partialFlux).toBeLessThan(1);
  const partialPlanetX = Number(await geometry.getAttribute('cx'));
  expect(partialPlanetX).toBeCloseTo(150 - 53 * .9 * 1.14, 6);

  for (let step = 0; step < 3; step++) await position.press('PageUp');
  await expect(position).toHaveValue('0');
  await expect(position).toHaveAttribute('aria-valuetext', /full transit, 98\.04% brightness/);
  expect(Number(await brightness.getAttribute('value'))).toBeCloseTo(1 - .14 ** 2, 9);
  await expect(geometry).toHaveAttribute('cx', '150');
  expect(Number(await geometry.getAttribute('r'))).toBeCloseTo(53 * .14, 9);
  const samples = (await demo.locator('.transit-curve').first().getAttribute('points')).split(' ');
  const [midX, midY] = samples[120].split(',').map(Number);
  expect(Number(await marker.getAttribute('cx'))).toBeCloseTo(midX, 9);
  expect(Number(await marker.getAttribute('cy'))).toBeCloseTo(midY, 9);

  await position.press('End');
  await expect(brightness).toHaveText('100.00% brightness');
  await position.press('PageDown');
  await position.press('PageDown');
  expect(Number(await brightness.getAttribute('value'))).toBeCloseTo(partialFlux, 9);
  await demo.getByRole('button', { name: 'Reset', exact: true }).press('Enter');
  await expect(position).toHaveValue('-150');

  await demo.getByRole('link', { name: 'Light Curve Lab' }).click();
  await expect(page.getByRole('dialog')).toContainText('Light Curve Lab requires a Researcher account.');
  await expect(page).toHaveURL(/\/#overview$/);
});

test('playback pauses, finishes once, and stops when scrolled away without playing sound', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.addInitScript((key) => {
    localStorage.setItem(key, JSON.stringify({ version: 1, preferences: { enabled: true, effects: false } }));
    const start = OscillatorNode.prototype.start;
    window.transitOscillatorStarts = 0;
    OscillatorNode.prototype.start = function (...args) {
      window.transitOscillatorStarts++;
      return start.apply(this, args);
    };
  }, storageKey);
  await preview(page);
  await page.clock.install();
  await page.goto('/#overview');
  await expect(page.getByRole('button', { name: 'Background music' })).toHaveAttribute('aria-pressed', 'true');
  const demo = demoRegion(page);
  const position = demo.getByRole('slider');
  const play = demo.getByRole('button', { name: 'Play transit' });
  const pause = demo.getByRole('button', { name: 'Pause transit' });
  await demo.getByRole('button', { name: 'Reset', exact: true }).click();
  await expect(position).toHaveValue('-150');
  await play.click();
  await page.clock.runFor(1100);
  await expect(position).not.toHaveValue('-150');
  await pause.click();
  const stopped = await position.inputValue();
  await page.clock.runFor(650);
  await expect(position).toHaveValue(stopped);

  await play.click();
  await page.clock.runFor(180);
  await page.clock.fastForward(8000);
  await expect(play).toBeVisible();
  await expect(position).toHaveValue('150');
  await page.clock.runFor(350);
  await expect(position).toHaveValue('150');
  await play.click();
  await page.clock.runFor(200);
  await page.evaluate(() => window.scrollTo(0, 0));
  await expect(play).toBeVisible();
  const offscreen = await position.inputValue();
  await page.clock.runFor(400);
  await expect(position).toHaveValue(offscreen);
  expect(await page.evaluate(() => window.transitOscillatorStarts)).toBe(0);
});

test('hero content is actionable and a section entrance runs once', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.addInitScript(() => {
    window.overviewEntrances = 0;
    document.addEventListener('animationstart', (event) => {
      if (event.target.id === 'overview' && event.animationName === 'nvip-enter') window.overviewEntrances++;
    });
  });
  await page.goto('/');
  await expect(page.getByRole('link', { name: 'Begin your journey' })).toBeVisible();
  const activeHero = page.locator('.orbit-slide[aria-hidden="false"] .saturn-scene, .orbit-slide[aria-hidden="false"] .hero-sun-sphere[data-ready="true"]');
  await expect(activeHero).toBeVisible();
  const overview = page.locator('#overview');
  await overview.scrollIntoViewIfNeeded();
  await expect(overview).toHaveAttribute('data-revealed', '');
  await expect.poll(() => page.evaluate(() => window.overviewEntrances)).toBe(1);
  await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
  await overview.scrollIntoViewIfNeeded();
  expect(await page.evaluate(() => window.overviewEntrances)).toBe(1);
  await page.getByRole('link', { name: 'Begin your journey' }).press('Enter');
  await expect(page.locator('#accounts-title')).toBeFocused();
});

test('the transit continues playing when the device requests reduced motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await preview(page);
  await page.goto('/#overview');
  const demo = demoRegion(page);
  await demo.getByRole('button', {name:'Play transit'}).click();
  await page.emulateMedia({reducedMotion:'reduce'});
  const position = demo.getByRole('slider');
  await expect(demo.getByRole('button', {name:'Play transit'})).toHaveCount(0);
  const first = await position.inputValue();
  await expect.poll(() => position.inputValue()).not.toBe(first);
  await demo.getByRole('button', {name:'Pause transit'}).click();
  await position.press('End');
  await expect(position).toHaveValue('150');
});

test('local reduced motion allows manual use at 200% text and high contrast', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.setViewportSize({ width: 320, height: 840 });
  await page.addInitScript((key) => localStorage.setItem(key, JSON.stringify({
    reduced_motion: true, high_contrast: true, text_scale: 200,
  })), preferenceKey);
  await preview(page);
  await page.goto('/#overview');
  const demo = demoRegion(page);
  const play = demo.getByRole('button', { name: 'Play transit' });
  const slider = demo.getByRole('slider');
  await expect(play).toHaveCount(0);
  await slider.press('End');
  await expect(slider).toHaveValue('150');
  await demo.getByRole('button', { name: 'Reset', exact: true }).press('Enter');
  await expect(slider).toHaveValue('-150');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
});

test('the landing sections remain available without IntersectionObserver', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.addInitScript(() => { window.IntersectionObserver = undefined; });
  await page.goto('/#destinations');
  await expect(page.locator('#destinations-title')).toBeFocused();
  await expect(page.locator('#destinations')).toHaveCSS('opacity', '1');
  await expect(demoRegion(page)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Learn more about the Researcher role' })).toBeVisible();
});
