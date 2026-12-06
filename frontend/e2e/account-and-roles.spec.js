import { expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { mockCatalog, preview, syntheticCandidate, test } from './helpers/navigation.js';

const auditDialog = (page) => new AxeBuilder({ page })
  .include('dialog[open]')
  .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
  .analyze();

test('pre-registration dialogs explicitly list Explorer inclusions, Researcher exclusions, and Researcher access', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light', reducedMotion: 'no-preference' });
  await page.goto('/');

  await page.getByRole('button', { name: 'Learn more about the Explorer role' }).click();
  const dialog = page.locator('dialog[open]');
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole('heading', { name: 'Your access' })).toBeVisible();
  await expect(dialog.getByText('Exoplanet Candidate Catalog and candidate profiles')).toBeVisible();
  await expect(dialog.getByText('Full Earth Observation')).toBeVisible();
  await expect(dialog.getByRole('heading', { name: 'Researcher-exclusive features' })).toBeVisible();
  await expect(dialog.getByText('Light Curve Image Classification')).toBeVisible();
  await expect(dialog.getByText('Analytics & Insights')).toBeVisible();
  expect((await auditDialog(page)).violations.map(({ id }) => id)).toEqual([]);
  await page.keyboard.press('Escape');

  await page.goto('/register');
  await page.getByRole('button', { name: 'Learn more about the Researcher role' }).click();
  await expect(dialog).toBeVisible();
  await expect(dialog.getByRole('heading', { name: 'Included Researcher access' })).toBeVisible();
  await expect(dialog.getByText('All Explorer capabilities')).toBeVisible();
  await expect(dialog.getByText('Both Scientific Literature modes')).toBeVisible();
  await expect(dialog.getByText('Dashboard Builder and CSV/Parquet workflows')).toBeVisible();
  expect((await auditDialog(page)).violations.map(({ id }) => id)).toEqual([]);
  await page.keyboard.press('Escape');
});

test('Explorer candidate profile locks Light Curve Lab and opens Researcher-exclusive popup in place', async ({ page }) => {
  await mockCatalog(page);
  await preview(page, 'Explorer');
  await page.goto(`/exoplanets/catalog/${syntheticCandidate}?mission=Kepler`);

  const lcLink = page.getByRole('link', { name: 'Light Curve Lab' }).last();
  await expect(lcLink).toHaveAttribute('data-researcher-locked', 'true');
  await lcLink.click();

  const dialog = page.getByRole('dialog', { name: 'Go beyond exploration.' });
  await expect(dialog).toContainText('Light Curve Lab requires a Researcher account.');
  await expect(page).toHaveURL(new RegExp(`/exoplanets/catalog/${syntheticCandidate}\\?mission=Kepler$`));
  await dialog.getByRole('button', { name: 'Continue exploring' }).click();
  await expect(dialog).toBeHidden();
  await expect(page).toHaveURL(new RegExp(`/exoplanets/catalog/${syntheticCandidate}\\?mission=Kepler$`));
});

test('Account & Settings surfaces server errors, updates name/password via API fixtures, and Companion voice defaults to 100%', async ({ page }) => {
  await page.route('**/api/web/auth/me', (route) => route.fulfill({
    json: { user: { name: 'Zeina Emad', email: 'zeina@example.test', user_id: 'user-1', role: 'explorer' } },
  }));
  await page.route('**/api/web/auth/profile', async (route) => {
    const body = route.request().postDataJSON();
    await route.fulfill({
      json: { user: { name: body.name, email: 'zeina@example.test', user_id: 'user-1', role: 'explorer' } },
    });
  });

  let attempts = 0;
  await page.route('**/api/web/auth/password', async (route) => {
    attempts++;
    if (attempts === 1) {
      return route.fulfill({ status: 401, json: { error: 'Current password is incorrect.' } });
    }
    if (attempts === 2) {
      return route.fulfill({
        json: { user: { name: 'Zeina Updated', email: 'zeina@example.test', user_id: 'user-1', role: 'explorer' } },
      });
    }
    return route.fulfill({ status: 404, json: { error: 'Unknown endpoint.' } });
  });

  await page.goto('/account');
  await expect(page.getByRole('heading', { name: 'Zeina Emad' })).toBeVisible();
  await expect(page.getByText('Account roles are fixed at registration.')).toBeVisible();

  await page.getByLabel('Full name').fill('Zeina Updated');
  await page.getByRole('button', { name: 'Save profile changes' }).click();
  await expect(page.getByText('Account profile updated.')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Zeina Updated' })).toBeVisible();

  await page.getByLabel('Current password').fill('WrongCurrentPass123!');
  await page.getByLabel('New password', { exact: true }).fill('BrandNewStrongPass123!');
  await page.getByLabel('Confirm new password').fill('BrandNewStrongPass123!');
  await page.getByRole('button', { name: 'Update password' }).click();
  await expect(page.getByRole('alert')).toHaveText('Current password is incorrect.');

  await page.getByRole('button', { name: 'Update password' }).click();
  await expect(page.getByText('Password updated and session security rotated.')).toBeVisible();

  await page.getByLabel('Current password').fill('BrandNewStrongPass123!');
  await page.getByLabel('New password', { exact: true }).fill('AnotherStrongPass456!');
  await page.getByLabel('Confirm new password').fill('AnotherStrongPass456!');
  await page.getByRole('button', { name: 'Update password' }).click();
  await expect(page.getByRole('alert')).toHaveText('Account updates are temporarily unavailable. Try again later.');

  await page.goto('/accessibility');
  await expect(page.getByLabel(/Voice volume/)).toHaveValue('100');
  await expect(page.getByLabel(/Effects volume/)).toHaveValue('30');
});
