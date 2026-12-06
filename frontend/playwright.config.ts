import { defineConfig, devices } from '@playwright/test';

// Check if we're in CI or running locally
const isCI = !!process.env.CI;

export default defineConfig({
  testDir: './e2e',
  fullyParallel: true,
  forbidOnly: isCI,
  retries: isCI ? 2 : 0,
  workers: isCI ? 1 : undefined,
  reporter: [['html', { outputFolder: 'playwright-report' }], ['list']],
  use: {
    baseURL: 'http://localhost:3000',
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
    {
      name: 'mobile-chrome',
      use: { ...devices['Pixel 5'] },
    },
    {
      name: 'mobile-safari',
      use: { ...devices['iPhone 12'] },
    },
  ],
  // Only start webServer in CI; locally we assume server is already running
  ...(isCI ? {
    webServer: {
      command: 'node .next/standalone/server.js',
      url: 'http://localhost:3000',
      reuseExistingServer: false,
      timeout: 180000,
      env: {
        NODE_ENV: 'production',
      },
    }
  } : {}),
  expect: {
    timeout: 10000,
  },
  timeout: 120000,
});