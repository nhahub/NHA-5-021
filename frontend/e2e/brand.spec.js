import { expect } from '@playwright/test';
import { enterDestination, preview, test } from './helpers/navigation.js';
import { preferenceKey } from '../src/features/accessibility/preferences.js';

test('the orbital mark is shared across lockups and the favicon serves at small sizes', async ({ page }) => {
  await page.addInitScript((key) => localStorage.setItem(key, JSON.stringify({ high_contrast: true })), preferenceKey);
  await page.goto('/');
  const compact = page.getByRole('banner').getByRole('link', { name: 'NVIP home', exact: true });
  const mark = compact.locator('.brand-mark');
  await expect(compact).toBeVisible();
  await expect(mark).toHaveAttribute('aria-hidden', 'true');
  await expect(mark.locator('.brand-monogram')).toHaveCount(1);
  const colors = await mark.evaluate((svg) => [
    getComputedStyle(svg.querySelector('.brand-monogram')).stroke,
    getComputedStyle(svg.querySelector('.brand-body')).fill,
  ]);
  expect(colors[0]).toBe(colors[1]);

  const favicon = await page.locator('link[rel="icon"]').getAttribute('href');
  const asset = await page.request.get(favicon);
  expect(asset.ok()).toBe(true);
  expect(asset.headers()['content-type']).toContain('image/svg+xml');
  const rendered = await page.evaluate(async (url) => {
    const icon = new Image(16, 16);
    icon.src = url;
    await icon.decode();
    return icon.naturalWidth === icon.naturalHeight && icon.naturalWidth > 0;
  }, favicon);
  expect(rendered).toBe(true);

  await page.goto('/login');
  const primary = page.getByRole('banner').getByRole('link', { name: 'NVIP NASA Visual Intelligence Platform Home' });
  await expect(primary).toBeVisible();
  await expect(primary.locator('.brand-orbit-back')).toHaveCount(1);
  await expect(page.getByRole('button', { name: 'Sign in', exact: true })).toBeEnabled();
});

test('contextual navigation keeps a distinct active state and credit links stay underlined', async ({ page }) => {
  await page.addInitScript((key) => localStorage.setItem(key, JSON.stringify({ high_contrast: true })), preferenceKey);
  await page.goto('/');
  const activeStyle = (link) => link.evaluate((node) => {
    const style = getComputedStyle(node);
    return { line: style.textDecorationLine, indicator: style.boxShadow };
  });
  const card = page.locator('.landing-portal').first();
  await expect(card.getByRole('link', { name: 'Exoplanet Explorer' })).toHaveCSS('text-decoration-line', 'none');
  await expect(card.locator('.image-credit')).toHaveCSS('text-decoration-line', 'underline');
  const entry = page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'About' });
  await entry.press('Enter');
  await expect(entry).toHaveAttribute('aria-current', 'page');
  expect(await activeStyle(entry)).toMatchObject({ line: 'none', indicator: expect.stringContaining('inset') });

  await preview(page);
  await enterDestination(page, 'Exoplanet Explorer');
  const discovery = page.getByRole('navigation', { name: 'Workspace navigation' }).getByRole('link', { name: 'Overview', exact: true });
  await expect(discovery).toHaveAttribute('aria-current', 'page');
  expect(await activeStyle(discovery)).toMatchObject({ line: 'none', indicator: expect.stringContaining('inset') });
  await discovery.press('Tab');
  await page.keyboard.press('Shift+Tab');
  await expect(discovery).toBeFocused();
  await expect(discovery).toHaveCSS('outline-style', 'solid');
});

test('both landing role paths use their own primary accent and open the correct registration choice', async ({ page }) => {
  await page.emulateMedia({colorScheme:'dark'});
  await page.goto('/#accounts');
  const section = page.getByRole('region', { name: 'Find your place in the universe.' });
  const centers = await section.locator('.section-heading h2, .section-heading p, .landing-account-note')
    .evaluateAll((nodes) => nodes.map((node) => {
      const rect = node.getBoundingClientRect();
      return { align: getComputedStyle(node).textAlign, midpoint: rect.left + rect.width / 2 };
    }));
  expect(centers).toHaveLength(3);
  for (const item of centers) {
    expect(item.align).toBe('center');
    expect(item.midpoint).toBeCloseTo(centers[0].midpoint, 0);
  }
  const paths = [
    ['Begin exploring', 'Explorer', 'rgb(140, 185, 245)'],
    ['Begin investigating', 'Researcher', 'rgb(185, 166, 233)'],
  ];
  for (const [label, role, color] of paths) {
    await section.getByRole('button', { name: 'Explore ' + role }).click();
    const button = section.getByRole('link', { name: label, exact: true });
    await expect(button).toHaveCSS('background-color', color);
    await button.click();
    await expect(page.getByRole('radio', { name: role, exact: true })).toBeChecked();
    await page.emulateMedia({colorScheme:'dark'});
  await page.goto('/#accounts');
  }
});
