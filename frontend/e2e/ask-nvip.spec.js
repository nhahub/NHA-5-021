import { expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { enterDestination, preview, test, workspaceLink } from './helpers/navigation.js';

function makeSilentPcmWav(sampleRate = 22050, durationSec = 0.45) {
  const numSamples = Math.floor(sampleRate * durationSec);
  const dataSize = numSamples * 2;
  const buf = Buffer.alloc(44 + dataSize);
  buf.write('RIFF', 0);
  buf.writeUInt32LE(36 + dataSize, 4);
  buf.write('WAVE', 8);
  buf.write('fmt ', 12);
  buf.writeUInt32LE(16, 16);
  buf.writeUInt16LE(1, 20);
  buf.writeUInt16LE(1, 22);
  buf.writeUInt32LE(sampleRate, 24);
  buf.writeUInt32LE(sampleRate * 2, 28);
  buf.writeUInt16LE(2, 32);
  buf.writeUInt16LE(16, 34);
  buf.write('data', 36);
  buf.writeUInt32LE(dataSize, 40);
  for (let i = 0; i < numSamples; i++) {
    const sample = Math.round(Math.sin((2 * Math.PI * 330 * i) / sampleRate) * 7000);
    buf.writeInt16LE(sample, 44 + i * 2);
  }
  return buf;
}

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
  await preview(page, 'Researcher');
  await enterDestination(page, 'Research Center');
  await page.getByRole('button', { name: /brightness plotted against time/ }).click();
  const input = page.getByRole('textbox', { name: 'Scientific question' });
  await expect(input).toHaveValue(/brightness plotted against time/);
  const submit = page.getByRole('button', { name: 'Submit question' });
  const companion = page.locator('.ask-companion');
  await expect(companion).toHaveAttribute('data-state', 'idle');
  await companion.scrollIntoViewIfNeeded();
  await expect(companion).toHaveAttribute('data-moving', 'true');
  await submit.press('Enter');
  await expect(page.getByRole('alert')).toContainText('The research assistant is unavailable');
  await expect(companion).toHaveAttribute('data-state', 'error');
  await expect(input).toHaveValue(/brightness plotted against time/);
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

test('speech timeout falls back cleanly and guide narrator stays independent of Ask NVIP auto-read', async ({ page }) => {
  await page.addInitScript(() => {
    const local = { name: 'Local English', lang: 'en-US', localService: true };
    window.nvipSpeech = { utterances: [], paused: true, resumed: 0, stops: 0 };
    Object.defineProperty(window, 'speechSynthesis', { value: {
      get paused() { return window.nvipSpeech.paused; },
      resume: () => { window.nvipSpeech.paused = false; window.nvipSpeech.resumed++; },
      getVoices: () => [local],
      speak: (utterance) => {
        window.nvipSpeech.utterances.push(utterance);
        queueMicrotask(() => utterance.onstart?.());
      },
      cancel: () => { window.nvipSpeech.stops++; },
    } });
    window.SpeechSynthesisUtterance = class { constructor(text) { this.text = text; } };
  });
  await page.route('**/api/research/ask', (route) => route.fulfill({ json: {
    status: 'answered', model: 'research-rag-v1', answer: 'Kepler observed periodic dips in starlight.',
    answer_mode: 'source_excerpt', citations: [{
      passage_id: 'timeout-passage', document_id: 'timeout-doc', title: 'Kepler fixture source',
      quote: 'Kepler observed periodic dips in starlight.', institution: 'Example institution',
      locator: 'p. 1', source_url: 'https://example.org/kepler', required_notice: 'Fixture attribution',
    }],
  } }));
  await page.route('**/api/research/speak', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 7000));
    await route.abort('timedout').catch(() => {});
  });
  await preview(page, 'Researcher');
  await enterDestination(page, 'Research Center');
  const autoRead = page.getByRole('checkbox', { name: 'Auto-read new answers' });
  await expect(autoRead).not.toBeChecked();
  await page.getByRole('textbox', { name: 'Scientific question' }).fill('What did Kepler observe?');
  await page.getByRole('button', { name: 'Submit question' }).click();
  await page.getByRole('button', { name: 'Listen to latest' }).click();
  await expect(page.locator('.ask-companion')).toHaveAttribute('data-state', 'speaking', { timeout: 12_000 });
  expect(await page.evaluate(() => window.nvipSpeech.resumed)).toBeGreaterThan(0);

  // Starting the Guide narrator uses its own narration owner (interrupting Ask NVIP)
  // and stores its narrator setting separately from Ask NVIP's auto-read toggle.
  await page.getByRole('button', { name: 'NVIP assistant', exact: true }).click();
  const dialog = page.getByRole('dialog', { name: 'NVIP assistant' });
  await dialog.locator('.guide-speech summary').click();
  await dialog.getByRole('button', { name: 'Turn on narrator' }).click();
  await expect(page.locator('.ask-companion')).not.toHaveAttribute('data-state', 'speaking');
  await page.keyboard.press('Escape');
  await page.reload();
  await expect(page.getByRole('checkbox', { name: 'Auto-read new answers' })).not.toBeChecked();
});

test('robot companion voice plays via backend WAV synthesis, switches styles, and works in Student Chatbot', async ({ page }) => {
  const speakPayloads = [];
  const wav = makeSilentPcmWav();
  await page.route('**/api/research/speak', (route) => {
    speakPayloads.push(route.request().postDataJSON());
    return route.fulfill({ status: 200, contentType: 'audio/wav', body: wav });
  });
  await preview(page, 'Researcher');
  await enterDestination(page, 'Research Center');

  const companion = page.locator('.ask-companion');
  await expect(companion).toHaveAttribute('data-voice-style', 'robot');
  const styleSelect = page.getByLabel('Companion voice style');
  await expect(styleSelect).toHaveValue('robot');

  await page.getByRole('button', { name: 'Preview voice' }).click();
  await expect.poll(() => speakPayloads.length).toBeGreaterThanOrEqual(1);
  expect(speakPayloads[0].text).toContain('N V I P');
  expect(speakPayloads[0].language).toBe('en');
  await expect(companion).toHaveAttribute('data-state', /speaking|idle/);

  await styleSelect.selectOption('natural');
  await expect(companion).toHaveAttribute('data-voice-style', 'natural');
  await page.getByLabel('Reading speed').press('ArrowRight');
  const { violations: askViolations } = await new AxeBuilder({ page })
    .include('.ask-intro')
    .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
    .analyze();
  expect(askViolations.map((v) => v.id)).toEqual([]);

  // Student Chatbot also renders the animated robot companion and voice controls.
  await page.route('**/api/student/overview', (route) => route.fulfill({ json: {
    cards: [{ card_id: 'c1', question: 'What is a transit?', answer: 'A planet crossing a star.', entry_terms: ['transit'], citations: [] }],
    elements: [{ element_id: 'o2', name: 'Oxygen', what_to_bring: 'Tanks', what_to_use_it_for: 'Breathing', exclusions: '' }],
    glossary: [{ term: 'Transit', definition: 'Periodic dimming.' }],
    scenarios: [{ scenario_id: 'lunar_base_30d', label: 'Lunar Base', default_inputs: { crewmembers: 4, duration_days: 30, water_profile: 'water_brief_reference', food_profile: 'bvad_nominal_iva', eva_crewmember_hours: 12, reserve_fraction: 0 }, required_elements: ['o2'] }],
    non_additive_rules: [],
  } }));
  await preview(page, 'Explorer');
  await page.goto('/research/student');
  const studentCompanion = page.locator('.student-intro .ask-companion');
  await expect(studentCompanion).toBeVisible();
  await expect(studentCompanion).toHaveAttribute('data-voice-style', 'natural');
  await page.getByLabel('Companion voice style').selectOption('robot');
  await expect(studentCompanion).toHaveAttribute('data-voice-style', 'robot');
  await page.getByRole('button', { name: 'Preview voice' }).click();
  await expect.poll(() => speakPayloads.length).toBeGreaterThanOrEqual(2);
  const { violations: studentViolations } = await new AxeBuilder({ page })
    .include('.student-intro')
    .withTags(['wcag2a', 'wcag2aa', 'wcag21aa'])
    .analyze();
  expect(studentViolations.map((v) => v.id)).toEqual([]);
});

test('student auto-read honors Accessibility settings across reloads and silence after opt-out', async ({ page }) => {
  await page.addInitScript(() => {
    window.spokenAnswers = [];
    window.SpeechSynthesisUtterance = class { constructor(text) { this.text = text; } };
    Object.defineProperty(window, 'speechSynthesis', { value: {
      getVoices: () => [{ name: 'Fixture English', lang: 'en-US', localService: true }],
      speak: (utterance) => {
        window.spokenAnswers.push(utterance.text);
        queueMicrotask(() => { utterance.onstart?.(); utterance.onend?.(); });
      },
      cancel() {},
    } });
  });
  await page.route('**/api/student/overview', route => route.fulfill({ json: { cards: [], elements: [] } }));
  await page.route('**/api/student/chat', route => route.fulfill({ json: {
    status: 'answered', model: 'student-fixture', answer: 'Test answer about lunar supplies.',
  } }));
  await page.route('**/api/research/speak', route => route.fulfill({ status: 503, json: {} }));
  await preview(page);
  await page.goto('/accessibility');
  const setting = page.getByRole('checkbox', { name: 'Read new assistant answers aloud' });
  await expect(setting).not.toBeChecked();
  await setting.check();
  await page.goto('/research/student');
  await page.reload();
  const enabled = page.getByRole('checkbox', { name: 'Auto-read new answers' });
  await expect(enabled).toBeChecked();
  const question = page.locator('#student-question');
  await question.fill('What supplies are needed?');
  await page.getByRole('button', { name: 'Ask Student Chatbot', exact: true }).click();
  await expect.poll(() => page.evaluate(() => window.spokenAnswers)).toEqual(['Test answer about lunar supplies.']);
  await enabled.uncheck();
  await question.fill('What about water?');
  await page.getByRole('button', { name: 'Ask Student Chatbot', exact: true }).click();
  await expect(page.getByText('Test answer about lunar supplies.', { exact: true })).toHaveCount(2);
  expect(await page.evaluate(() => window.spokenAnswers)).toHaveLength(1);
});
