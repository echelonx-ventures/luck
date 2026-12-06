import { test, expect } from '@playwright/test';

const LOCALE = 'en';
const BASE_PATH = `/${LOCALE}`;

test.describe.configure({ retries: 2 });

test.describe('Critical User Journey 1: Register → Create Chart → Generate Report → Download', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto(`${BASE_PATH}/`);
  });

  test.skip('Complete chart creation and report flow - requires full backend integration', async ({ page }) => {
    // This test requires a running backend with database and test user setup
    // Skipped in CI until full integration environment is configured
  });
});

test.describe('Critical User Journey 2: Login → Dashboard → Settings → Billing → Upgrade', () => {
  test.skip('Complete authenticated user flow with billing - requires full backend integration', async ({ page }) => {
    // This test requires a running backend with database and test user setup
    // Skipped in CI until full integration environment is configured
  });
});

test.describe('Critical User Journey 3: Kundali Matching → View Compatibility → Generate Report', () => {
  test.skip('Complete Kundali matching flow - requires full backend integration', async ({ page }) => {
    // This test requires a running backend with database and test user setup
    // Skipped in CI until full integration environment is configured
  });
});

test.describe('Critical User Journey 4: AI Chat → Predictions → Human Astrologer Booking', () => {
  test.skip('Complete AI chat and astrologer booking flow - requires full backend integration', async ({ page }) => {
    // This test requires a running backend with database and test user setup
    // Skipped in CI until full integration environment is configured
  });
});

test.describe('Critical User Journey 5: Marketplace → Astrologer Search → Booking Flow', () => {
  test.skip('Complete marketplace booking flow - requires full backend integration', async ({ page }) => {
    // This test requires a running backend with database and test user setup
    // Skipped in CI until full integration environment is configured
  });
});

test.describe('API Health & Auth Endpoints', () => {
  test('Health check endpoints respond correctly', async ({ request }) => {
    const response = await request.get('/health');
    expect(response.ok()).toBeTruthy();

    const data = await response.json();
    expect(data.status).toBe('ok');

    const readyResponse = await request.get('/health/ready');
    expect(readyResponse.ok()).toBeTruthy();
  });

  test('Auth endpoints accessible', async ({ request }) => {
    const testEmail = `api-test-${Date.now()}@example.com`;
    const testPassword = 'SecurePass123!@#$Test';
    // Register
    const registerResponse = await request.post('/api/v1/auth/register', {
      data: {
        email: testEmail,
        password: testPassword,
        name: 'API Test User',
      },
    });
    expect(registerResponse.status()).toBe(200);

    const registerData = await registerResponse.json();
    expect(registerData.access_token).toBeDefined();

    // Login
    const loginResponse = await request.post('/api/v1/auth/login', {
      data: {
        email: testEmail,
        password: testPassword,
      },
    });
    expect(loginResponse.status()).toBe(200);
  });

  test('Chart CRUD operations', async ({ request }) => {
    const testEmail = `chart-test-${Date.now()}@example.com`;
    const testPassword = 'SecurePass123!@#$Test';
    // Register and login
    const registerResponse = await request.post('/api/v1/auth/register', {
      data: {
        email: testEmail,
        password: testPassword,
        name: 'Chart Test User',
      },
    });
    expect(registerResponse.status()).toBe(200);
    const { access_token } = await registerResponse.json();
    const headers = { Authorization: `Bearer ${access_token}` };

    // Create chart
    const createResponse = await request.post('/api/v1/charts', {
      headers,
      data: {
        name: 'Test Chart',
        birth_year: 1990,
        birth_month: 1,
        birth_day: 1,
        birth_hour: 12,
        birth_minute: 0,
        birth_second: 0,
        birth_latitude: 28.6139,
        birth_longitude: 77.2090,
        timezone: 'Asia/Kolkata',
      },
    });
    expect(createResponse.status()).toBe(201);
    const chart = await createResponse.json();
    expect(chart.id).toBeDefined();

    // List charts
    const listResponse = await request.get('/api/v1/charts', { headers });
    expect(listResponse.status()).toBe(200);

    // Get chart
    const getResponse = await request.get(`/api/v1/charts/${chart.id}`, { headers });
    expect(getResponse.status()).toBe(200);

    // Delete chart
    const deleteResponse = await request.delete(`/api/v1/charts/${chart.id}`, { headers });
    expect(deleteResponse.status()).toBe(200);
  });
});

test.describe('Multi-language Support', () => {
  const locales = ['en', 'hi', 'ta', 'te', 'bn', 'mr', 'gu', 'kn', 'ml', 'or', 'pa', 'as', 'ur', 'ar', 'fa'];

  for (const locale of locales) {
    test(`Homepage loads in ${locale}`, async ({ page }) => {
      await page.goto(`/${locale}/`);
      await expect(page.locator('body')).toBeVisible();
    });
  }
});

test.describe('Responsive Design', () => {
  test('Mobile viewport - Dashboard', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 667 });
    await page.goto(`${BASE_PATH}/dashboard`);
    await expect(page.locator('body')).toBeVisible({ timeout: 10000 });
  });

  test('Tablet viewport - Charts', async ({ page }) => {
    await page.setViewportSize({ width: 768, height: 1024 });
    await page.goto(`${BASE_PATH}/charts`);
    await expect(page.locator('body')).toBeVisible({ timeout: 10000 });
  });

  test('Desktop viewport - Marketplace', async ({ page }) => {
    await page.setViewportSize({ width: 1920, height: 1080 });
    await page.goto(`${BASE_PATH}/marketplace`);
    await expect(page.locator('body')).toBeVisible({ timeout: 10000 });
  });
});

test.describe('Page Load Tests', () => {
  // Test that all locale-prefixed pages load without server errors
  // (Some pages require auth and will show auth prompts or redirect client-side)
  const allPages = [
    { path: '/', name: 'Homepage' },
    { path: '/auth/login', name: 'Login Page' },
    { path: '/auth/register', name: 'Register Page' },
    { path: '/charts', name: 'Charts List' },
    { path: '/charts/new', name: 'New Chart Page' },
    { path: '/matching', name: 'Kundali Matching' },
    { path: '/chat', name: 'AI Chat' },
    { path: '/marketplace', name: 'Marketplace' },
    { path: '/billing', name: 'Billing' },
    { path: '/dashboard', name: 'Dashboard' },
    { path: '/settings', name: 'Settings' },
    { path: '/predictions', name: 'Predictions' },
    { path: '/reports', name: 'Reports' },
  ];

  for (const { path, name } of allPages) {
    test(`${name} loads without server error`, async ({ page }) => {
      await page.goto(`${BASE_PATH}${path}`);
      // Should not show "Something went wrong" server error page
      await expect(page.locator('h1:has-text("Something went wrong")')).not.toBeVisible({ timeout: 5000 });
      // Page should have loaded something (body visible)
      await expect(page.locator('body')).toBeVisible({ timeout: 10000 });
    });
  }
});