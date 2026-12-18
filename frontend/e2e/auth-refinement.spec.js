import { AxeBuilder } from '@axe-core/playwright';
import { expect } from '@playwright/test';
import { preferenceKey } from '../src/features/accessibility/preferences.js';
import { test } from './helpers/navigation.js';

const email = 'auth-ui@example.test';
const password = 'example-password';

test('sign-in validates locally, reports rejected credentials generically, and clears stale errors', async ({ page }) => {
  const requests = [];
  await page.route('**/api/web/auth/login', (route) => {
    requests.push(route.request().postDataJSON());
    return route.fulfill({ status: 401, json: { error: 'Raw server detail must stay private.' } });
  });
  await page.goto('/login');
  const address = page.getByLabel('Email address');
  const secret = page.getByLabel('Password', { exact: true });
  const submit = page.getByRole('button', { name: 'Sign in', exact: true });

  await submit.click();
  await expect(address).toBeFocused();
  await expect(address).toHaveAccessibleDescription('Enter your email address.');
  await expect(secret).toHaveAccessibleDescription('Enter your password.');
  await expect(address).toHaveAttribute('aria-invalid', 'true');
  await address.fill('invalid@example');
  await expect(address).toHaveAccessibleDescription('Enter a valid email address.');
  await secret.fill(password);
  await secret.press('Enter');
  await expect(address).toBeFocused();
  expect(requests).toHaveLength(0);

  await address.fill(email);
  await expect(address).not.toHaveAttribute('aria-invalid', 'true');
  await submit.click();
  const alert = page.getByRole('alert');
  await expect(alert).toHaveText('Username or password is incorrect');
  await expect(page.locator('.auth-recovery').getByRole('link', { name: 'Create an account' })).toHaveAttribute('href', '/register');
  await expect(address).not.toHaveAttribute('aria-invalid', 'true');
  expect(requests).toEqual([{ email, password }]);
  await secret.fill('different-password');
  await expect(alert).toHaveCount(0);
});

test('one mobile submit waits through a minute of database startup', async ({ page }) => {
  test.setTimeout(110_000);
  await page.setViewportSize({ width: 390, height: 844 });
  let started, ready = false;
  const logins = [];
  await page.route('**/api/web/auth/prepare', route => {
    started ??= Date.now();
    expect(route.request().method()).toBe('POST');
    expect(route.request().postDataJSON()).toEqual({});
    expect(route.request().headers()['x-nvip-request']).toBe('1');
    ready = Date.now() - started >= 60_000;
    return route.fulfill({ status: ready ? 200 : 202, json: { ready } });
  });
  await page.route('**/api/web/auth/login', route => {
    logins.push({ ready, body: route.request().postDataJSON() });
    return route.fulfill({ json: { user: { user_id: 'cold-login-test', name: 'First Login', role: 'explorer' } } });
  });
  await page.goto('/login');
  await expect(page.getByLabel('Email address')).toBeVisible();
  expect(started).toBeUndefined();
  await page.getByLabel('Email address').fill(email);
  await expect.poll(() => started).toBeTruthy();
  await page.getByLabel('Password', { exact: true }).fill(password);
  const submit = page.getByRole('button', { name: 'Sign in', exact: true });
  await submit.click();
  await expect(submit).toBeDisabled();
  await expect(page.getByText(/Connecting to the database/)).toBeInViewport();
  const progress = page.getByRole('progressbar', { name: 'Connecting' });
  await expect(progress).toBeVisible();
  await expect(progress).not.toHaveAttribute('value');
  await expect(page.locator('.auth-connecting')).not.toContainText(/elapsed|[0-9]/i);
  expect(logins).toHaveLength(0);
  await expect(page).toHaveURL('/hub', { timeout: 85_000 });
  expect(logins).toEqual([{ ready: true, body: { email, password } }]);
});

test('one submit signs in when the database is briefly starting', async ({ page }) => {
  let requests = 0;
  await page.route('**/api/web/auth/login', route => {
    requests += 1;
    return requests === 1
      ? route.fulfill({ status: 503, json: { code: 'login_not_started' } })
      : route.fulfill({ json: { user: { user_id: 'first-login-test', name: 'First Login', role: 'explorer' } } });
  });
  await page.goto('/login');
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL('/hub');
  expect(requests).toBe(2);
});

for (const [routeName, submitLabel] of [['login', 'Sign in'], ['register', 'Create Student account']]) {
  test(`${routeName} distinguishes connection failures and service unavailability and allows retry`, async ({ page }) => {
    let unavailable = false;
    await page.route(`**/api/web/auth/${routeName}`, route => unavailable
      ? route.fulfill({ status: 503, json: { error: 'Internal account infrastructure detail' } })
      : route.abort('internetdisconnected'));
    await page.goto(`/${routeName}`);
    await page.getByLabel('Email address').fill(email);
    await page.getByLabel('Password', { exact: true }).fill(password);
    if (routeName === 'register') {
      await page.getByLabel('Full name').fill('Test Explorer');
      await page.getByLabel('Confirm password', { exact: true }).fill(password);
    }
    const submit = page.getByRole('button', { name: submitLabel, exact: true });
    await submit.click();
    await expect(page.getByRole('alert')).toHaveText('Could not connect. Check your internet connection and try again.');
    unavailable = true;
    await submit.click();
    await expect(page.getByRole('alert')).toHaveText('The account service is unavailable. Try again shortly.');
  });
}

test('registration reports the password rules and mismatch and keeps account conflicts private', async ({ page }) => {
  const requests = [];
  let status = 400;
  await page.route('**/api/web/auth/register', (route) => {
    requests.push(route.request().postDataJSON());
    return route.fulfill({ status, json: { error: status === 409 ? 'Unable to create this account. Try signing in.' : 'Invalid request.' } });
  });
  await page.goto('/register?role=researcher');
  const name = page.getByLabel('Full name');
  const address = page.getByLabel('Email address');
  const secret = page.getByLabel('Password', { exact: true });
  const confirmation = page.getByLabel('Confirm password', { exact: true });
  const submit = page.getByRole('button', { name: 'Create Researcher account' });

  await submit.click();
  await expect(name).toBeFocused();
  await expect(name).toHaveAccessibleDescription('Enter your full name.');
  await expect(address).toHaveAccessibleDescription('Enter your email address.');
  await expect(confirmation).toHaveAccessibleDescription('Confirm your password.');
  await name.fill('Test Researcher');
  await address.fill('invalid@example');
  await expect(address).toHaveAccessibleDescription('Enter a valid email address.');
  await address.fill(email);
  await secret.fill('short');
  await confirmation.fill('short');
  await submit.click();
  await expect(secret).toBeFocused();
  await expect(page.locator('#password-error')).toHaveText('Use at least 12 characters.');

  const tooLong = 'a'.repeat(129);
  await secret.fill(tooLong);
  await confirmation.fill(tooLong);
  await expect(page.locator('#password-error')).toHaveText('Use no more than 128 characters.');
  await secret.fill(password);
  await submit.click();
  await expect(confirmation).toBeFocused();
  await expect(confirmation).toHaveAccessibleDescription('Passwords do not match.');
  expect(requests).toHaveLength(0);

  const twelveCharacters = '🌙'.repeat(12);
  await secret.fill(twelveCharacters);
  await confirmation.fill(twelveCharacters);
  await expect(confirmation).not.toHaveAttribute('aria-invalid', 'true');
  await expect(secret).toHaveAccessibleDescription('Use 12 to 128 characters.');
  await submit.click();
  const alert = page.getByRole('alert');
  const signIn = page.locator('.auth-availability').getByRole('link', { name: 'Sign in' });
  await expect(alert).toHaveText('Check your name, email address and password, then try again.');
  await expect(signIn).toHaveCount(0);
  status = 409;
  await submit.click();
  await expect(alert).toHaveText('Could not create your account. Check your details and try again.');
  await expect(signIn).toBeVisible();
  await expect(address).not.toHaveAttribute('aria-invalid', 'true');
  await expect(page.getByRole('link', { name: 'Sign in', exact: true })).toHaveCount(1);
  expect(requests).toEqual(Array(2).fill({ name: 'Test Researcher', role: 'researcher', email, password: twelveCharacters }));
  await address.fill('updated@example.test');
  await expect(alert).toHaveCount(0);
  await expect(page.locator('.auth-switch').getByRole('link', { name: 'Sign in' })).toBeVisible();
});

test('the three password toggles keep values, layout, and keyboard or input focus', async ({ page }) => {
  let submissions = 0;
  await page.route('**/api/web/auth/{login,register}', (route) => {
    submissions++;
    return route.fulfill({ status: 503 });
  });
  await page.goto('/login');
  const secret = page.getByLabel('Password', { exact: true });
  await secret.fill(password);
  const before = await secret.boundingBox();
  await expect(secret).toHaveAttribute('type', 'password');
  await page.getByRole('button', { name: 'Show password', exact: true }).click();
  await expect(secret).toHaveAttribute('type', 'text');
  await expect(secret).toBeFocused();
  expect(await secret.boundingBox()).toEqual(before);
  await page.keyboard.press('Tab');
  const hide = page.getByRole('button', { name: 'Hide password', exact: true });
  await expect(hide).toBeFocused();
  await expect(hide).toHaveCSS('outline-style', 'solid');
  await page.keyboard.press('Space');
  await expect(secret).toHaveAttribute('type', 'password');
  await expect(secret).toHaveValue(password);
  await page.keyboard.press('Enter');
  await expect(secret).toHaveAttribute('type', 'text');

  await page.getByRole('link', { name: 'Create an account' }).click();
  await expect(page).toHaveURL('/register');
  await expect(secret).toHaveAttribute('type', 'password');
  await expect(secret).toBeEmpty();
  const confirmation = page.getByLabel('Confirm password', { exact: true });
  await expect(confirmation).toHaveAttribute('type', 'password');
  await secret.fill(password);
  await confirmation.fill(password);
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Show confirm password' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(confirmation).toHaveAttribute('type', 'text');
  await expect(secret).toHaveAttribute('type', 'password');

  await page.getByRole('button', { name: 'Show password', exact: true }).click();
  await expect(secret).toHaveAttribute('type', 'text');
  await page.getByRole('button', { name: 'Hide confirm password' }).click();
  await expect(confirmation).toHaveAttribute('type', 'password');
  await expect(secret).toHaveAttribute('type', 'text');
  await page.getByRole('button', { name: 'Hide password', exact: true }).click();
  await expect(secret).toHaveAttribute('type', 'password');
  await expect(secret).toHaveValue(password);
  await expect(confirmation).toHaveValue(password);
  expect(submissions).toBe(0);
});

function contrast(foreground, background) {
  function luminance(rgb) {
    const [r, g, b] = rgb.match(/[\d.]+/g).slice(0, 3).map((channel) => {
      const value = Number(channel) / 255;
      return value <= .04045 ? value / 12.92 : ((value + .055) / 1.055) ** 2.4;
    });
    return .2126 * r + .7152 * g + .0722 * b;
  }
  const [high, low] = [luminance(foreground), luminance(background)].sort((a, b) => b - a);
  return (high + .05) / (low + .05);
}

for (const [theme, width, highContrast] of [['dark', 1440, false], ['light', 390, false], ['light', 320, true]]) {
  test(`${theme} at ${width}px keeps errors readable and password controls inside the fields`, async ({ page }) => {
    await page.setViewportSize({ width, height: 850 });
    await page.emulateMedia({ colorScheme: theme });
    if (highContrast) await page.addInitScript(key => localStorage.setItem(key, JSON.stringify({ high_contrast: true, text_scale: 200 })), preferenceKey);
    await page.goto('/login');
    const submit = page.getByRole('button', { name: 'Sign in', exact: true });
    const address = page.getByLabel('Email address');
    const secret = page.getByLabel('Password', { exact: true });
    await submit.click();
    const inline = page.locator('#password-error');
    const main = page.locator('.auth-main');
    const [inlineColor, mainBackground, borderColor, fieldBackground] = await Promise.all([
      inline.evaluate(el => getComputedStyle(el).color), main.evaluate(el => getComputedStyle(el).backgroundColor),
      secret.evaluate(el => getComputedStyle(el).borderTopColor), secret.evaluate(el => getComputedStyle(el).backgroundColor),
    ]);
    expect(contrast(inlineColor, mainBackground)).toBeGreaterThanOrEqual(4.5);
    expect(contrast(borderColor, fieldBackground)).toBeGreaterThanOrEqual(3);
    const toggle = page.getByRole('button', { name: 'Show password', exact: true });
    const [fieldBox, toggleBox] = await Promise.all([secret.boundingBox(), toggle.boundingBox()]);
    expect(toggleBox.x + toggleBox.width).toBeLessThanOrEqual(fieldBox.x + fieldBox.width);
    expect(toggleBox.y + toggleBox.height).toBeLessThanOrEqual(fieldBox.y + fieldBox.height);
    await address.fill(email);
    await secret.fill(password);
    await submit.click();
    const alert = page.getByRole('alert');
    await expect(alert).toHaveText('The account service is unavailable. Try again shortly.');
    const [alertColor, errorColor, alertBackground] = await alert.evaluate((el) => {
      const surface = getComputedStyle(el.closest('.auth-availability'));
      return [getComputedStyle(el).color, surface.color, surface.backgroundColor];
    });
    expect(alertColor).toBe(errorColor);
    expect(contrast(alertColor, alertBackground)).toBeGreaterThanOrEqual(4.5);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    const { violations } = await new AxeBuilder({ page }).include('.auth-content')
      .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
    expect(violations.map(({ id, nodes }) => ({ id, nodes: nodes.map(({ target }) => target) }))).toEqual([]);
  });
}

for (const [theme, width] of [['dark', 1440], ['light', 390]]) {
  test.describe(`registration recovery in ${theme} theme`, () => {
    test.use({ viewport: { width, height: 850 }, colorScheme: theme, isMobile: width < 500, hasTouch: width < 500 });

    test('the generic error and keyboard sign-in action are accessible', async ({ page }) => {
      await page.route('**/api/web/auth/register', route => route.fulfill({
        status: 409, json: { error: 'Unable to create this account. Try signing in.' },
      }));
      await page.goto('/register');
      await page.getByLabel('Full name').fill('Example Explorer');
      const address = page.getByLabel('Email address');
      await address.fill(email);
      await page.getByLabel('Password', { exact: true }).fill(password);
      await page.getByLabel('Confirm password', { exact: true }).fill(password);
      await page.getByRole('button', { name: 'Create Student account' }).click();

      const alert = page.getByRole('alert');
      const recovery = page.locator('.auth-recovery');
      await expect(alert).toHaveText('Could not create your account. Check your details and try again.');
      await expect(recovery).toHaveText('Already have an account? Sign in');
      await expect(address).not.toHaveAttribute('aria-invalid', 'true');
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
      const { violations } = await new AxeBuilder({ page }).include('.auth-content')
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze();
      expect(violations.map(({ id }) => id)).toEqual([]);

      const signIn = recovery.getByRole('link', { name: 'Sign in' });
      await page.getByRole('button', { name: 'Show confirm password' }).focus();
      await page.keyboard.press('Tab');
      await expect(signIn).toBeFocused();
      await page.keyboard.press('Enter');
      await expect(page).toHaveURL('/login');
      await expect(page.getByLabel('Email address')).toHaveValue(email);
    });
  });
}
