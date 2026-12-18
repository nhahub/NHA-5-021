import { test, expect } from '@playwright/test';

test('paused researcher signup leaves student signup available', async ({ page }) => {
  await page.route('**/api/pilot/capabilities', route => route.fulfill({ json: { researcher_registration: false } }));
  await page.route('**/api/web/auth/me', route => route.fulfill({ json: { user: null } }));
  await page.goto('/register?role=researcher');
  await expect(page.locator('input[value="researcher"]')).toBeDisabled();
  await expect(page.getByText(/New Researcher accounts are paused/)).toBeVisible();
  await expect(page.locator('.auth-submit')).toBeDisabled();
  await page.locator('label.auth-role').first().click();
  await expect(page.locator('.auth-submit')).toBeEnabled();
});

test('authenticator challenge keeps the first step signed out', async ({ page }) => {
  await page.route('**/api/pilot/capabilities', route => route.fulfill({ json: { mfa: true } }));
  await page.route('**/api/web/auth/me', route => route.fulfill({ json: { user: null } }));
  await page.route('**/api/web/auth/prepare', route => route.fulfill({ json: { ready: true } }));
  await page.route('**/api/web/auth/login', route => route.fulfill({ json: { factor_required: true, user: null } }));
  await page.goto('/login');
  await page.locator('[name="email"]').fill('fixture@example.org');
  await page.locator('[name="password"]').fill('test-fixture-only');
  await page.locator('.auth-submit').click();
  await expect(page.locator('[name="code"]')).toBeVisible();
  await expect(page).toHaveURL(/\/login$/);
});

test('recovery fragment is removed while the form retains the token', async ({ page }) => {
  await page.route('**/api/pilot/capabilities', route => route.fulfill({ json: { recovery: true } }));
  await page.route('**/api/web/auth/me', route => route.fulfill({ json: { user: null } }));
  let submitted;
  await page.route('**/api/web/auth/reset-password', route => {
    submitted = route.request().postDataJSON();
    return route.fulfill({ json: { accepted: true } });
  });
  await page.goto('/account/recover#token=fixture');
  await expect(page.getByText('Choose a new password.')).toBeVisible();
  await expect(page).toHaveURL(/\/account\/recover$/);
  await page.locator('#recovery-password').fill('test-only-password');
  await page.locator('#recovery-confirm').fill('test-only-password');
  await page.getByRole('button', { name: 'Save new password' }).click();
  await expect(page.getByText('Password updated. Sign in again.')).toBeVisible();
  expect(submitted).toEqual({ token: 'fixture', new_password: 'test-only-password' });
});

test('resend needs an email only and leads to verification on mobile', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 700 });
  const email = 'test@example.org';
  const requests = [];
  await page.route('**/api/pilot/capabilities', route => route.fulfill({ json: { verification_mode: 'code', resend_verification: true } }));
  await page.route('**/api/web/auth/me', route => route.fulfill({ json: { user: null } }));
  for (const action of ['send-verification', 'verify-email']) {
    await page.route('**/api/web/auth/' + action, route => {
      requests.push([action, route.request().postDataJSON()]);
      return route.fulfill({ json: { accepted: true } });
    });
  }
  await page.goto('/account/verify');
  const resend = page.getByRole('button', { name: 'Resend code' });
  await resend.click();
  await expect(page.locator('#verify-email')).toBeFocused();
  await page.locator('#verify-email').fill(email);
  await resend.click();
  await expect(page.getByText(/most recent code/)).toBeVisible();
  await page.locator('#verify-code').fill('00112233');
  await page.getByRole('button', { name: 'Verify email' }).click();
  await expect(page.getByText('Your email has been verified.')).toBeVisible();
  expect(requests).toEqual([['send-verification', { email }], ['verify-email', { email, code: '00112233' }]]);
  await expect(page).toHaveURL(/\/account\/verify$/);
});

test('a test account waits for cold SQL and submits registration only once', async ({ page }) => {
  await page.addInitScript(() => {
    document.addEventListener('readystatechange', () => {
      document.documentElement.dataset.nvipSite = 'test';
    }, { once: true });
  });
  let probes = 0;
  let submissions = 0;
  await page.route('**/api/pilot/capabilities', route => route.fulfill({ json: { researcher_registration: false } }));
  await page.route('**/api/web/auth/me', route => route.fulfill({ json: { user: null } }));
  await page.route('**/api/web/auth/prepare', route => route.fulfill({ json: { ready: ++probes > 1 } }));
  await page.route('**/api/web/auth/register', route => {
    submissions++;
    expect(probes).toBeGreaterThan(1);
    return route.fulfill({ status: 201, json: { user: { name: 'Sample Student', role: 'explorer', user_id: 'test-id' } } });
  });
  await page.goto('/register');
  await expect(page.getByText(/Test site only/)).toBeVisible();
  await page.locator('#name').fill('Sample Student');
  await page.locator('#email').fill('student@example.test');
  await page.locator('#password').fill('test-only-password');
  await page.locator('#confirm-password').fill('test-only-password');
  await page.locator('.auth-submit').click();
  await expect(page).toHaveURL('/hub', { timeout: 15000 });
  expect(submissions).toBe(1);
});
