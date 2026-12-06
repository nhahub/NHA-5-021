import { AxeBuilder } from '@axe-core/playwright';
import { expect, test } from '@playwright/test';
import { preferenceKey } from '../src/features/accessibility/preferences.js';

import { openWorkspace } from './browser.js';

const openResearch = (page, role) => openWorkspace(page, '/research', role);

async function send(page, question) {
  const input = page.getByRole('textbox', { name: 'Scientific question' });
  await input.fill(question);
  const received = page.waitForResponse((response) => new URL(response.url()).pathname === '/api/research/ask' &&
    response.request().method() === 'POST');
  await page.getByRole('button', { name: 'Submit question' }).press('Enter');
  const response = await received;
  expect(response.status()).toBe(200);
  expect(response.request().postDataJSON()).toEqual({ question });
  return response.json();
}

test('Researcher sees the actual API answer, Gold provenance and an unsupported result', async ({ page }, info) => {
  await openResearch(page, 'Researcher');
  await page.getByRole('link', { name: 'Open Ask NVIP' }).click();
  const question = 'How does the International Space Station reclaim water from the cabin air?';
  const reply = await send(page, question);
  expect(reply.model).toBe('research-rag-v1');
  expect(reply.status).toBe('answered');
  expect(reply.answer).toMatch(/dehumidifiers|moisture/i);
  await expect(page.locator('.ask-answer .ask-preline').first()).toHaveText(reply.answer);
  const evidence = page.getByRole('complementary', { name: 'Supporting evidence' });
  const [citation] = reply.citations;
  await expect(evidence.getByRole('link', { name: citation.title, exact: true })).toHaveAttribute('href', citation.source_url);
  await expect(evidence.getByText(citation.passage_id, { exact: true })).toBeVisible();
  await expect(evidence.locator('blockquote')).toHaveText(citation.quote);
  await expect(evidence.getByText(citation.required_notice, { exact: true })).toBeVisible();
  await page.getByRole('link', { name: /Supporting passage/ }).click();
  await expect(evidence.locator('li:focus')).toBeVisible();
  await page.screenshot({ path: info.outputPath('researcher-evidence.png'), fullPage: true });

  const unsupported = await send(page, 'How do I bake a chocolate birthday cake?');
  expect(unsupported.status).toBe('insufficient_evidence');
  expect(unsupported.citations).toEqual([]);
  await expect(page.getByRole('heading', { name: 'Insufficient evidence' })).toBeVisible();
  await expect(page.getByText(unsupported.answer, { exact: true })).toBeVisible();
  await expect(evidence.locator('blockquote')).toHaveCount(1);
});

test('Explorer can use live answers at 320 px, 200% text and high contrast', async ({ page }, info) => {
  await page.setViewportSize({ width: 320, height: 840 });
  await page.addInitScript((key) => localStorage.setItem(key, JSON.stringify({
    high_contrast: true, text_scale: 200, reduced_motion: true,
  })), preferenceKey);
  await openResearch(page, 'Explorer');
  await page.getByRole('link', { name: 'What does the term exoplanet mean?' }).click();
  await expect(page.getByRole('textbox', { name: 'Scientific question' })).toHaveValue('What does the term exoplanet mean?');
  const reply = await send(page, 'What does the term exoplanet mean?');
  expect(reply.status).toBe('answered');
  await expect(page.locator('.ask-answer .ask-preline').first()).toHaveText(reply.answer);
  await expect(page.getByText('Passage ID', { exact: true })).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  const results = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
  expect(results.violations.map(({ id, nodes }) => [id, nodes.map(({ target }) => target)])).toEqual([]);
  await page.screenshot({ path: info.outputPath('explorer-320-high-contrast.png'), fullPage: true });
});

test('leaving Ask NVIP aborts a live browser request and resets the page history', async ({ page }) => {
  await openResearch(page, 'Researcher');
  await page.getByRole('link', { name: 'Open Ask NVIP' }).click();
  const question = 'How does the transit method detect exoplanets?';
  const submit = page.getByRole('button', { name: 'Submit question' });
  await page.getByRole('textbox', { name: 'Scientific question' }).fill(question);
  const isResearch = (request) => new URL(request.url()).pathname === '/api/research/ask' && request.method() === 'POST';
  const sent = page.waitForRequest(isResearch);
  const cancelled = page.waitForEvent('requestfailed', { predicate: isResearch });
  await submit.press('Enter');
  expect((await sent).postDataJSON()).toEqual({ question });
  await page.getByRole('navigation', { name: 'Breadcrumb' }).getByRole('link', { name: 'Research Discovery' }).click();
  await expect(page.getByRole('link', { name: 'Open Ask NVIP' })).toBeVisible();
  expect((await cancelled).failure()?.errorText).toContain('ERR_ABORTED');
  await page.getByRole('link', { name: 'Open Ask NVIP' }).click();
  await expect(page.getByRole('textbox', { name: 'Scientific question' })).toBeEmpty();
  await expect(page.getByRole('heading', { name: 'Investigation conversation' })).toHaveCount(0);
});
