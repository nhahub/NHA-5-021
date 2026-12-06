import { defineConfig } from '@playwright/test';
import base from './playwright.config.js';

export default defineConfig({
  ...base,
  testDir: './e2e-live',
  outputDir: './test-results-live',
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'playwright-report-live' }]],
  globalSetup: './e2e-live/startServer.js',
  fullyParallel: false,
  workers: 1,
  projects: base.projects.map((project) => ({
    ...project, use: { ...project.use, baseURL: 'http://127.0.0.1:4186' },
  })),
});
