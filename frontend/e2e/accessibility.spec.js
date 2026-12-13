import { writeFile } from 'node:fs/promises';
import { AxeBuilder } from '@axe-core/playwright';
import { expect } from '@playwright/test';
import { enterDestination, mockCatalog, openBuilder, preview, syntheticCandidate, test, workspaceLink } from './helpers/navigation.js';
import { button, editor, generate, kepler, upload } from './helpers/dashboard.js';
import { preferenceKey } from '../src/features/accessibility/preferences.js';

const wcag = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22a', 'wcag22aa'];

test('Light Curve Lab sonification controls stay accessible at 320px with 200% text and reduced motion', async ({ page }, info) => {
  await page.setViewportSize({ width: 320, height: 850 });
  await page.addInitScript((key) => localStorage.setItem(key, JSON.stringify({ high_contrast: true, text_scale: 200, reduced_motion: true })), preferenceKey);
  await preview(page, 'Researcher');
  await enterDestination(page, 'Exoplanet Explorer');
  await workspaceLink(page, 'Light Curve Lab');
  await page.getByRole('button', { name: 'Transit Simulator', exact: true }).click();
  const player = page.getByRole('region', { name: 'Light curve sonification' });
  await player.getByLabel('Reference pitch').selectOption('440');
  await expect(player.getByRole('button', { name: 'Play', exact: true })).toBeEnabled();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  const results = await audit(page, info);
  expect(results.violations.map(({ id, nodes }) => [id, nodes.map(({ target }) => target)])).toEqual([]);
});

async function audit(page, info, backend = 'Local frontend state') {
  await page.evaluate(() => document.fonts.ready.then(() => undefined));
  const results = await new AxeBuilder({ page }).withTags(wcag).analyze();
  const report = {
    state: info.title,
    route: new URL(page.url()).pathname,
    backend,
    viewport: page.viewportSize(),
    passes: results.passes.length,
    inapplicable: results.inapplicable.length,
    incomplete: results.incomplete,
    violations: results.violations,
  };
  const nodes = results.violations.reduce((count, violation) => count + violation.nodes.length, 0);
  const review = results.incomplete.reduce((count, item) => count + item.nodes.length, 0);
  console.log('axe ' + report.route + ' | ' + report.state + ': ' + results.violations.length + ' rules, ' + nodes + ' affected nodes, ' + review + ' needs review');
  if (nodes) info.annotations.push({ type: 'Accessibility violations', description: results.violations.map(({ id, impact }) => id + ' (' + impact + ')').join(', ') });
  // Capture the full page. A successful baseline run means the scan completed, even with findings.
  const reportPath = info.outputPath('axe-baseline.json');
  await writeFile(reportPath, JSON.stringify(report, null, 2));
  await info.attach('axe-baseline', { path: reportPath, contentType: 'application/json' });
  expect(results.passes.length + results.violations.length + results.incomplete.length).toBeGreaterThan(0);
  return results;
}

test('public accessibility settings at 320px with high contrast and 200% text', async ({ page }, info) => {
  await page.setViewportSize({ width: 320, height: 850 });
  await page.addInitScript((key) => localStorage.setItem(key, JSON.stringify({ high_contrast: true, text_scale: 200 })), preferenceKey);
  await page.goto('/accessibility');
  await expect(page.getByRole('heading', { name: 'Accessibility and sound' })).toBeVisible();
  await expect(page.getByRole('combobox', { name: 'Text size' })).toHaveValue('200');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  const findings = await audit(page, info);
  expect(findings.violations.map(({ id, nodes }) => [id, nodes.map(({ target }) => target)])).toEqual([]);
});

test('public transit demo at 320px with high contrast, reduced motion and 200% text', async ({ page }, info) => {
  await page.setViewportSize({ width: 320, height: 850 });
  await page.addInitScript((key) => localStorage.setItem(key, JSON.stringify({
    high_contrast: true, reduced_motion: true, text_scale: 200,
  })), preferenceKey);
  await preview(page);
  await page.goto('/#overview');
  const slider = page.getByRole('slider', { name: 'Position along the transit path' });
  await slider.press('End');
  await expect(slider).toHaveValue('150');
  const findings = await audit(page, info);
  expect(findings.violations.map(({ id, nodes }) => [id, nodes.map(({ target }) => target)])).toEqual([]);
});

test('ambient sky and pause control on the public landing', async ({ page }, info) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.goto('/');
  const pause = page.getByRole('button', { name: 'Pause visual motion' });
  await expect(pause).toHaveCount(0);
  await expect(page.locator('.ambient-sky')).toHaveAttribute('data-motion', 'running');
  const active = await audit(page, info);
  expect(active.violations.map(({ id, nodes }) => [id, nodes.map(({ target }) => target)])).toEqual([]);
});

test('Saturn registration at 320px with high contrast and 200% text', async ({ page }, info) => {
  await page.setViewportSize({ width: 320, height: 850 });
  await page.addInitScript((key) => localStorage.setItem(key, JSON.stringify({ high_contrast: true, text_scale: 200 })), preferenceKey);
  await page.goto('/register?role=researcher');
  await expect(page.getByRole('radio', { name: 'Researcher' })).toBeChecked();
  await expect(page.getByLabel(/Glowing gas orbiting/)).toBeVisible();
  const findings = await audit(page, info);
  expect(findings.violations.map(({ id, nodes }) => [id, nodes.map(({ target }) => target)])).toEqual([]);
});

test('Hub ambient motion and pause control at 390px', async ({ page }, info) => {
  await page.setViewportSize({ width: 390, height: 850 });
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await preview(page, 'Researcher');
  await expect(page.getByRole('button', { name: 'Pause visual motion' })).toHaveCount(0);
  await expect(page.locator('.ambient-sky--hub')).toHaveAttribute('data-motion', 'running');
  const findings = await audit(page, info);
  expect(findings.violations.map(({ id, nodes }) => [id, nodes.map(({ target }) => target)])).toEqual([]);
});

for (const [title, route, heading] of [
  ['Public landing', '/', /./],
  ['Login', '/login', 'Sign in.'],
  ['Registration', '/register', 'Create your account.'],
]) {
  test(title, async ({ page }, info) => {
    await page.goto(route);
    await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible();
    await audit(page, info);
  });
}

for (const role of ['Explorer', 'Researcher']) {
  test(role + ' Hub', async ({ page }, info) => {
    await preview(page, role);
    await audit(page, info);
  });
}

for (const [title, destination, child, heading] of [
  ['Exoplanet Explorer default catalog', 'Exoplanet Explorer', null, 'Exoplanet Catalog'],
  ['Light Curve Lab', 'Exoplanet Explorer', 'Light Curve Lab', 'Light Curve Lab'],
  ['Earth Observation default gallery', 'Earth Observation', null, 'Satellite Gallery'],
  ['Research Center default assistant', 'Research Center', null, /What would you like to investigate/],
  ['Scientific Literature availability', 'Research Center', 'Scientific Literature', 'Scientific Literature'],
  ['Analytics default view', 'Analytics & Insights', null, 'Scientific Analytics'],
]) {
  test(title, async ({ page }, info) => {
    if (destination === 'Earth Observation') await page.emulateMedia({ colorScheme: 'light' });
    await preview(page, ['Light Curve Lab', 'Analytics default view', 'Research Center default assistant'].includes(title) ? 'Researcher' : 'Explorer');
    await enterDestination(page, destination);
    if (child) await workspaceLink(page, child);
    await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible();
    const findings = await audit(page, info);
    if (destination === 'Earth Observation') expect(findings.violations.map(({ id }) => id)).toEqual([]);
  });
}

test('Scientific Analytics with rendered scientific plots', async ({ page }, info) => {
  await preview(page, 'Researcher');
  await enterDestination(page, 'Analytics & Insights');
  await workspaceLink(page, 'Scientific Analytics');
  await expect(page.getByRole('heading', { name: 'Scientific Analytics', exact: true })).toBeVisible();
  const plots = page.locator('.analytics-plot').filter({ has: page.locator('.main-svg') });
  await expect(plots).toHaveCount(6);
  const { violations } = await audit(page, info, 'Versioned repository aggregates');
  expect(violations).toEqual([]);
});

test('Scientific Analytics screened cohort and open methodology', async ({ page }, info) => {
  await preview(page, 'Researcher');
  await enterDestination(page, 'Analytics & Insights');
  await workspaceLink(page, 'Scientific Analytics');
  const section = page.getByRole('region', { name: 'Explore catalog cohorts' });
  await section.getByRole('combobox', { name: 'Mission' }).selectOption('TESS');
  await section.getByRole('combobox', { name: 'Disposition' }).selectOption('CP');
  await section.getByRole('combobox', { name: 'Measurement' }).selectOption({ label: 'Planetary radius' });
  await section.getByRole('combobox', { name: 'Analysis cohort' }).selectOption('screened');
  await expect(section.getByRole('status')).toContainText('812 selected records');
  await section.getByText('View exact values', { exact: true }).click();
  await expect(page.locator('.analytics-plot').filter({ has: page.locator('.main-svg') })).toHaveCount(6);
  const { violations } = await audit(page, info, 'Versioned repository aggregates');
  expect(violations).toEqual([]);
});

test('Behind the Science architecture and full text alternative', async ({ page }, info) => {
  await page.goto('/methodology#system-architecture');
  await page.getByRole('button', { name: /Python scientific API/ }).click();
  await page.getByText('Read the full architecture as text').click();
  const { violations } = await audit(page, info, 'Repository architecture and Scientific Analytics snapshot');
  expect(violations).toEqual([]);
});

test.describe('Behind the Science narrow state', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

  test('filtered catalog and Light Curve Gold detail', async ({ page }, info) => {
    await page.goto('/methodology');
    await page.getByRole('combobox', { name: 'Pipeline domain' }).selectOption({ label: 'Light curves' });
    await page.getByRole('button', { name: /^Gold/ }).click();
    await page.getByRole('combobox', { name: 'Dataset domain' }).selectOption('Light curves');
    await expect(page.getByRole('status')).toContainText('5 of 12 datasets');
    const { violations } = await audit(page, info, 'Repository architecture and Scientific Analytics snapshot');
    expect(violations).toEqual([]);
  });
});

for (const profile of [false, true]) {
  test(profile ? 'Candidate profile with synthetic catalog' : 'Catalog with synthetic results', async ({ page }, info) => {
    await mockCatalog(page);
    await preview(page);
    await enterDestination(page, 'Exoplanet Explorer');
    await workspaceLink(page, 'Exoplanet Catalog');
    const candidate = page.getByRole('link', { name: syntheticCandidate + ', Kepler' });
    await expect(candidate).toBeVisible();
    if (profile) {
      await candidate.click();
      await expect(page.getByRole('heading', { name: 'Transit measurements' })).toBeVisible();
    }
    await audit(page, info, 'Synthetic /api/catalog result; no live scientific records');
  });
}

test('AI Analysis Lab with services unavailable', async ({ page }, info) => {
  await preview(page);
  await enterDestination(page, 'Exoplanet Explorer');
  await workspaceLink(page, 'AI Analysis Lab');
  await button(page, 'Show live evaluation').click();
  await expect(page.getByText('Live service availability could not be confirmed.')).toBeVisible();
  await audit(page, info, 'Mocked 503 for model metrics and health; no inference');
});

test('Change Detection Lab shell', async ({ page }, info) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await preview(page);
  await enterDestination(page, 'Earth Observation');
  await workspaceLink(page, 'Compare images');
  await expect(page.getByRole('heading', { name: 'Compare images' })).toBeVisible();
  const findings = await audit(page, info, 'Local controls; the suite did not invoke live satellite analysis');
  expect(findings.violations.map(({ id }) => id)).toEqual([]);
});

for (const state of ['before upload', 'profiled', 'generated', 'filters and chart controls']) {
  test('Dashboard Builder ' + state, async ({ page }, info) => {
    await openBuilder(page);
    if (state !== 'before upload') await upload(page);
    if (state === 'generated' || state === 'filters and chart controls') {
      await generate(page);
      const controls = page.getByRole('button', { name: 'Download chart PNG' });
      await expect(controls).toHaveCount(6);
      for (const control of await controls.all()) await expect(control).toBeEnabled();
    }
    if (state === 'filters and chart controls') {
      await kepler(page);
      await editor(page, /Numeric histogram/);
    }
    await audit(page, info);
  });
}

test('Account settings and enabled sound controls', async ({ page }, info) => {
  await preview(page, 'Researcher');
  await workspaceLink(page, 'Account and Settings');
  await expect(page.getByRole('heading', { level: 1, name: 'Account & Settings' })).toBeVisible();
  await workspaceLink(page, 'Accessibility and sound');
  await expect(page).toHaveURL('/accessibility');
  await expect(page.getByRole('main')).toBeFocused();
  await page.getByRole('checkbox', { name: 'Master sound' }).check();
  await expect(button(page, 'Preview tone')).toBeEnabled();
  const credits = page.getByText('Music credits', { exact: true });
  await credits.focus();
  await expect(credits).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('link', { name: 'CC BY 4.0' })).toBeVisible();
  await audit(page, info);
});

for (const scheme of ['light', 'dark']) {
  test(`Account forms and errors pass Axe in ${scheme}`, async ({ page }, info) => {
    await page.emulateMedia({ colorScheme: scheme });
    if (scheme === 'light') await page.setViewportSize({ width: 390, height: 850 });
    let release;
    const pending = new Promise((resolve) => { release = resolve; });
    await page.route('**/api/web/auth/profile', async (route) => {
      expect(route.request().method()).toBe('PATCH');
      expect(route.request().postDataJSON()).toEqual({ name: 'Test account' });
      await pending;
      return route.fulfill({ status: 503, json: { error: 'Unavailable' } });
    });
    await preview(page, 'Researcher');
    await workspaceLink(page, 'Account and Settings');
    await expect(page.getByRole('heading', { name: 'Profile information' })).toBeVisible();
    await expect(page.getByRole('textbox', { name: 'Email address' })).toHaveCount(0);
    await page.getByRole('button', { name: 'Save profile changes' }).press('Enter');
    await expect(page.getByRole('button', { name: 'Update password' })).toBeDisabled();
    release();
    await expect(page.getByText('Account updates are temporarily unavailable. Try again later.')).toBeVisible();
    await page.getByRole('button', { name: 'Update password' }).press('Space');
    await expect(page.getByText('Enter your current password.', { exact: true })).toBeVisible();
    const results = await audit(page, info, 'Fixture-backed account session and unavailable profile API');
    expect(results.violations.map(({ id, nodes }) => [id, nodes.map(({ target }) => target)])).toEqual([]);
  });
}

test.describe('Mobile baseline', () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

  test('Landing with navigation expanded', async ({ page }, info) => {
    await page.goto('/');
    await button(page, 'Open menu').click();
    const nav = page.getByRole('navigation', { name: 'Main navigation' });
    await nav.getByRole('button', { name: 'Explore', exact: true }).click();
    await expect(nav.getByRole('link', { name: 'Earth Observation', exact: true })).toBeVisible();
    const results = await audit(page, info);
    expect(results.violations.map(({ id }) => id)).toEqual([]);
  });

  test('Generated Dashboard Builder at 390 pixels', async ({ page }, info) => {
    await openBuilder(page);
    await upload(page);
    await generate(page);
    const controls = page.getByRole('button', { name: 'Download chart PNG' });
    await expect(controls).toHaveCount(6);
    for (const control of await controls.all()) await expect(control).toBeEnabled();
    await audit(page, info);
  });
});
