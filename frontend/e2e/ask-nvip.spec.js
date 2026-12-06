import { expect } from '@playwright/test';
import { enterDestination, preview, test, workspaceLink } from './helpers/navigation.js';

test('retains the question after a 503, retries once, and renders returned content as text', async ({ page }) => {
  let count = 0;
  await page.route('**/api/research/ask', (route) => {
    count++;
    return count === 1 ? route.fulfill({ status: 503, json: { error: 'Unavailable' } })
      : route.fulfill({ json: {
        model: 'research-rag-v1', status: 'answered', answer: '<script>example text</script>', answer_mode: 'source_excerpt',
        citations: [{ passage_id: 'p1', document_id: 'd1', title: 'Fixture source', quote: '<script>example text</script>',
          institution: 'Fixture institution', locator: 'p. 1', source_url: 'javascript:alert(1)', required_notice: 'Fixture attribution' }],
      } });
  });
  await preview(page, 'Explorer');
  await enterDestination(page, 'Research Center');
  await page.getByRole('button', { name: 'What does the term exoplanet mean?' }).click();
  const input = page.getByRole('textbox', { name: 'Scientific question' });
  await expect(input).toHaveValue('What does the term exoplanet mean?');
  const submit = page.getByRole('button', { name: 'Submit question' });
  const companion = page.locator('.ask-companion');
  await expect(companion).toHaveAttribute('data-state', 'idle');
  await companion.scrollIntoViewIfNeeded();
  await expect(companion).toHaveAttribute('data-moving', 'true');
  await submit.press('Enter');
  await expect(page.getByRole('alert')).toContainText('The research assistant is unavailable');
  await expect(companion).toHaveAttribute('data-state', 'error');
  await expect(input).toHaveValue('What does the term exoplanet mean?');
  await page.getByRole('button', { name: 'Try again' }).press('Enter');
  await expect(page.getByText('Response ready.', { exact: false })).toBeVisible();
  await expect(companion).toHaveAttribute('data-state', 'answered');
  await expect(page.locator('.ask-answer').getByText('<script>example text</script>', { exact: true })).toBeVisible();
  await expect(page.getByRole('complementary', { name: 'Supporting evidence' }).getByRole('link', { name: 'Fixture source' })).toHaveCount(0);
  await expect(page.getByText('Fixture attribution', { exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Your question' })).toHaveCount(1);
  await expect(input).toBeEmpty();
  expect(count).toBe(2);
});

test('blocks duplicate submits and discards responses after clear or navigation', async ({ page }) => {
  let unblock;
  let requests = 0;
  await page.route('**/api/research/ask', async (route) => {
    requests++;
    await new Promise((resolve) => { unblock = resolve; });
    await route.fulfill({ json: {
      model: 'research-rag-v1', status: 'insufficient_evidence', answer: 'Late fixture response', citations: [],
    } }).catch(() => {});
  });
  await preview(page, 'Researcher');
  await enterDestination(page, 'Research Center');
  await workspaceLink(page, 'Ask NVIP');
  const input = page.getByRole('textbox', { name: 'Scientific question' });
  const submit = page.getByRole('button', { name: 'Submit question' });
  await expect(submit).toBeDisabled();
  await input.fill('x'.repeat(2001));
  await expect(submit).toBeDisabled();
  await expect(input).toHaveAttribute('aria-invalid', 'true');
  await input.fill('A question to clear');
  await submit.click();
  await expect.poll(() => requests).toBe(1);
  await expect(page.locator('.ask-companion')).toHaveAttribute('data-state', 'thinking');
  await expect(submit).toBeDisabled();
  await expect(page.getByRole('status').filter({ hasText: 'Searching the public reference collection' })).toBeVisible();
  await page.getByRole('button', { name: 'Clear conversation' }).click();
  unblock();
  await expect(input).toBeFocused();
  await expect(input).toBeEmpty();
  await expect(page.locator('.ask-companion')).toHaveAttribute('data-state', 'idle');
  await input.fill('A question before navigation');
  await submit.click();
  await expect.poll(() => requests).toBe(2);
  await workspaceLink(page, 'Scientific Literature');
  await expect(page.getByRole('heading', { name: 'Scientific Literature', exact: true })).toBeVisible();
  unblock();
  await workspaceLink(page, 'Ask NVIP');
  await expect(input).toBeEmpty();
  await expect(page.getByText('Late fixture response')).toHaveCount(0);
});

test('companion waits for on-device speech and stops, resumes, and handles browser errors', async ({ page }) => {
  await page.addInitScript(() => {
    const local = { name: 'Local English', lang: 'en-US', localService: true };
    window.nvipSpeech = { utterance: null, starts: 0, stops: 0 };
    Object.defineProperty(window, 'speechSynthesis', { value: {
      getVoices: () => [{ name: 'Online Natural', lang: 'en-US', localService: false }, local],
      speak: (utterance) => { window.nvipSpeech.utterance = utterance; window.nvipSpeech.starts++; },
      cancel: () => { window.nvipSpeech.utterance = null; window.nvipSpeech.stops++; },
    } });
    window.SpeechSynthesisUtterance = class { constructor(text) { this.text = text; } };
  });
  await page.route('**/api/research/ask', (route) => route.fulfill({ json: {
    status: 'answered', model: 'research-rag-v1', answer: 'An exoplanet orbits a star outside our solar system.',
    answer_mode: 'source_excerpt', citations: [{
      passage_id: 'local-voice-passage', document_id: 'local-voice-source', title: 'Fixture source',
      quote: 'An exoplanet orbits a star outside our solar system.', institution: 'Example institution',
      locator: 'p. 1', source_url: 'https://example.org/exoplanets', required_notice: 'Fixture attribution',
    }],
  } }));
  await preview(page, 'Researcher');
  await enterDestination(page, 'Research Center');
  await page.getByRole('textbox', { name: 'Scientific question' }).fill('What is an exoplanet?');
  await page.getByRole('button', { name: 'Submit question' }).click();
  const companion = page.locator('.ask-companion');
  await page.getByRole('button', { name: 'Listen to latest' }).click();
  expect(await page.evaluate(() => window.nvipSpeech.utterance.voice.localService)).toBe(true);
  await expect(companion).not.toHaveAttribute('data-state', 'speaking');
  await page.evaluate(() => window.nvipSpeech.utterance.onstart());
  await expect(companion).toHaveAttribute('data-state', 'speaking');
  await page.getByRole('button', { name: 'Pause', exact: true }).first().click();
  await expect(companion).toHaveAttribute('data-state', 'paused');
  expect(await page.evaluate(() => window.nvipSpeech.utterance)).toBeNull();
  await page.getByRole('button', { name: 'Resume', exact: true }).first().click();
  await page.evaluate(() => {
    window.nvipSpeech.utterance.onstart();
    window.nvipSpeech.utterance.onerror();
  });
  await expect(companion).toHaveAttribute('data-state', 'error');
  await expect(page.getByText('Speech playback stopped. Try listening again.')).toBeVisible();
  await page.getByRole('button', { name: 'Listen to latest' }).click();
  await page.evaluate(() => window.nvipSpeech.utterance.onstart());
  await expect(companion).toHaveAttribute('data-state', 'speaking');
  await page.getByRole('button', { name: 'Background music', exact: true }).first().click();
  await expect(companion).toHaveAttribute('data-state', 'speaking');
  expect(await page.evaluate(() => Boolean(window.nvipSpeech.utterance))).toBe(true);
});
