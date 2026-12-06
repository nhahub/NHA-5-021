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
  await page.getByRole('link', { name: 'What does the term exoplanet mean?' }).click();
  const input = page.getByRole('textbox', { name: 'Scientific question' });
  await expect(input).toHaveValue('What does the term exoplanet mean?');
  const submit = page.getByRole('button', { name: 'Submit question' });
  await submit.press('Enter');
  await expect(page.getByRole('alert')).toContainText('The research assistant is unavailable');
  await expect(input).toHaveValue('What does the term exoplanet mean?');
  await page.getByRole('button', { name: 'Try again' }).press('Enter');
  await expect(page.getByText('Response ready.', { exact: false })).toBeVisible();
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
  await expect(submit).toBeDisabled();
  await expect(page.getByRole('status').filter({ hasText: 'Searching the public reference collection' })).toBeVisible();
  await page.getByRole('button', { name: 'Clear conversation' }).click();
  unblock();
  await expect(input).toBeFocused();
  await expect(input).toBeEmpty();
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
