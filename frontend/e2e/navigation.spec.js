import { expect } from '@playwright/test';
import { enterDestination, mockCatalog, openBuilder, preview, syntheticCandidate, test, workspaceLink } from './helpers/navigation.js';
import { button, generate, upload } from './helpers/dashboard.js';

async function tabTo(page, target, limit = 50) {
  for (let step = 0; step < limit; step++) {
    if (await target.evaluate((element) => element === document.activeElement)) return;
    await page.keyboard.press('Tab');
  }
  await expect(target).toBeFocused();
}

async function verifyFocusIndicator(target) {
  const outline = await target.evaluate((element) => {
    const style = getComputedStyle(element);
    return { keyboardFocus: element.matches(':focus-visible'), outline: style.outlineStyle, width: style.outlineWidth };
  });
  expect(outline.keyboardFocus).toBe(true);
  expect(outline.outline).not.toBe('none');
  expect(parseFloat(outline.width)).toBeGreaterThan(0);
}

async function noPageOverflow(page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(2);
}

test('public navigation and the protected development preview guard', async ({ page }) => {
  await page.goto('/');
  const navigation = page.getByRole('navigation', { name: 'Main navigation' });
  await navigation.getByRole('button', { name: 'Explore' }).click();
  await navigation.getByRole('link', { name: 'Browse all destinations' }).click();
  await expect(page).toHaveURL(/\/#destinations$/);
  await navigation.getByRole('link', { name: 'Sign in' }).click();
  await expect(page.getByRole('heading', { name: 'Sign in.' })).toBeVisible();
  await page.getByRole('link', { name: 'Create an account' }).click();
  await expect(page.getByLabel('Email address')).toBeEnabled();
  await page.goto('/analytics/builder');
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole('button',{name:/Preview as/})).toHaveCount(0);
});

test('scientific destination smoke with a synthetic catalog response', async ({ page }) => {
  await mockCatalog(page);
  await preview(page, 'Researcher');
  await enterDestination(page, 'Exoplanet Explorer');
  await workspaceLink(page, 'Exoplanet Catalog');
  await page.getByRole('link', { name: syntheticCandidate + ', Kepler' }).click();
  await expect(page.getByRole('heading', { name: 'Transit measurements' })).toBeVisible();
  await workspaceLink(page, 'Light Curve Lab');
  await expect(page.getByRole('heading', { name: 'Light Curve Lab' })).toBeVisible();
  await workspaceLink(page, 'Earth Observation');
  await workspaceLink(page, 'Satellite Gallery');
  await expect(page.getByRole('heading', { name: 'Satellite Gallery' })).toBeVisible();
  await workspaceLink(page, 'Research Center');
  await workspaceLink(page, 'Scientific Literature');
  await expect(page.getByRole('heading', { level: 1, name: 'Scientific Literature' })).toBeVisible();
  await workspaceLink(page, 'Analytics & Insights');
  await workspaceLink(page, 'Scientific Analytics');
  await expect(page.getByRole('heading', { name: 'Scientific Analytics' })).toBeVisible();
  await workspaceLink(page, 'Dashboard Builder');
  await expect(page.getByRole('heading', { name: 'Intelligent Dashboard Builder' })).toBeVisible();
});

test('settings activate native audio and suppress playback while muted', async ({ page }) => {
  await page.addInitScript(() => {
    const start = OscillatorNode.prototype.start;
    window.oscillatorsStarted = 0;
    OscillatorNode.prototype.start = function (...args) {
      start.apply(this, args);
      window.oscillatorsStarted++;
    };
  });
  await preview(page, 'Researcher');
  await workspaceLink(page, 'Accessibility and sound');
  const master = page.getByRole('checkbox', { name: 'Master sound' });
  const toggle = button(page, 'Background music');
  const tone = button(page, 'Preview tone');
  const started = () => page.evaluate(() => window.oscillatorsStarted);
  await expect(toggle).toHaveAttribute('aria-pressed', 'true');
  await master.uncheck();
  await expect(tone).toBeDisabled();
  await master.check();
  await tone.click();
  await expect(page.getByText('Interface effects are ready.')).toBeVisible();
  await expect.poll(started).toBeGreaterThan(0);
  const earlier = await started();
  // Re-enable sound without playing a tone so the intentional navigation starts outside the cooldown.
  await master.uncheck();
  await master.check();
  await workspaceLink(page, 'Exploration Hub');
  await expect.poll(started).toBeGreaterThan(earlier);
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Accessibility' }).click();
  await toggle.click();
  await expect(toggle).toHaveAttribute('aria-pressed', 'false');
  await expect(master).toBeChecked();
  await expect(tone).toBeEnabled();
  const muted = await started();
  await workspaceLink(page, 'Analytics & Insights');
  await expect(page.getByRole('heading', { name: 'Scientific Analytics' })).toBeVisible();
  await expect.poll(started).toBeGreaterThan(muted);
  await page.reload();
  await expect(toggle).toHaveAttribute('aria-pressed', 'false');
});

test('desktop keyboard access reaches navigation, upload, filters and chart settings', async ({ page }) => {
  await page.goto('/login');
  const skip = page.getByRole('link', { name: 'Skip to account form' });
  await tabTo(page, skip);
  await verifyFocusIndicator(skip);
  await page.keyboard.press('Enter');
  await preview(page, 'Researcher');
  const analytics = page.locator('main').getByRole('link', { name: 'Analytics & Insights', exact: true });
  await tabTo(page, analytics);
  await page.keyboard.press('Enter');
  const builder = page.getByRole('navigation', { name: 'Workspace navigation' }).getByRole('link', { name: 'Dashboard Builder' });
  await tabTo(page, builder);
  await page.keyboard.press('Enter');
  const file = page.getByLabel('Choose or drop a CSV or Parquet file');
  await tabTo(page, file);
  await verifyFocusIndicator(file);
  const chooserPending = page.waitForEvent('filechooser');
  await page.keyboard.press('Enter');
  const chooser = await chooserPending;
  await chooser.setFiles({ name: 'keyboard.csv', mimeType: 'text/csv', buffer: Buffer.from('id,group,value\n001,A,1\n002,A,2\n003,B,3\n004,B,4\n') });
  const add = button(page, 'Add condition');
  await tabTo(page, add);
  await page.keyboard.press('Enter');
  const column = page.getByRole('group', { name: 'Condition 1' }).getByRole('combobox', { name: 'Column', exact: true });
  await tabTo(page, column);
  await verifyFocusIndicator(column);
  await page.keyboard.press('End');
  await expect(column).toHaveValue('column-3');
  const generateButton = button(page, 'Generate dashboard');
  await tabTo(page, generateButton);
  await page.keyboard.press('Enter');
  const addChart = page.getByRole('combobox', { name: 'Chart to add' });
  await tabTo(page, addChart);
  const summary = page.getByRole('region', { name: 'Manage charts' }).locator('summary').filter({ hasText: 'Numeric histogram' });
  await tabTo(page, summary);
  await page.keyboard.press('Enter');
  const title = page.getByRole('textbox', { name: 'Chart title' });
  await tabTo(page, title);
  await verifyFocusIndicator(title);
  await noPageOverflow(page);
});

test.describe('mobile viewport 390 × 844', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

  test('menus close on Escape with focus restored and dashboard controls fit', async ({ page }) => {
    await page.goto('/');
    await noPageOverflow(page);
    const menu = page.locator('.menu-toggle');
    await tabTo(page, menu);
    await verifyFocusIndicator(menu);
    await page.keyboard.press('Enter');
    const destinations = page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: 'Explore' });
    await tabTo(page, destinations);
    await page.keyboard.press('Escape');
    await expect(menu).toBeFocused();
    await expect(menu).toHaveAttribute('aria-expanded', 'false');
    await expect(destinations).toBeHidden();

    await openBuilder(page);
    const sidebar = button(page, 'Analytics & Insights tools');
    await sidebar.focus();
    await page.keyboard.press('Enter');
    await tabTo(page, page.getByRole('navigation', { name: 'Workspace navigation' }).getByRole('link', { name: 'Scientific Analytics' }));
    await page.keyboard.press('Escape');
    await expect(sidebar).toBeFocused();
    await expect(sidebar).toHaveAttribute('aria-expanded', 'false');
    await upload(page);
    await generate(page);
    const csv = button(page, 'Download selected CSV');
    await csv.scrollIntoViewIfNeeded();
    await expect(csv).toBeInViewport({ ratio: 0.5 });
    await noPageOverflow(page);
  });
});
