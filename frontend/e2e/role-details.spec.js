import { AxeBuilder } from '@axe-core/playwright';
import { expect } from '@playwright/test';
import { test } from './helpers/navigation.js';
import { preferenceKey } from '../src/features/accessibility/preferences.js';

test('both landing role dialogs keep drifting, trap focus and release the scene on dismissal', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference', colorScheme: 'dark' });
  await page.goto('/#accounts');
  for (const role of ['Student', 'Researcher']) {
    const trigger = page.getByRole('button', { name: `Learn more about the ${role} role` });
    await trigger.press('Enter');
    const dialog = page.getByRole('dialog', { name: role });
    const close = dialog.getByRole('button', { name: 'Close role details' });
    await expect(dialog).toBeVisible();
    await expect(close).toBeFocused();
    await expect(page.locator('html')).toHaveCSS('overflow-y', 'hidden');
    await close.press('Shift+Tab');
    await expect(dialog.getByRole('button', { name: 'Back to roles' })).toBeFocused();
    await page.keyboard.press('Tab');
    await expect(close).toBeFocused();

    const sky = dialog.locator('canvas');
    await expect(sky).toHaveAttribute('data-motion', 'running');
    const frame = () => sky.evaluate((canvas) => canvas.toDataURL());
    const first = await frame();
    await expect.poll(frame).not.toBe(first);
    await page.waitForTimeout(900);
    const later = await frame();
    await expect.poll(frame).not.toBe(later);
    await page.evaluate(() => {
      Object.defineProperty(document, 'hidden', { configurable: true, value: true });
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await expect(sky).toHaveAttribute('data-motion', 'hidden');
    const hidden = await frame();
    await page.waitForTimeout(160);
    expect(await frame()).toBe(hidden);
    await page.evaluate(() => {
      delete document.hidden;
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await expect(sky).toHaveAttribute('data-motion', 'running');

    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
    await expect(sky).toHaveCount(0);
    await expect(trigger).toBeFocused();
    await expect(page.locator('html')).not.toHaveCSS('overflow-y', 'hidden');
  }
});

test('registration separates role details from selection and preserves entered fields', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ colorScheme: 'light', reducedMotion: 'no-preference' });
  await page.addInitScript((key) => localStorage.setItem(key, JSON.stringify({ reduced_motion: true })), preferenceKey);
  await page.goto('/register');
  const name = page.getByLabel('Full name');
  const email = page.getByLabel('Email address');
  const password = page.getByLabel('Password', { exact: true });
  await name.fill('Example Explorer');
  await email.fill('explorer@example.org');
  await password.fill('example-passphrase');

  const researcher = page.getByRole('radio', { name: 'Researcher' });
  const explorer = page.getByRole('radio', { name: 'Student' });
  await explorer.focus();
  for (const [key, choice] of [
    ['ArrowLeft', researcher], ['ArrowDown', explorer], ['ArrowUp', researcher],
    ['ArrowLeft', explorer], ['ArrowRight', researcher],
  ]) {
    await page.keyboard.press(key);
    await expect(choice).toBeChecked();
    await expect(choice).toBeFocused();
  }
  await expect(page.getByRole('dialog')).toBeHidden();
  await expect(page.locator('.role-choice').filter({ has: researcher }).locator('.auth-role')).toHaveCSS('box-shadow', 'none');
  const trigger = page.getByRole('button', { name: 'Learn more about the Student role' });
  await trigger.press('Enter');
  const dialog = page.getByRole('dialog', { name: 'Student' });
  await expect(dialog.locator('canvas')).toHaveAttribute('data-motion', 'paused');
  const results = await new AxeBuilder({ page }).include('dialog[open]')
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
  expect(results.violations.map(({ id }) => id)).toEqual([]);
  await dialog.getByRole('button', { name: 'Back to registration' }).click();
  await expect(researcher).toBeChecked();
  await trigger.press('Enter');
  await dialog.getByRole('button', { name: 'Choose Student' }).click();
  await expect(explorer).toBeChecked();
  await expect(page).toHaveURL('/register?role=explorer');
  await expect(name).toHaveValue('Example Explorer');
  await expect(email).toHaveValue('explorer@example.org');
  await expect(password).toHaveValue('example-passphrase');
});

test('auth heading resolves with a single light sweep and continues when the device requests reduced motion', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light', reducedMotion: 'no-preference' });
  await page.goto('/login');
  const title = page.locator('.auth-editorial-title');
  const lens = title.locator('.auth-editorial-lens');
  await expect(page.locator('.auth-editorial')).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
  await expect(lens).toHaveCSS('animation-name', 'auth-accretion-sweep');
  await expect(lens).toHaveCSS('animation-iteration-count', '1');
  await expect.poll(() => lens.evaluate((node) => node.getAnimations()[0]?.playState)).toBe('finished');
  await page.getByLabel('Email address').fill('viewer@example.org');
  await expect(page.getByLabel('Email address')).toHaveValue('viewer@example.org');
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await expect(lens).toHaveCSS('animation-name', 'auth-accretion-sweep');
  await expect(title).toHaveCSS('opacity', '1');
});
