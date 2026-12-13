import { expect } from '@playwright/test';
import { storageKey } from '../src/features/audio/preferences.js';
import { enterDestination, preview, test, workspaceLink } from './helpers/navigation.js';

async function monitorAudio(page, saved = false) {
  await page.addInitScript(([key, enabled]) => {
    if (enabled && !localStorage.getItem(key)) localStorage.setItem(key, JSON.stringify({ version: 1, preferences: { enabled } }));
    window.nvipVoices = [];
    window.nvipLoops = [];
    window.nvipMedia = [];
    const play = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function () {
      if (this instanceof HTMLAudioElement) {
        window.nvipMedia.push(this);
        this.addEventListener('ended', () => { this.nvipFinished = true; }, { once: true });
      }
      return play.call(this);
    };
    const Context = globalThis.AudioContext ?? globalThis.webkitAudioContext;
    if (!Context) return;
    const create = Context.prototype.createOscillator;
    const createBufferSource = Context.prototype.createBufferSource;
    Context.prototype.createBufferSource = function () {
      const source = createBufferSource.call(this);
      const probe = { context: this, source, ended: false };
      source.addEventListener('ended', () => { probe.ended = true; });
      window.nvipLoops.push(probe);
      return source;
    };
    Context.prototype.createOscillator = function () {
      const oscillator = create.call(this);
      const schedule = oscillator.frequency.setValueAtTime.bind(oscillator.frequency);
      const voice = { context: this, oscillator, pitches: [], ended: false };
      oscillator.frequency.setValueAtTime = (value, time) => { voice.pitches.push(value); return schedule(value, time); };
      oscillator.addEventListener('ended', () => { voice.ended = true; });
      window.nvipVoices.push(voice);
      return oscillator;
    };
  }, [storageKey, saved]);
}

function musicRequests(page) {
  const loads = [];
  page.on('request', (request) => {
    if (request.url().includes('/audio/music/')) loads.push(new URL(request.url()).pathname.split('/').at(-1));
  });
  return loads;
}

test('saved music stays silent until activation and keeps playing across public and Hub routes', async ({ page }) => {
  const loads = musicRequests(page);
  await monitorAudio(page, true);
  await page.goto('/');
  await expect(page.getByRole('button', { name: 'Background music' })).toHaveAttribute('aria-pressed', 'true');
  expect(await page.evaluate(() => window.nvipVoices.length)).toBe(0);
  expect(loads).toEqual([]);
  await page.getByText('Music credits', { exact: true }).press('Enter');
  await expect(page.getByRole('link', { name: 'Almost New' })).toHaveAttribute('href', /USUAN1800008$/);
  const sound = page.getByRole('button', { name: 'Background music' });
  await expect.poll(() => page.evaluate(() => window.nvipLoops.length)).toBe(1);
  expect(loads).toEqual(['almost-new.ogg']);
  expect(await page.evaluate(() => {
    const { source } = window.nvipLoops[0];
    return source.loop && source.buffer.duration > 60 && source.buffer.numberOfChannels === 2;
  })).toBe(true);
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: 'Sign in' }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.getByRole('link', { name: /Create an account/ }).click();
  await expect(page).toHaveURL(/\/register$/);
  await page.route('**/api/web/auth/register', route => route.fulfill({json:{user:{role:'explorer',name:'Audio tester'}}}));
  await page.getByLabel('Full name').fill('Audio tester');
  await page.getByLabel('Email address').fill('audio@example.test');
  await page.getByLabel('Password',{exact:true}).fill('Audio-password-927!');
  await page.getByLabel('Confirm password', { exact: true }).fill('Audio-password-927!');
  await page.getByRole('button',{name:'Create Student account'}).click();
  await expect(page).toHaveURL(/\/hub$/);
  expect(loads).toEqual(['almost-new.ogg']);
  expect(await page.evaluate(() => window.nvipLoops.length === 1 && !window.nvipLoops[0].ended)).toBe(true);
  expect(await page.evaluate(() => new Set([...window.nvipLoops, ...window.nvipVoices].map((v) => v.context)).size)).toBe(1);
  await page.evaluate(() => {
    Object.defineProperty(document, 'hidden', { configurable: true, get: () => true });
    document.dispatchEvent(new Event('visibilitychange'));
  });
  expect(await page.evaluate(() => window.nvipLoops[0].ended)).toBe(false);
  await page.evaluate(() => {
    delete document.hidden;
    document.dispatchEvent(new Event('visibilitychange'));
  });
  expect(await page.evaluate(() => window.nvipLoops.length)).toBe(1);
  expect(await page.evaluate(() => window.nvipLoops[0].ended)).toBe(false);
  await sound.click();
  await expect.poll(() => page.evaluate(() => window.nvipVoices.every((v) => v.ended))).toBe(true);
  await expect.poll(() => page.evaluate(() => window.nvipLoops.every((v) => v.ended))).toBe(true);
});

test('workspace music loads on demand, crossfades across tracks and continues across study routes', async ({ page }) => {
  const loads = musicRequests(page);
  await monitorAudio(page);
  await preview(page, 'Researcher');
  await page.getByRole('button', { name: 'Dark theme' }).click();
  const loopCount = () => page.evaluate(() => window.nvipLoops.length);
  await expect.poll(loopCount).toBe(1);
  await enterDestination(page, 'Exoplanet Explorer');
  await expect.poll(loopCount).toBe(2);
  await expect.poll(() => page.evaluate(() => window.nvipLoops[0].ended)).toBe(true);
  await workspaceLink(page, 'Earth Observation');
  await expect.poll(loopCount).toBe(3);
  await workspaceLink(page, 'Research Center');
  await expect.poll(loopCount).toBe(4);
  await workspaceLink(page, 'Analytics & Insights');
  await expect(page).toHaveURL(/\/analytics\/scientific$/);
  expect(loads).toEqual(['almost-new.ogg', 'clean-soul.ogg', 'friday-morning.ogg', 'backed-vibes-clean.ogg']);
  expect(await loopCount()).toBe(4);
  await workspaceLink(page, 'Behind the Science');
  await expect(page).toHaveURL(/\/methodology$/);
  expect(await page.evaluate(() => window.nvipLoops.at(-1).ended)).toBe(false);
});

test('plays the MP3 fallback after a gesture when Opus is unavailable', async ({ page }) => {
  await page.addInitScript(() => {
    const original = HTMLMediaElement.prototype.canPlayType;
    HTMLMediaElement.prototype.canPlayType = function (type) {
      return type.includes('audio/ogg') ? '' : original.call(this, type);
    };
  });
  const loads = musicRequests(page);
  await monitorAudio(page);
  await page.goto('/');
  await page.getByRole('button', { name: 'Dark theme' }).click();
  await expect.poll(() => page.evaluate(() => window.nvipLoops.some(({ source, context }) => {
    if (!source.loop || context.state !== 'running' || !source.buffer) return false;
    const { sampleRate, duration } = source.buffer;
    const firstSecond = source.buffer.getChannelData(0).subarray(0, sampleRate);
    return duration > 60 && firstSecond.some(sample => Math.abs(sample) > .001);
  }) || window.nvipMedia.some(audio => audio.loop && !audio.paused && audio.volume > 0 &&
    audio.currentSrc.endsWith('/almost-new.mp3') && audio.duration > 60 && audio.currentTime > .05))).toBe(true);
  const mediaPaths = await page.evaluate(() => window.nvipMedia
    .filter(audio => audio.loop && audio.currentSrc).map(audio => new URL(audio.currentSrc).pathname.split('/').at(-1)));
  expect([...new Set([...loads, ...mediaPaths])]).toEqual(['almost-new.mp3']);
  await expect.poll(() => page.evaluate(() => window.nvipVoices.length > 0 ||
    window.nvipMedia.some(audio => !audio.loop && audio.src.includes('/audio/effects/') &&
      audio.volume > 0 && (audio.currentTime > 0 || audio.nvipFinished)))).toBe(true);
});

test('a failed music asset is silent and an explicit retry can recover', async ({ page }) => {
  await monitorAudio(page);
  const url = '**/audio/music/almost-new.ogg';
  let attempts = 0;
  await page.route(url, (route) => {
    attempts++;
    return attempts === 1 ? route.fulfill({ status: 404, body: '' }) : route.continue();
  });
  await page.goto('/');
  const sound = page.getByRole('button', { name: 'Background music' });
  const failed = page.waitForResponse((response) => response.url().endsWith('/almost-new.ogg') && response.status() === 404);
  await page.getByRole('button', { name: 'Dark theme' }).click();
  await failed;
  expect(await page.evaluate(() => window.nvipLoops.length)).toBe(0);
  await sound.click();
  await expect(sound).toHaveAttribute('aria-pressed', 'false');
  await sound.click();
  await expect.poll(() => page.evaluate(() => window.nvipLoops.some((v) => v.source.loop))).toBe(true);
  expect(attempts).toBe(2);
});

test('uploaded flux synchronizes with the chart and playback continues when only music is muted', async ({ page }) => {
  await monitorAudio(page);
  await preview(page, 'Researcher');
  await enterDestination(page, 'Exoplanet Explorer');
  await workspaceLink(page, 'Light Curve Lab');
  await expect(page.getByRole('region', { name: 'Light curve sonification' })).toContainText('Import and map a valid CSV');
  await page.getByRole('button', { name: 'Upload Your Own Light Curve' }).click();
  const input = page.getByLabel('Choose or drop a CSV or Parquet file');
  const file = (name) => ({ name, mimeType: 'text/csv', buffer: Buffer.from('time,flux\n0,98\n1,99\n2,100\n3,101\n30,102\n31,\n') });
  await input.setInputFiles(file('observations.csv'));
  await page.getByRole('button', { name: 'Apply mapping' }).click();
  const player = page.getByRole('region', { name: 'Light curve sonification' });
  const play = player.getByRole('button', { name: 'Play', exact: true });
  const status = player.getByRole('status');
  await expect(player.getByText(/1 silent gap.*1 rejected CSV row/)).toBeVisible();
  await expect(play).toBeEnabled();
  await player.getByLabel('Playback duration').selectOption('8');
  await play.press('Enter');
  await expect(status).toHaveText('Playing');
  const pitches = await page.evaluate(() => window.nvipVoices.find((voice) => voice.pitches.length === 5)?.pitches);
  expect(pitches[0]).toBeCloseTo(330 / Math.SQRT2, 6);
  expect(pitches[4]).toBeCloseTo(330 * Math.SQRT2, 6);
  expect(pitches.every((pitch, index) => index === 0 || pitch > pitches[index - 1])).toBe(true);
  const trace = () => page.locator('.lc-graph').evaluate((node) => node.data?.find((item) => item.name === 'Sonification position')?.x ?? []);
  await expect.poll(trace).toEqual([0]);
  await player.getByRole('button', { name: 'Pause', exact: true }).press('Enter');
  await expect(status).toHaveText('Paused');
  await player.getByRole('button', { name: 'Resume' }).press('Enter');
  await expect(status).toHaveText('Playing');
  await expect(status).toHaveText('Complete', { timeout: 14_000 });
  await expect.poll(trace).toEqual([]);
  await player.getByRole('button', { name: 'Replay' }).press('Enter');
  await expect(status).toHaveText('Playing');
  await player.getByRole('button', { name: 'Stop', exact: true }).press('Enter');
  await expect(status).toHaveText('Stopped');
  await play.press('Enter');
  await page.getByRole('combobox', { name: 'Analytical view' }).selectOption('normalized');
  await expect(status).toHaveText('Ready');
  await play.press('Enter');
  await expect(status).toHaveText('Playing');
  await page.getByRole('combobox', { name: 'Time unit', exact: true }).selectOption('days');
  await page.getByRole('combobox', { name: 'Analytical view' }).selectOption('phase');
  await page.getByLabel('Period (days)').fill('4');
  await page.getByLabel('Reference epoch').fill('0');
  await page.getByRole('checkbox', { name: /My period uses/ }).check();
  await expect(player).toContainText('increasing folded phase');
  await play.press('Enter');
  await expect(status).toHaveText('Playing');
  await page.getByRole('button', { name: 'Background music' }).click();
  await expect(status).toHaveText('Playing');
  await page.getByRole('button', { name: 'Background music' }).click();
  await expect(status).toHaveText('Playing');
  await input.setInputFiles(file('replacement.csv'));
  await expect(player.getByRole('button', { name: 'Pause', exact: true })).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => window.nvipVoices.filter((v) => v.pitches.length > 2).every((v) => v.ended))).toBe(true);
  await page.getByRole('button', { name: 'Transit Simulator', exact: true }).click();
  await player.getByRole('button', { name: 'Play', exact: true }).press('Enter');
  await expect(status).toHaveText('Playing');
  await workspaceLink(page, 'AI Analysis Lab');
  await expect(player).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => window.nvipVoices.filter((v) => v.pitches.length > 2).every((v) => v.ended))).toBe(true);
});

test('muting background music on first click stays silent and does not fetch music', async ({ page }) => {
  const loads = musicRequests(page);
  await monitorAudio(page, true);
  await page.goto('/');
  const sound = page.getByRole('button', { name: 'Background music' });
  await expect(sound).toHaveAttribute('aria-pressed', 'true');
  await sound.click();
  await expect(sound).toHaveAttribute('aria-pressed', 'false');
  expect(loads).toEqual([]);
  expect(await page.evaluate(() => window.nvipVoices.length)).toBe(0);
  expect(await page.evaluate(() => window.nvipLoops.length)).toBe(0);
  // Turning music back on starts playback cleanly without an extra click tone.
  await sound.click();
  await expect(sound).toHaveAttribute('aria-pressed', 'true');
  await expect.poll(() => page.evaluate(() => window.nvipLoops.length)).toBe(1);
  expect(await page.evaluate(() => window.nvipVoices.length)).toBe(0);
});
