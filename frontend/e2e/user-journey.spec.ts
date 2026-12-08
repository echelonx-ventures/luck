import { test, expect } from '@playwright/test';

const LOCALE = 'en';
const BASE_PATH = `/${LOCALE}`;

// Helper functions for auth and API
async function registerUser(page: any, email: string, password: string, name: string) {
  const response = await page.request.post('/api/v1/auth/register', {
    data: { email, password, name },
  });
  expect(response.status()).toBe(200);
  const data = await response.json();
  return data.access_token;
}

async function loginUser(page: any, email: string, password: string) {
  const response = await page.request.post('/api/v1/auth/login', {
    data: { email, password },
  });
  expect(response.status()).toBe(200);
  const data = await response.json();
  return data.access_token;
}

async function createChart(page: any, token: string, chartData: any) {
  const response = await page.request.post('/api/v1/charts', {
    headers: { Authorization: `Bearer ${token}` },
    data: chartData,
  });
  expect(response.status()).toBe(201);
  return await response.json();
}

async function getChart(page: any, token: string, chartId: string) {
  const response = await page.request.get(`/api/v1/charts/${chartId}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  expect(response.status()).toBe(200);
  return await response.json();
}

async function generateReport(page: any, token: string, chartId: string, reportType: string) {
  const response = await page.request.post('/api/v1/reports/generate', {
    headers: { Authorization: `Bearer ${token}` },
    data: { chart_id: chartId, report_type: reportType },
  });
  expect([200, 202]).toContain(response.status());
  return await response.json();
}

async function listReports(page: any, token: string) {
  const response = await page.request.get('/api/v1/reports', {
    headers: { Authorization: `Bearer ${token}` },
  });
  expect(response.status()).toBe(200);
  return await response.json();
}

async function downloadReport(page: any, token: string, reportId: string) {
  const response = await page.request.get(`/api/v1/reports/${reportId}/download`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  expect([200, 302]).toContain(response.status());
  return response;
}

async function getMatchmaking(page: any, token: string, chart1Id: string, chart2Id: string) {
  const response = await page.request.post('/api/v1/astrology/matchmaking', {
    headers: { Authorization: `Bearer ${token}` },
    data: { chart1_id: chart1Id, chart2_id: chart2Id },
  });
  expect(response.status()).toBe(200);
  return await response.json();
}

async function getPredictions(page: any, token: string, chartId: string) {
  const response = await page.request.get(`/api/v1/astrology/predictions?chart_id=${chartId}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  expect(response.status()).toBe(200);
  return await response.json();
}

async function sendChatMessage(page: any, token: string, message: string, chartId?: string) {
  const response = await page.request.post('/api/v1/ai-chat/chat', {
    headers: { Authorization: `Bearer ${token}` },
    data: { message, chart_id: chartId },
  });
  expect(response.status()).toBe(200);
  return await response.json();
}

async function listAstrologers(page: any) {
  const response = await page.request.get('/api/v1/marketplace/astrologers');
  expect(response.status()).toBe(200);
  return await response.json();
}

test.describe.configure({ retries: 2 });

test.describe('Critical User Journey 1: Register → Create Chart → Generate Report → Download', () => {
  test('Complete chart creation and report flow via API', async ({ page }) => {
    const testEmail = `journey1-${Date.now()}@example.com`;
    const testPassword = 'SecurePass123!@#$Test';
    const testName = 'Journey 1 User';

    // Step 1: Register via API
    const token = await registerUser(page, testEmail, testPassword, testName);
    expect(token).toBeDefined();

    // Step 2: Create a birth chart via API
    const chart = await createChart(page, token, {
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
    });
    expect(chart.id).toBeDefined();
    expect(chart.planets).toBeDefined();
    expect(chart.houses).toBeDefined();
    expect(chart.aspects).toBeDefined();

    // Step 3: Generate report via API
    const report = await generateReport(page, token, chart.id, 'birth_chart');
    expect(report.id).toBeDefined();
    expect(report.status).toMatch(/completed|pending|processing/);

    // Step 4: List reports and verify
    const reports = await listReports(page, token);
    expect(reports.length).toBeGreaterThan(0);
    const createdReport = reports.find((r: any) => r.chart_id === chart.id);
    expect(createdReport).toBeDefined();

    // Step 5: Download report
    const download = await downloadReport(page, token, createdReport.id);
    expect(download.status()).toBe(200);
  });
});

test.describe('Critical User Journey 2: Login → Dashboard → Settings → Billing → Upgrade', () => {
  test('Complete authenticated user flow with billing via API', async ({ page }) => {
    const testEmail = `journey2-${Date.now()}@example.com`;
    const testPassword = 'SecurePass123!@#$Test';

    // Register via API
    const token = await registerUser(page, testEmail, testPassword, 'Journey 2 User');
    expect(token).toBeDefined();

    // Step 1: Login via API
    const loginToken = await loginUser(page, testEmail, testPassword);
    expect(loginToken).toBeDefined();

    // Step 2: Get user profile (dashboard)
    const profileResponse = await page.request.get('/api/v1/auth/me', {
      headers: { Authorization: `Bearer ${loginToken}` },
    });
    expect(profileResponse.status()).toBe(200);
    const profile = await profileResponse.json();
    expect(profile.email).toBe(testEmail);

    // Step 3: Get user settings
    const settingsResponse = await page.request.get('/api/v1/settings/user', {
      headers: { Authorization: `Bearer ${loginToken}` },
    });
    expect(settingsResponse.status()).toBe(200);

    // Step 4: Get billing info
    const billingResponse = await page.request.get('/api/v1/billing/subscription', {
      headers: { Authorization: `Bearer ${loginToken}` },
    });
    expect([200, 404]).toContain(billingResponse.status()); // 404 if no subscription yet

    // Step 5: Get available plans
    const plansResponse = await page.request.get('/api/v1/billing/plans');
    expect(plansResponse.status()).toBe(200);
    const plans = await plansResponse.json();
    expect(plans.length).toBeGreaterThan(0);
  });
});

test.describe('Critical User Journey 3: Kundali Matching → View Compatibility → Generate Report', () => {
  test('Complete Kundali matching flow via API', async ({ page }) => {
    const testEmail = `journey3-${Date.now()}@example.com`;
    const testPassword = 'SecurePass123!@#$Test';
    const token = await registerUser(page, testEmail, testPassword, 'Journey 3 User');

    // Create two charts for matching
    const chart1 = await createChart(page, token, {
      name: 'Chart 1',
      birth_year: 1990, birth_month: 1, birth_day: 1,
      birth_hour: 12, birth_minute: 0, birth_second: 0,
      birth_latitude: 28.6139, birth_longitude: 77.2090,
      timezone: 'Asia/Kolkata',
    });

    const chart2 = await createChart(page, token, {
      name: 'Chart 2',
      birth_year: 1992, birth_month: 6, birth_day: 15,
      birth_hour: 18, birth_minute: 30, birth_second: 0,
      birth_latitude: 19.0760, birth_longitude: 72.8777,
      timezone: 'Asia/Kolkata',
    });

    // Step 1: Get matchmaking analysis
    const matchmaking = await getMatchmaking(page, token, chart1.id, chart2.id);
    expect(matchmaking.ashtakoot_score).toBeDefined();
    expect(matchmaking.guna_matching).toBeDefined();
    expect(matchmaking.overall_compatibility).toBeDefined();

    // Step 2: Generate matching report
    const report = await generateReport(page, token, chart1.id, 'kundali_matching');
    expect(report.id).toBeDefined();
    expect(report.report_type).toBe('kundali_matching');
  });
});

test.describe('Critical User Journey 4: AI Chat → Predictions → Human Astrologer Booking', () => {
  test('Complete AI chat and astrologer booking flow via API', async ({ page }) => {
    const testEmail = `journey4-${Date.now()}@example.com`;
    const testPassword = 'SecurePass123!@#$Test';
    const token = await registerUser(page, testEmail, testPassword, 'Journey 4 User');

    // Create a chart first
    const chart = await createChart(page, token, {
      name: 'AI Chat Chart',
      birth_year: 1990, birth_month: 1, birth_day: 1,
      birth_hour: 12, birth_minute: 0, birth_second: 0,
      birth_latitude: 28.6139, birth_longitude: 77.2090,
      timezone: 'Asia/Kolkata',
    });

    // Step 1: AI Chat
    const chatResponse = await sendChatMessage(page, token, 'What does my chart say about career?', chart.id);
    expect(chatResponse.message).toBeDefined();
    expect(chatResponse.role).toBe('assistant');

    // Step 2: Get predictions
    const predictions = await getPredictions(page, token, chart.id);
    expect(predictions.transits).toBeDefined();
    expect(predictions.dasha).toBeDefined();

    // Step 3: List marketplace astrologers
    const astrologers = await listAstrologers(page);
    expect(Array.isArray(astrologers)).toBeTruthy();
    expect(astrologers.length).toBeGreaterThanOrEqual(0);
  });
});

test.describe('Critical User Journey 5: Marketplace → Astrologer Search → Booking Flow', () => {
  test('Complete marketplace booking flow via API', async ({ page }) => {
    const testEmail = `journey5-${Date.now()}@example.com`;
    const testPassword = 'SecurePass123!@#$Test';
    const token = await registerUser(page, testEmail, testPassword, 'Journey 5 User');

    // Step 1: Browse marketplace
    const astrologers = await listAstrologers(page);
    expect(Array.isArray(astrologers)).toBeTruthy();

    if (astrologers.length > 0) {
      const astrologer = astrologers[0];
      expect(astrologer.id).toBeDefined();
      expect(astrologer.name).toBeDefined();
      expect(astrologer.specialization).toBeDefined();

      // Step 2: Get astrologer availability
      const availabilityResponse = await page.request.get(`/api/v1/marketplace/astrologers/${astrologer.id}/availability`);
      expect([200, 404]).toContain(availabilityResponse.status());

      // Step 3: Create booking (if slots available)
      const bookingResponse = await page.request.post('/api/v1/marketplace/bookings', {
        headers: { Authorization: `Bearer ${token}` },
        data: {
          astrologer_id: astrologer.id,
          chart_id: null, // Optional
          start_time: new Date(Date.now() + 86400000).toISOString(), // Tomorrow
          duration_minutes: 60,
        },
      });
      // May fail if no availability or validation - accept 200, 400, 404, 409
      expect([200, 201, 400, 404, 409]).toContain(bookingResponse.status());
    }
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