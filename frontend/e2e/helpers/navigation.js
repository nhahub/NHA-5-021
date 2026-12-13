import { expect, test as base } from '@playwright/test';

export const test = base.extend({
  page: async ({ page }, use) => {
    // The suite runs without credentials or a scientific backend.
    await page.route('**/api/**', (route) => route.fulfill({
      status: 503,
      json: { detail: 'Scientific backend is offline in this browser test.' },
    }));
    await use(page);
  },
});

export async function preview(page, role = 'Explorer') {
  await page.route('**/api/web/auth/me', route => route.fulfill({ json: { user: {
    name: 'Test account', user_id: 'test-account', role: role.toLowerCase(),
  } } }));
  await page.goto('/hub');
  await expect(page).toHaveURL(/\/hub$/);
}

export async function workspaceLink(page, name) {
  const sidebar = page.getByRole('navigation', { name: 'Workspace navigation', exact: true });
  const main = page.getByRole('navigation', { name: 'Main navigation' });
  const link = { name, exact: true };
  if (name === 'Home') {
    await page.getByRole('banner').getByRole('link', link).click();
    return;
  }
  if (['Exoplanet Explorer', 'Earth Observation', 'Research Center', 'Analytics & Insights', 'Behind the Science',
    'Account and Settings', 'Accessibility and sound', 'Exploration Hub'].includes(name)) {
    await openMainMenu(page);
    if (['Account and Settings', 'Accessibility and sound'].includes(name)) await main.getByRole('button', { name: 'Profile' }).click();
    else if (name !== 'Exploration Hub') await main.getByRole('button', { name: 'Workspaces' }).click();
    await main.getByRole('link', link).click();
  } else {
    const toolMenu = page.getByRole('button', { name: / tools$/, expanded: false });
    await expect(toolMenu.or(sidebar).first()).toBeVisible();
    if (await toolMenu.isVisible()) await toolMenu.click();
    await sidebar.getByRole('link', link).click();
  }
}

export async function openMainMenu(page) {
  const menu = page.getByRole('button', { name: 'Open menu' });
  const navigation = page.getByRole('navigation', { name: 'Main navigation' });
  await expect(menu.or(navigation).first()).toBeVisible();
  if (await menu.isVisible()) await menu.click();
  await expect(navigation).toBeVisible();
}

export async function openBuilder(page, role = 'Researcher') {
  await preview(page, role);
  await page.locator('main').getByRole('link', { name: 'Analytics & Insights', exact: true }).click();
  await workspaceLink(page, 'Dashboard Builder');
  await expect(page.getByRole('heading', { name: 'Intelligent Dashboard Builder' })).toBeVisible();
}

export async function enterDestination(page, name) {
  await page.locator('main').getByRole('link', { name, exact: true }).click();
}

export const syntheticCandidate = 'SYNTHETIC-08T';

export async function mockCatalog(page) {
  await page.route((url) => url.pathname === '/api/catalog', (route) => {
    const mission = new URL(route.request().url()).searchParams.get('mission');
    const candidate = {
      id: syntheticCandidate, mission: 'Kepler', disposition: 'CANDIDATE',
      priority: 'high priority', score: 80, evidence_coverage: 0.75,
      period_days: 24.5, transit_depth_ppm: 350, planet_radius_earth: 1.7,
    };
    return route.fulfill({ json: { results: mission === 'TESS' ? [] : [candidate] } });
  });
}
