import { defineConfig, devices } from '@playwright/test';

const port = 4183;
const baseURL = 'http://127.0.0.1:' + port;

export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.spec.js',
  forbidOnly: true,
  fullyParallel: true,
  timeout: 60_000,
  globalSetup: './e2e/helpers/startServer.js',
  expect: { timeout: 10_000 },
  workers: 2,
  retries: 0,
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL,
    acceptDownloads: true,
    actionTimeout: 12_000,
    locale: 'en-US',
    timezoneId: 'UTC',
    reducedMotion: 'reduce',
    serviceWorkers: 'block',
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  projects: process.env.NVIP_MATRIX ? [
    { name:'chrome', use:{browserName:'chromium',channel:'chrome'} },
    { name:'brave', use:{browserName:'chromium',launchOptions:{executablePath:process.env.NVIP_BRAVE_PATH}} },
    { name:'firefox', use:{browserName:'firefox'} },
    { name:'webkit', use:{browserName:'webkit'} },
  ] : [{ name: 'chromium', use: { ...devices['Desktop Chrome'], ...(process.env.NVIP_BROWSER_PATH ? { launchOptions: { executablePath: process.env.NVIP_BROWSER_PATH } } : {}) } }],
});
