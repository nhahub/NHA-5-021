import { expect } from '@playwright/test';
import { test } from './helpers/navigation.js';

test.use({ reducedMotion: 'no-preference' });

test('both planets slide across the same star field and reverse on a second toggle', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.goto('/');
  const toggle = page.getByRole('button', { name: 'Dark theme' });
  const sun = page.locator('.orbit-slide--sun');
  const saturn = page.locator('.orbit-slide--saturn');
  await toggle.click();
  await expect(sun).toHaveAttribute('aria-hidden', 'false');
  await expect(page.locator('.hero-sun')).toHaveCSS('animation-duration', '240s');
  await expect.poll(() => sun.evaluate(el => Math.round(el.getBoundingClientRect().left))).toBe(0);
  expect(await saturn.evaluate(el => el.getBoundingClientRect().right)).toBeLessThan(0);
  await toggle.focus();
  await page.keyboard.press('Enter');
  await expect(saturn).toHaveAttribute('aria-hidden', 'false');
  await expect.poll(() => saturn.evaluate(el => Math.round(el.getBoundingClientRect().left))).toBe(0);
});

for (const width of [390, 1440]) {
  test(`account exits animate, preserve history and wait for successful sign-in at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await page.goto('/earth/gallery?source=bookmark');
    await expect(page).toHaveURL(/\/login$/);
    await page.locator('.auth-layout').evaluate((node) => {
      window.accountDepartures = 0;
      new MutationObserver((changes) => {
        for (const change of changes) {
          if (change.oldValue === 'true') window.accountDepartures++;
        }
      }).observe(node, { attributes: true, attributeOldValue: true, attributeFilter: ['data-departing'] });
    });
    await page.getByRole('link', { name: 'Create an account' }).click();
    await expect(page).toHaveURL(/\/register$/);
    await expect.poll(() => page.evaluate(() => window.accountDepartures)).toBeGreaterThan(0);
    await page.goBack();
    await expect(page).toHaveURL(/\/login$/);
    await expect(page.getByLabel('Email address')).toBeEditable();
    await page.getByLabel('Email address').fill('scene@example.test');
    await page.getByLabel('Password', {exact:true}).fill('example-password');
    await page.getByRole('button', { name:'Sign in', exact:true }).click();
    await expect(page.getByRole('alert')).toBeVisible();
    await expect(page.locator('.auth-layout')).toHaveAttribute('data-departing', 'false');
    const departing = page.locator('.auth-layout');
    await departing.evaluate((node) => {
      window.signInDeparted = false;
      new MutationObserver((changes) => {
        if (node.dataset.departing === 'true' || changes.some(({ oldValue }) => oldValue === 'true')) window.signInDeparted = true;
      }).observe(node, { attributes: true, attributeOldValue: true, attributeFilter: ['data-departing'] });
    });
    await page.route('**/api/web/auth/login', route => route.fulfill({json:{user:{role:'explorer',name:'Scene test'}}}));
    await page.getByRole('button', { name:'Sign in', exact:true }).click();
    await expect(page).toHaveURL(/\/earth\/gallery\?source=bookmark$/);
    expect(await page.evaluate(() => window.signInDeparted)).toBe(true);
    await expect(page.locator('.auth-exit-portal')).toHaveCount(0);
  });
}
