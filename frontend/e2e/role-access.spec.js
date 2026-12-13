import { expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { preferenceKey } from '../src/features/accessibility/preferences.js';
import { openMainMenu, preview, test, workspaceLink } from './helpers/navigation.js';

const restriction = (page) => page.getByRole('dialog', { name: 'Go beyond exploration.' });
const protectedPaths = [
  ['/analytics', 'Analytics & Insights'],
  ['/analytics/scientific', 'Analytics & Insights'],
  ['/analytics/builder', 'Analytics & Insights'],
  ['/exoplanets/light-curves', 'Light Curve Lab'],
  ['/research/workspaces', 'Research Workspaces'],
];
const audit = (page, selector) => new AxeBuilder({ page }).include(selector)
  .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();

async function expectRestriction(page, feature) {
  await expect(restriction(page)).toContainText(feature + ' requires a Researcher account.');
}

test('Explorer sees consistent locks on destination cards, navigation and sidebar shortcuts', async ({ page }, info) => {
  await page.emulateMedia({ colorScheme: 'light', reducedMotion: 'no-preference' });
  await preview(page);
  const hubLink = page.locator('main').getByRole('link', { name: 'Analytics & Insights', exact: true });
  await hubLink.press('Enter');
  await expectRestriction(page, 'Analytics & Insights');
  await expect(page).toHaveURL('/hub');
  const stars = restriction(page).locator('canvas');
  await expect(stars).toHaveAttribute('data-motion', 'running');
  const raster = await stars.evaluate((canvas) => canvas.toDataURL());
  await expect.poll(() => stars.evaluate((canvas) => canvas.toDataURL())).not.toBe(raster);
  await page.screenshot({ path: info.outputPath('explorer-hub-dialog-light.png') });
  expect((await audit(page, 'dialog[open]')).violations.map(({ id }) => id)).toEqual([]);
  await page.keyboard.press('Escape');
  await expect(hubLink).toBeFocused();
  await expect(stars).toHaveCount(0);
  await openMainMenu(page);
  const navigation = page.getByRole('navigation', { name: 'Main navigation' });
  await navigation.getByRole('button', { name: 'Workspaces' }).click();
  const menuLink = navigation.getByRole('link', { name: 'Analytics & Insights' });
  await menuLink.press('Enter');
  await expectRestriction(page, 'Analytics & Insights');
  await page.keyboard.press('Escape');
  await expect(menuLink).toBeFocused();
  await page.goto('/');
  await page.locator('main').getByRole('link', { name: /Analytics & Insights/ }).first().click();
  await expectRestriction(page, 'Analytics & Insights');
  await expect(page).toHaveURL('/');
  await page.goto('/exoplanets/catalog');
  await workspaceLink(page, 'Light Curve Lab');
  await expectRestriction(page, 'Light Curve Lab');
  await expect(page).toHaveURL('/exoplanets/catalog');
  await page.goto('/research/assistant');
  await expect(page).toHaveURL('/research/student');
  await expect(page.locator('[data-route-transition]')).toHaveCount(0);
  await workspaceLink(page, 'Research workspaces');
  await expectRestriction(page, 'Research Workspaces');
});

test('Explorer can classify transit features while advanced forms and requests stay unavailable', async ({ page }, info) => {
  const restricted = [];
  page.on('request', (request) => {
    if (/ImageForm\.jsx|\/api\/(?:classify\/image|priority)/.test(request.url())) restricted.push(request.url());
  });
  await page.emulateMedia({ colorScheme: 'dark' });
  await preview(page);
  await page.route('**/api/classify/tabular', async (route) => {
    expect(route.request().postDataJSON()).toEqual({ mission: 'Kepler', period_days: 9.488, duration_hr: 2.9575, depth_ppm: 615.8 });
    await route.fulfill({ json: {
      classification: 'planet-like transit', decision_score: 0.8,
      score_type: 'uncalibrated decision margin', model: 'test-fixture',
    } });
  });
  await page.goto('/exoplanets/ai-lab');
  await page.getByRole('combobox', { name: /Mission/ }).selectOption('Kepler');
  await page.locator('#analysis-period_days').fill('9.488');
  await page.locator('#analysis-duration_hr').fill('2.9575');
  await page.locator('#analysis-depth_ppm').fill('615.8');
  await page.getByRole('button', { name: 'Analyze features' }).click();
  await expect(page.getByText('planet-like transit', { exact: true }).first()).toBeVisible();
  await page.screenshot({ path: info.outputPath('explorer-ai-analysis-dark.png') });
  expect((await audit(page, '.analysis-modes')).violations.map(({ id }) => id)).toEqual([]);
  for (const feature of ['Light Curve Image Classification', 'Research Prioritization']) {
    const trigger = page.getByRole('button', { name: feature, exact: true });
    await trigger.press('Enter');
    await expectRestriction(page, feature);
    await expect(page.getByRole('button', { name: /Analyze image|Analyze priority/ })).toHaveCount(0);
    await restriction(page).getByRole('button', { name: 'Continue exploring' }).click();
    await expect(trigger).toBeFocused();
  }
  await expect(page.getByText('planet-like transit', { exact: true }).first()).toBeVisible();
  expect(restricted).toEqual([]);
});

test('Explorer uses Student literature and its Researcher mode stays locked on mobile', async ({ page }, info) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.addInitScript((key) => localStorage.setItem(key,
    JSON.stringify({ high_contrast: true, text_scale: 200, reduced_motion: true })), preferenceKey);
  let publicationRequests = 0;
  await page.route('**/api/research/papers?*', (route) => {
    publicationRequests++;
    return route.fulfill({ json: { results: [], next_offset: null } });
  });
  await page.route('**/api/research/knowledge?*', (route) => route.fulfill({ json: { results: [], next_offset: null } }));
  await preview(page);
  await page.goto('/research/literature');
  await expect(page.getByRole('button', { name: /Student mode/ })).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('searchbox', { name: 'Search terms' }).fill('transit');
  const query = page.waitForRequest('**/api/research/knowledge?*');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  expect(new URL((await query).url()).searchParams.get('q')).toBe('transit');
  await expect(page.getByText('No matching sources')).toBeVisible();
  await page.getByRole('button', { name: /Researcher mode/ }).click();
  await expectRestriction(page, 'Researcher literature mode');
  await expect(restriction(page).locator('canvas')).toHaveCount(0);
  expect((await audit(page, 'dialog[open]')).violations.map(({ id }) => id)).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.screenshot({ path: info.outputPath('explorer-literature-dialog-mobile.png') });
  await page.keyboard.press('Escape');
  await expect(page.getByRole('button', { name: /Researcher mode/ })).toBeFocused();
  expect(publicationRequests).toBe(0);
});

test('direct URLs are gated and never load protected tools for Explorers', async ({ page }) => {
  const requests = [];
  page.on('request', (request) => {
    if (/ScientificAnalytics\.jsx|DashboardBuilder\.jsx|LightCurveLab\.jsx|ResearchWorkspaces\.jsx/.test(request.url())) requests.push(request.url());
  });
  await page.addInitScript(() => localStorage.setItem('role', 'researcher'));
  await preview(page);
  await page.goto('/analytics/builder?role=researcher');
  await expectRestriction(page, 'Analytics & Insights');
  await page.reload();
  await expectRestriction(page, 'Analytics & Insights');
  await page.goBack();
  await expect(page).toHaveURL('/hub');
  await page.goForward();
  await expectRestriction(page, 'Analytics & Insights');
  for (const [path, feature] of protectedPaths) {
    await page.goto(path + '?role=researcher');
    await expectRestriction(page, feature);
    await restriction(page).getByRole('button', { name: 'Continue exploring' }).click();
    await expect(page).toHaveURL('/hub');
  }
  expect(requests).toEqual([]);
});

test('an unrecognized or missing authenticated role cannot continue past the session guard', async ({ page }) => {
  let finishSession;
  const pending = new Promise((resolve) => { finishSession = resolve; });
  await page.route('**/api/web/auth/me', async (route) => {
    await pending;
    await route.fulfill({ json: { user: { role: 'administrator' } } });
  });
  await page.goto('/analytics/builder');
  await expect(page).toHaveURL('/analytics/builder');
  await expect(page.getByRole('heading', { name: 'Intelligent Dashboard Builder' })).toHaveCount(0);
  await expect(restriction(page)).toBeHidden();
  finishSession();
  await expect(page).toHaveURL(/\/login/);
  await page.route('**/api/web/auth/me', (route) => route.fulfill({ status: 401, json: { error: 'Your session has ended.' } }));
  await page.goto('/research/workspaces');
  await expect(page).toHaveURL(/\/login/);
});

test('Researcher registration requires explicit sign-out and preserves the Explorer session on cancellation', async ({ page }, info) => {
  let logouts = 0;
  await page.route('**/api/web/auth/logout', (route) => {
    logouts++;
    return route.fulfill({ json: { ok: true } });
  });
  await preview(page);
  const hubLink = page.locator('main').getByRole('link', { name: 'Analytics & Insights', exact: true });
  await hubLink.click();
  await restriction(page).getByRole('link', { name: 'Create a Researcher account' }).click();
  await expect(page).toHaveURL('/register?role=researcher');
  await expect(page.getByRole('heading', { name: 'Create a separate account.' })).toBeVisible();
  expect(logouts).toBe(0);
  await page.getByRole('link', { name: 'Keep my session' }).click();
  await expect(page).toHaveURL('/hub');
  await expect(hubLink).toHaveAttribute('data-researcher-locked', 'true');
  await hubLink.click();
  await restriction(page).getByRole('link', { name: 'Create a Researcher account' }).click();
  await page.screenshot({ path: info.outputPath('researcher-registration-confirmation.png') });
  await page.getByRole('button', { name: 'Sign out and continue' }).click();
  await expect(page.getByRole('radio', { name: 'Researcher' })).toBeChecked();
  expect(logouts).toBe(1);
});

test('Researcher can open advanced workspaces and both literature modes without locks', async ({ page }, info) => {
  await preview(page, 'Researcher');
  for (const [path, heading] of [
    ['/analytics/scientific', 'Scientific Analytics'],
    ['/analytics/builder', 'Intelligent Dashboard Builder'],
    ['/exoplanets/light-curves', 'Light Curve Lab'],
    ['/research/workspaces', /Research Workspaces/i],
  ]) {
    await page.goto(path);
    await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible();
    await expect(page.locator('[data-researcher-locked]')).toHaveCount(0);
  }
  await page.goto('/exoplanets/ai-lab');
  for (const [mode, submit] of [
    ['Light Curve Image Classification', 'Analyze image'],
    ['Research Prioritization', 'Analyze priority'],
    ['Transit Feature Classification', 'Analyze features'],
  ]) {
    await page.getByRole('button', { name: mode, exact: true }).click();
    await expect(page.getByRole('button', { name: submit, exact: true })).toBeVisible();
  }
  await page.screenshot({ path: info.outputPath('researcher-ai-analysis.png') });
  expect((await audit(page, '.analysis-modes')).violations.map(({ id }) => id)).toEqual([]);
  await page.route('**/api/research/papers?*', (route) => route.fulfill({ json: { results: [], next_offset: null } }));
  await page.goto('/research/literature');
  await expect(page.getByRole('button', { name: /Student mode/ })).toHaveAttribute('aria-pressed', 'true');
  const publication = page.getByRole('button', { name: /Researcher mode/ });
  await publication.click();
  await expect(publication).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('searchbox', { name: 'Search terms' }).fill('transit');
  const query = page.waitForRequest('**/api/research/papers?*');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await query;
  await expect(page.getByText('No matching sources')).toBeVisible();
  await expect(restriction(page)).toBeHidden();
});
