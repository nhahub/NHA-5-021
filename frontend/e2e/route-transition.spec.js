import { expect } from '@playwright/test';
import { enterDestination, preview, test, workspaceLink } from './helpers/navigation.js';

test('ready pages complete both phases without showing the delayed indicator', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.goto('/login');
  await page.evaluate(() => {
    window.routePhases = [];
    const phases = window.routePhases;
    new MutationObserver(() => {
      if (document.querySelector('.route-orbits')) phases.push('loading indicator');
      const phase = document.querySelector('[data-route-transition]')?.dataset.routeTransition;
      if (phase && phases.at(-1) !== phase) phases.push(phase);
    }).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['data-route-transition'] });
  });
  await page.getByRole('link', { name: 'Create an account' }).click();
  await expect(page).toHaveURL('/register');
  await expect(page.locator('[data-route-transition]')).toHaveCount(0);
  expect(await page.evaluate(() => window.routePhases)).toEqual(['departing', 'covered', 'arriving']);
});

test('a lazy destination stays covered until ready, then reveals and receives focus', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark', reducedMotion: 'no-preference' });
  let release;
  const gate = new Promise(resolve => { release = resolve; });
  await page.route('**/src/pages/earth/SatelliteGallery.jsx*', async route => {
    await gate;
    await route.continue();
  });
  await preview(page, 'Researcher');
  const overlay = page.locator('[data-route-transition]');
  await enterDestination(page, 'Earth Observation');
  await expect(overlay).toHaveAttribute('data-route-transition', 'departing');
  try {
    await expect(overlay).toHaveAttribute('data-route-transition', 'covered');
    await expect(page.getByRole('status', { name: 'Loading page' })).toBeVisible();
    await expect(page.locator('#main-content h1')).not.toBeVisible();
  } finally { release(); }
  await expect(overlay).toHaveAttribute('data-route-transition', 'arriving');
  await expect(page.locator('#main-content h1')).toBeVisible();
  await expect(overlay).toHaveCount(0);
  await expect(page.locator('#main-content')).toBeFocused();

  await workspaceLink(page, 'Compare images');
  await expect(overlay).toHaveAttribute('data-route-transition', 'departing');
  await expect(page).toHaveURL('/earth/change-detection');
  await expect(overlay).toHaveCount(0);
  await page.goBack();
  await expect(page).toHaveURL('/earth/gallery');
  await expect(overlay).toHaveCount(0);
  await page.goForward();
  await expect(page).toHaveURL('/earth/change-detection');
  await expect(overlay).toHaveCount(0);

  await page.evaluate(() => history.back());
  await expect(overlay).toHaveAttribute('data-route-transition', 'arriving');
  await page.evaluate(() => history.forward());
  await expect(page).toHaveURL('/earth/change-detection');
  await expect(overlay).toHaveCount(0);

  await workspaceLink(page, 'Account and Settings');
  await expect(page).toHaveURL('/account');
  await expect(overlay).toHaveCount(0);
  await workspaceLink(page, 'Home');
  await expect(page).toHaveURL('/');
  await expect(overlay).toHaveCount(0);
});

test('a failed destination import releases the cover', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.route('**/src/pages/earth/SatelliteGallery.jsx*', route => route.abort('failed'));
  await preview(page);
  await enterDestination(page, 'Earth Observation');
  await expect(page).toHaveURL('/earth/gallery');
  await expect(page.getByText('Unexpected Application Error!')).toBeVisible();
  await expect(page.locator('[data-route-transition]')).toHaveCount(0);
});

test('mobile navigation opens immediately for reduced motion and keeps query changes local', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.addInitScript(() => localStorage.setItem('nvip.accessibility.v1', JSON.stringify({ reduced_motion: true })));
  await page.emulateMedia({ colorScheme: 'light', reducedMotion: 'reduce' });
  await page.addInitScript(() => {
    window.routeTransitions = 0;
    new MutationObserver(() => {
      if (document.querySelector('[data-route-transition]')) window.routeTransitions++;
    }).observe(document, { childList: true, subtree: true });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Open menu' }).click();
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Sign in' }).click();
  await expect(page).toHaveURL('/login');
  await page.getByRole('link', { name: 'Create an account' }).click();
  await expect(page).toHaveURL('/register');
  expect(await page.evaluate(() => window.routeTransitions)).toBe(0);

  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.getByRole('button', { name: 'Learn more about the Researcher role' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Choose Researcher' }).click();
  await expect(page).toHaveURL('/register?role=researcher');
  expect(await page.evaluate(() => window.routeTransitions)).toBe(0);
});
