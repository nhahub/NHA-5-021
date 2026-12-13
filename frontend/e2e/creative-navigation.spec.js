import { expect } from '@playwright/test';
import { enterDestination, mockCatalog, openMainMenu, preview, syntheticCandidate, test, workspaceLink } from './helpers/navigation.js';

const workspaces = [
  ['Exoplanet Explorer', 'Exoplanet Catalog', '/exoplanets/catalog'],
  ['Earth Observation', 'Satellite Gallery', '/earth/gallery'],
  ['Research Center', 'Ask NVIP', '/research/assistant'],
  ['Analytics & Insights', 'Dashboard Builder', '/analytics/scientific'],
];

for (const { label, viewport, role, isMobile } of [
  { label: 'desktop Researcher', viewport: { width: 1440, height: 900 }, role: 'researcher', isMobile: false },
  { label: 'mobile Explorer', viewport: { width: 390, height: 844 }, role: 'explorer', isMobile: true },
]) {
  test.describe(label, () => {
    test.use({ viewport, isMobile, hasTouch: isMobile });

    test('a signed-out visitor can explore a destination and choose a registration path', async ({ page }) => {
      await page.goto('/');
      await openMainMenu(page);
      const navigation = page.getByRole('navigation', { name: 'Main navigation' });
      await navigation.getByRole('button', { name: 'Explore' }).click();
      await navigation.getByRole('link', { name: 'Earth Observation' }).click();
      await expect(page).toHaveURL('/#destination-earth');
      await expect(page.locator('#destination-earth-title')).toBeFocused();
      await openMainMenu(page);
      await navigation.getByRole('link', { name: 'Get started' }).click();
      await expect(page.getByRole('heading', { name: 'Find your place in the universe.' })).toBeFocused();
      await page.getByRole('region', { name: 'Find your place in the universe.' }).getByRole('button', { name: /Student/ }).click();
      await page.getByRole('dialog').getByRole('link', { name: 'Begin exploring' }).click();
      await expect(page).toHaveURL('/register?role=explorer');
      await expect(page.getByRole('heading', { name: 'Create your account.' })).toBeVisible();
    });

    test('sign-in, Home and the landing action lead back to the Hub', async ({ page }) => {
      const user = { user_id: 'nav-fixture', name: 'Navigation test account', role };
      let signedIn = false;
      await page.route('**/api/web/auth/me', route => route.fulfill({ json: { user: signedIn ? user : null } }));
      await page.route('**/api/web/auth/login', route => {
        signedIn = true;
        return route.fulfill({ json: { user } });
      });
      await mockCatalog(page);
      await page.goto('/');
      await openMainMenu(page);
      await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Sign in' }).click();
      await page.getByLabel('Email address').fill('navigation@example.test');
      await page.getByLabel('Password', { exact: true }).fill('fixture-password');
      await page.getByRole('button', { name: 'Sign in', exact: true }).click();
      await expect(page).toHaveURL('/hub');
      await workspaceLink(page, 'Home');
      await expect(page).toHaveURL('/');
      await expect(page.getByRole('link', { name: 'Begin your journey' })).toHaveCount(0);
      await page.getByRole('link', { name: 'Open Exploration Hub' }).click();
      await expect(page).toHaveURL('/hub');

    });

    for (const [name, defaultTool, defaultPath] of workspaces) {
      test(`the Hub opens ${name} with the account's tools and breadcrumb`, async ({ page }) => {
        await mockCatalog(page);
        await preview(page, role);
        const studentResearch = name === 'Research Center' && role === 'explorer';
        const path = studentResearch ? '/research/student' : defaultPath;
        const tool = studentResearch ? 'Student Cards & Mission' : defaultTool;
        await enterDestination(page, name);
        if (role === 'explorer' && name === 'Analytics & Insights') {
          const restriction = page.getByRole('dialog');
          await expect(restriction).toContainText('Analytics & Insights requires a Researcher account.');
          await restriction.getByRole('button', { name: 'Continue exploring' }).click();
          await expect(page).toHaveURL('/hub');
          return;
        }
        await expect(page).toHaveURL(path);
        await workspaceLink(page, tool);
        const breadcrumb = page.getByRole('navigation', { name: 'Breadcrumb' });
        await expect(breadcrumb.locator('[aria-current="page"]')).toHaveText(tool);
        await breadcrumb.getByRole('link', { name, exact: true }).click();
        await expect(page).toHaveURL(path);
        await breadcrumb.getByRole('link', { name: 'Exploration Hub' }).click();
        await expect(page).toHaveURL('/hub');
      });
    }

    test('candidate deep links, settings and browser history preserve context', async ({ page }) => {
      await mockCatalog(page);
      await preview(page, role);
      const deepUrl = `/exoplanets/catalog/${syntheticCandidate}?mission=Kepler`;
      await page.goto(deepUrl);
      const breadcrumb = page.getByRole('navigation', { name: 'Breadcrumb' });
      await expect(breadcrumb.getByRole('listitem')).toHaveText(['Home', 'Exploration Hub', 'Exoplanet Explorer', 'Exoplanet Catalog', 'Candidate Observatory']);
      await page.reload();
      await expect(page).toHaveURL(deepUrl);
      await expect(breadcrumb.getByRole('link', { name: 'Exoplanet Catalog' })).toBeVisible();
      await workspaceLink(page, 'Account and Settings');
      await expect(page).toHaveURL('/account');
      await page.getByRole('link', { name: 'Back to previous page' }).click();
      await expect(page).toHaveURL(deepUrl);
      await page.getByRole('link', { name: 'NVIP home', exact: true }).click();
      await expect(page).toHaveURL('/');
      await expect(page.locator('main')).toBeFocused();
      await page.goBack();
      await expect(page).toHaveURL(deepUrl);
      await expect(breadcrumb.locator('[aria-current="page"]')).toHaveText('Candidate Observatory');
      await page.goForward();
      await expect(page).toHaveURL('/');
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(viewport.width + 1);
    });
  });
}

test('a keyboard-operable dropdown dismisses with Escape and outside activation', async ({ page }) => {
  await page.goto('/');
  const explore = page.getByRole('button', { name: 'Explore', exact: true });
  await explore.focus();
  await page.keyboard.press('Enter');
  await page.keyboard.press('Tab');
  const first = page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Exoplanet Explorer' });
  await expect(first).toBeFocused();
  await expect(first).toHaveCSS('outline-style', 'solid');
  await page.keyboard.press('Escape');
  await expect(explore).toBeFocused();
  await expect(explore).toHaveAttribute('aria-expanded', 'false');
  await explore.click();
  await page.locator('.hero-description').click();
  await expect(explore).toHaveAttribute('aria-expanded', 'false');
});
