import { AxeBuilder } from '@axe-core/playwright';
import { expect } from '@playwright/test';
import { preferenceKey } from '../src/features/accessibility/preferences.js';
import { enterDestination, openBuilder, preview, test, workspaceLink } from './helpers/navigation.js';
import { generate, upload } from './helpers/dashboard.js';

const settings = (page) => page.getByRole('region', { name: 'Accessibility', exact: true });
const overflow = (page) => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
const fontSize = (page) => page.evaluate(() => getComputedStyle(document.documentElement).fontSize);

function luminance(rgb) {
  const channels = rgb.match(/\d+(?:\.\d+)?/g).slice(0, 3).map((value) => {
    const level = Number(value) / 255;
    return level <= .04045 ? level / 12.92 : ((level + .055) / 1.055) ** 2.4;
  });
  return .2126 * channels[0] + .7152 * channels[1] + .0722 * channels[2];
}

async function contrast(text, surface = text) {
  const [foreground, background] = await Promise.all([
    text.evaluate((node) => getComputedStyle(node).color),
    surface.evaluate((node) => getComputedStyle(node).backgroundColor),
  ]);
  const levels = [luminance(foreground), luminance(background)].sort((a, b) => b - a);
  return (levels[0] + .05) / (levels[1] + .05);
}

test('public preferences apply by keyboard, persist on navigation and refresh, and restore defaults', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.goto('/');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('main')).toBeFocused();
  await page.getByRole('navigation', { name: 'Footer navigation' }).getByRole('link', { name: 'Accessibility and sound' }).press('Enter');
  await expect(page).toHaveTitle('Accessibility and sound | NVIP');
  await expect(page.locator('[data-route-transition]')).toHaveCount(0);
  const panel = settings(page);
  const contrastToggle = panel.getByRole('checkbox', { name: 'High contrast' });
  const size = panel.getByRole('combobox', { name: 'Text size' });
  await expect(contrastToggle).not.toBeChecked();
  await expect(size).toHaveValue('100');
  await expect(panel.getByRole('radio', { name: 'NVIP default' })).toBeChecked();
  await contrastToggle.press('Space');
  await expect(contrastToggle).toBeChecked();
  for (const [value, pixels] of [['125', '20px'], ['150', '24px'], ['200', '32px'], ['100', '16px']]) {
    await size.selectOption(value);
    await expect.poll(() => fontSize(page)).toBe(pixels);
  }
  await size.selectOption('150');
  await panel.getByRole('radio', { name: 'Monochrome' }).check();
  expect(await contrast(panel.getByRole('heading'), panel)).toBeGreaterThan(4.5);
  await page.getByRole('link', { name: 'Sign in', exact: true }).first().click();
  await expect(page.locator('html')).toHaveAttribute('data-chart-palette', 'monochrome');
  await expect(page.locator('html')).toHaveAttribute('data-high-contrast', 'true');
  await page.getByRole('link', { name: 'Accessibility', exact: true }).click();
  await expect(page).toHaveURL(/\/accessibility$/);
  await page.reload();
  await expect(size).toHaveValue('150');
  await panel.getByRole('button', { name: 'Restore accessibility defaults' }).press('Enter');
  await expect(panel.getByRole('status')).toHaveText('Accessibility defaults restored.');
  await expect(contrastToggle).not.toBeChecked();
  await expect(size).toHaveValue('100');
  await expect(page.getByRole('checkbox', { name: 'Master sound' })).toBeChecked();
});

test('landing and Hub links expose their visible names and credit targets', async ({ page }) => {
  await page.goto('/');
  const header = page.getByRole('banner');
  const home = header.getByRole('link', { name: 'Home', exact: true });
  await expect(home).toHaveAttribute('aria-current', 'page');
  await expect(home).toHaveAttribute('title', 'Home');
  await expect(home.locator('svg')).toHaveAttribute('aria-hidden', 'true');
  const navigation = header.getByRole('navigation', { name: 'Main navigation' });
  await expect(navigation.locator('a[href="/methodology"] + a')).toHaveText('Accessibility');
  await navigation.getByRole('link', { name: 'About', exact: true }).press('Tab');
  await expect(navigation.getByRole('link', { name: 'Accessibility', exact: true })).toBeFocused();
  await expect(page.getByRole('link', { name: 'Scroll to explore', exact: true })).toBeVisible();
  const portals = page.locator('.landing-destinations');
  await expect(portals.locator('.card-target')).toHaveCount(4);
  await expect(portals.getByRole('link', { name: 'Exoplanet Explorer', exact: true })).toHaveAttribute('href', '/exoplanets');
  await expect(portals.getByRole('navigation')).toHaveCount(0);
  const media = page.locator('.landing :is(.landing-portal-media, .landing-account-media, .encounter-picture) img');
  const images = await media.evaluateAll(nodes => nodes.map(node => new URL(node.src).pathname));
  expect(new Set(images).size).toBe(5);
  for (const [key, name] of [['earth', 'Earth'], ['exoplanets', 'exoplanet']]) {
    const portal = portals.locator(`#destination-${key}`);
    await expect(portal.getByRole('img', { name: `Interactive 3D rotating ${name} globe` })).toBeVisible();
    await expect(portal.getByText('Procedural 3D globe · NVIP WebGL Visualizer')).toBeVisible();
  }
  const explorer = page.locator('.landing-account[data-destination="exoplanets"]');
  await explorer.getByRole('button', { name: /Image information and credits/ }).press('Enter');
  await expect(explorer.getByRole('link', { name: 'NASA, ESA, CSA, and STScI' }))
    .toHaveAttribute('href', 'https://esawebb.org/images/weic2205a/');
  await page.keyboard.press('Escape');
  const creditDimensions = await page.locator('.image-information > button').evaluateAll((nodes) => nodes.map((node) => {
    const { width, height } = node.getBoundingClientRect();
    return Math.min(width, height);
  }));
  expect(Math.min(...creditDimensions)).toBeGreaterThanOrEqual(24);
  const landing = await new AxeBuilder({ page }).withRules(['label-content-name-mismatch', 'target-size']).analyze();
  expect(landing.violations).toEqual([]);
  await preview(page, 'Researcher');
  const card = page.getByRole('main').getByRole('link', { name: 'Exoplanet Explorer', exact: true });
  await expect(card).toHaveAccessibleDescription(/transit|exoplanet|planet/i);
  const hub = await new AxeBuilder({ page }).withRules(['label-content-name-mismatch', 'target-size']).analyze();
  expect(hub.violations).toEqual([]);
  await card.press('Enter');
  await expect(page).toHaveTitle('Exoplanet Catalog | NVIP');
  await expect(page.locator('#main-content')).toBeFocused();
});

test('320px and 200% text keep public navigation, sign-in, and workspace settings reachable', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 850 });
  await page.addInitScript((key) => localStorage.setItem(key, JSON.stringify({ text_scale: 200, high_contrast: true })), preferenceKey);
  await page.goto('/');
  const menu = page.locator('.menu-toggle');
  await menu.press('Enter');
  const nav = page.getByRole('navigation', { name: 'Main navigation' });
  const entry = nav.getByRole('link', { name: 'Sign in', exact: true });
  const accessibility = nav.getByRole('link', { name: 'Accessibility', exact: true });
  await expect(entry).toBeVisible();
  await nav.getByRole('link', { name: 'About', exact: true }).press('Tab');
  await expect(accessibility).toBeFocused();
  await entry.press('Escape');
  await expect(menu).toBeFocused();
  await expect.poll(() => overflow(page)).toBe(0);
  expect(await contrast(page.getByRole('heading', { level: 1 }), page.locator('.hero-content'))).toBeGreaterThan(4.5);
  const bottom = await page.locator('.hero-content').evaluate((node) => node.getBoundingClientRect().bottom);
  expect(await page.locator('.landing-hero-footer').evaluate((node) => node.getBoundingClientRect().top)).toBeGreaterThanOrEqual(bottom);
  await menu.press('Enter');
  await accessibility.press('Enter');
  await expect(page).toHaveURL('/accessibility');
  await expect(page.locator('#main-content')).toBeFocused();
  await menu.press('Enter');
  await expect(accessibility).toHaveAttribute('aria-current', 'page');
  await preview(page);
  await expect.poll(() => overflow(page)).toBe(0);
  const hubBottom = await page.locator('.hub-welcome').evaluate((node) => node.getBoundingClientRect().bottom);
  expect(await page.locator('.hub-hero-credit').evaluate((node) => node.getBoundingClientRect().top)).toBeGreaterThanOrEqual(hubBottom);
  await enterDestination(page, 'Exoplanet Explorer');
  const disclosure = page.getByText('Accessibility settings', { exact: true });
  await expect(page.locator('#main-content')).toBeFocused();
  await disclosure.press('Enter');
  const picker = settings(page).getByRole('combobox', { name: 'Text size' });
  await expect(picker).toHaveValue('200');
  await expect.poll(() => overflow(page)).toBe(0);
  await settings(page).getByRole('checkbox', { name: 'High contrast' }).press('Escape');
  await expect(disclosure).toBeFocused();
  await expect(picker).not.toBeVisible();
});

test('workspace palette changes preserve light-curve values and expose the measurement table', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await preview(page, 'Researcher');
  await enterDestination(page, 'Exoplanet Explorer');
  await workspaceLink(page, 'Light Curve Lab');
  await page.getByRole('button', { name: 'Upload Your Own Light Curve' }).click();
  await page.getByLabel(/choose or drop a CSV(?: or Parquet)? file/i).setInputFiles({
    name: 'measurements.csv', mimeType: 'text/csv', buffer: Buffer.from('time,flux\n0,10\n1,9\n2,10\n'),
  });
  await page.getByRole('button', { name: 'Apply mapping' }).click();
  await expect(page.getByRole('status').filter({ hasText: 'valid measurements' })).toHaveText('3 valid measurements. 0 excluded.');
  await page.getByText('View valid measurements', { exact: true }).press('Enter');
  const table = page.getByRole('table', { name: 'Valid photometry measurements' });
  await expect(table.getByRole('row').nth(2)).toContainText('9');
  await expect(page.getByText(/Flux range in this view: 9 to 10/)).toBeVisible();
  const graph = page.locator('.lc-graph');
  const data = () => graph.evaluate((node) => node.data?.map((trace) => ({ x: trace.x, y: trace.y })) ?? null);
  const color = () => graph.evaluate((node) => node.data?.[0]?.marker.color ?? '');
  await expect.poll(color).not.toBe('');
  const before = await data();
  const initial = await color();
  await page.getByText('Accessibility settings', { exact: true }).press('Enter');
  for (const [name, expected] of [['Colorblind-friendly', '#8c5b00'], ['Monochrome', '#263241'], ['NVIP default', initial]]) {
    await settings(page).getByRole('radio', { name }).check();
    await expect.poll(color).toBe(expected);
    expect(await data()).toEqual(before);
  }
  await page.getByRole('button', { name: 'Transit Simulator', exact: true }).click();
  const ratio = page.getByRole('slider', { name: 'Planet-to-star radius ratio' });
  await ratio.press('End');
  await expect(page.getByText('12.25%', { exact: true })).toBeVisible();
  const simulatorPlot = page.getByRole('region', { name: 'Transit simulation plot' }).locator('.lc-graph');
  await expect.poll(() => simulatorPlot.evaluate((node) => node.data?.[1]?.marker.symbol)).toBe('diamond');
  const range = () => simulatorPlot.evaluate((node) => node.layout.xaxis.range);
  const beforeZoom = await range();
  await page.getByRole('button', { name: 'Zoom in', exact: true }).press('Enter');
  await expect.poll(range).not.toEqual(beforeZoom);
});

test('generated dashboard retains exact values and controls at 320px with high contrast and enlarged text', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 850 });
  await page.addInitScript((key) => localStorage.setItem(key, JSON.stringify({ text_scale: 200, high_contrast: true,
    chart_palette: 'monochrome' })), preferenceKey);
  await openBuilder(page, 'Researcher');
  await upload(page);
  await generate(page);
  await expect(page.getByText('Dashboard ready.', { exact: true })).toBeVisible();
  await expect.poll(() => overflow(page)).toBe(0);
  const chart = page.locator('.generated-chart').first();
  await expect.poll(() => chart.locator('.analytics-plot').evaluate((node) => node.data?.[0]?.marker.color)).toBe('#fafafa');
  await chart.getByText(/View exact chart values|View displayed observations/).press('Enter');
  await expect(chart.getByRole('table')).toBeVisible();
  await expect(chart.getByRole('button', { name: 'Download chart PNG' })).toBeEnabled();
});
