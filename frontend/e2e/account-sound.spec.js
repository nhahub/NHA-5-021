import { expect } from '@playwright/test';
import { openMainMenu, test } from './helpers/navigation.js';

for (const width of [360, 1366]) {
  test(`initials and delete confirmation at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 760 });
    await page.emulateMedia({ colorScheme: width === 360 ? 'light' : 'dark' });
    const name = 'Ada Test Lovelace';
    let submissions = 0;
    await page.route('**/api/web/auth/me', route => route.fulfill({
      json: { user: submissions === 2 ? null : { name, user_id: 'fixture', role: 'explorer' } },
    }));
    await page.route('**/api/web/auth/delete-check', route => route.fulfill({ json: { available: true } }));
    await page.route('**/api/web/auth/delete', async route => {
      submissions++;
      expect(route.request().headers()['x-nvip-request']).toBe('1');
      expect(route.request().postDataJSON()).toEqual({
        current_password: 'fake-password', confirmation: 'YES I WANT TO DELETE ' + name,
      });
      if (submissions === 1) return route.fulfill({ status: 401, json: { error: 'Current password is incorrect.' } });
      return route.fulfill({ json: { deleted: true, user: null } });
    });
    await page.goto('/account');
    await openMainMenu(page);
    const profile = page.getByRole('button', { name: 'Profile · ' + name });
    await expect(profile).toHaveText('AL');
    await profile.click();
    const out = page.locator('.profile-menu button');
    await expect(out).toBeVisible();
    const style = el => {
      const css = getComputedStyle(el);
      return [css.padding, css.borderWidth, css.borderRadius, css.fontSize, css.fontWeight,
        css.backgroundColor, css.justifyContent, css.marginTop, el.offsetHeight];
    };
    const accountOut = page.locator('.account-actions button');
    for (const button of [out, accountOut]) {
      const color = await button.evaluate(el => getComputedStyle(el).color.match(/\d+/g).map(Number));
      expect(color[0]).toBeGreaterThan(Math.max(color[1], color[2]));
    }
    const neighbor = page.locator('.profile-menu a').last();
    expect(await out.evaluate(style)).toEqual(await neighbor.evaluate(style));
    expect(await out.evaluate(el => el.offsetWidth)).toBe(await neighbor.evaluate(el => el.offsetWidth));
    expect(await accountOut.evaluate(style)).toEqual(await page.locator('.account-actions a').evaluate(style));
    const highlight = await out.evaluate(el => {
      const sample = document.createElement('span');
      sample.style.backgroundColor = 'color-mix(in srgb, var(--error) 14%, var(--midnight))';
      el.append(sample);
      const color = getComputedStyle(sample).backgroundColor;
      sample.remove();
      return color;
    });
    const red = await out.evaluate(el => getComputedStyle(el).color);
    await out.hover();
    await expect(out).toHaveCSS('background-color', highlight);
    await page.mouse.move(0, 0);
    await neighbor.focus();
    await page.keyboard.press('Tab');
    await expect(out).toBeFocused();
    await expect(out).toHaveCSS('background-color', highlight);
    await expect(out).toHaveCSS('outline-color', red);
    await page.keyboard.press('Escape');
    if (await page.getByRole('button', { name: 'Close menu' }).isVisible()) await page.keyboard.press('Escape');
    const open = page.getByRole('button', { name: 'Delete account', exact: true });
    await open.click();
    const dialog = page.getByRole('dialog', { name: 'Delete your account?' });
    await expect(dialog).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(open).toBeFocused();
    await open.click();
    expect(await dialog.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
    const submit = dialog.getByRole('button', { name: 'Permanently delete account' });
    await dialog.getByLabel('Current password').fill('fake-password');
    await dialog.getByLabel('Type the following').fill('YES I WANT TO DELETE someone else');
    await expect(submit).toBeDisabled();
    expect(submissions).toBe(0);
    await dialog.getByLabel('Type the following').fill('YES I WANT TO DELETE ' + name);
    await submit.click();
    await expect(dialog.getByRole('alert')).toContainText('incorrect');
    await expect(dialog.getByLabel('Current password')).toHaveValue('');
    await dialog.getByLabel('Current password').fill('fake-password');
    await submit.click();
    await expect(page).toHaveURL(/\/$/);
    await openMainMenu(page);
    await expect(page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Sign in' })).toBeVisible();
    expect(submissions).toBe(2);
  });
}

test('browser plays a loop and click sound after first gesture despite an unavailable Ogg file', async ({ page }) => {
  await page.route('**/audio/music/*.ogg', route => route.fulfill({ status: 404 }));
  await page.addInitScript(() => {
    window.levels = { loop: false, tone: false };
    if (!window.AudioContext && !window.webkitAudioContext) {
      const play = HTMLMediaElement.prototype.play;
      HTMLMediaElement.prototype.play = function (...args) {
        const kind = this.loop ? 'loop' : 'tone';
        this.addEventListener('playing', () => {
          if (this.volume > 0 && !this.muted) window.levels[kind] = true;
        }, { once: true });
        return play.apply(this, args);
      };
      return;
    }
    // Observe the two real output buses independently of timing or device speakers.
    const music = new WeakSet();
    const sourceConnect = AudioBufferSourceNode.prototype.connect;
    AudioBufferSourceNode.prototype.connect = function (target, ...args) {
      if (this.loop) music.add(target);
      return sourceConnect.call(this, target, ...args);
    };
    const connect = GainNode.prototype.connect;
    GainNode.prototype.connect = function (target, ...args) {
      if (target === this.context.destination) {
        const analyser = this.context.createAnalyser();
        // Retain short click samples long enough for busy browser event loops.
        analyser.fftSize = 16384;
        connect.call(this, analyser);
        const buffer = new Float32Array(analyser.fftSize);
        let checks = 0;
        const timer = setInterval(() => {
          analyser.getFloatTimeDomainData(buffer);
          if (buffer.some(x => Math.abs(x) > 0.000001)) {
            window.levels[music.has(this) ? 'loop' : 'tone'] = true;
            clearInterval(timer);
          }
          if (++checks > 600) clearInterval(timer);
        }, 15);
      }
      return connect.call(this, target, ...args);
    };
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Explore', exact: true }).click();
  await expect.poll(() => page.evaluate(() => window.levels), { timeout: 18000 }).toEqual({ loop: true, tone: true });
});

test('a pending database migration does not expose deletion', async ({ page }) => {
  await page.route('**/api/web/auth/me', route => route.fulfill({
    json: { user: { name: 'Demo User', role: 'researcher', user_id: 'fixture' } },
  }));
  await page.route('**/api/web/auth/delete-check', route => route.fulfill({ json: { available: false } }));
  const checked = page.waitForResponse('**/api/web/auth/delete-check');
  await page.goto('/account');
  await checked;
  await expect(page.getByRole('heading', { name: 'Profile information' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Delete account', exact: true })).toHaveCount(0);
});
