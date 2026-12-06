import { readFile } from 'node:fs/promises';
import { expect } from '@playwright/test';

export async function openWorkspace(page, path, role = 'Researcher') {
  // Only account identity is supplied by the harness. Scientific requests use the live backend.
  await page.route('**/api/web/auth/me', route => route.fulfill({json:{user:{role:role.toLowerCase(), name:'Integration test'}}}));
  await page.goto(path);
  await expect(page.locator('main')).toBeVisible();
}

export async function downloadBytes(page, button) {
  const pending = page.waitForEvent('download');
  await button.click();
  const download = await pending;
  return readFile(await download.path());
}
