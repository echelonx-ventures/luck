import { test, expect } from '@playwright/test';

test.describe('Critical User Journeys', () => {
  test.beforeEach(async ({ page }) => {
    // Navigate to home page
    await page.goto('/');
  });

  test('Register -> Create Chart -> View Chart -> Generate Report -> Download', async ({ page }) => {
    // Step 1: Register
    await page.goto('/register');
    await page.fill('[name="email"]', `test-${Date.now()}@example.com`);
    await page.fill('[name="password"]', 'SecurePass123!');
    await page.fill('[name="name"]', 'Test User');
    await page.click('button[type="submit"]');

    // Should redirect to dashboard or charts page
    await expect(page).toHaveURL(/.*(dashboard|charts)/);

    // Step 2: Create Chart
    await page.goto('/charts/new');
    await page.fill('[name="name"]', 'My Birth Chart');
    await page.fill('[name="date_of_birth"]', '1990-01-01');
    await page.fill('[name="time_of_birth"]', '12:00');
    await page.fill('[name="latitude"]', '28.6139');
    await page.fill('[name="longitude"]', '77.2090');
    await page.fill('[name="timezone"]', 'Asia/Kolkata');
    await page.click('button[type="submit"]');

    // Should redirect to chart detail
    await expect(page).toHaveURL(/\/charts\/[a-f0-9-]+/);

    // Step 3: View Chart - verify key data is displayed
    await expect(page.locator('text=My Birth Chart')).toBeVisible();
    await expect(page.locator('text=Planetary Positions')).toBeVisible();

    // Step 4: Generate Report
    await page.click('text=Generate Report');
    await page.waitForSelector('text=Report Generated', { timeout: 30000 });

    // Step 5: Download Report
    const downloadPromise = page.waitForEvent('download');
    await page.click('text=Download PDF');
    const download = await downloadPromise;

    expect(download.suggestedFilename()).toMatch(/\.pdf$/);
  });

  test('Login -> Dashboard -> Settings -> Logout', async ({ page }) => {
    // Login
    await page.goto('/login');
    await page.fill('[name="email"]', 'test@example.com');
    await page.fill('[name="password"]', 'password123');
    await page.click('button[type="submit"]');

    await expect(page).toHaveURL(/.*dashboard/);

    // Navigate to settings
    await page.goto('/settings');
    await expect(page.locator('text=Profile')).toBeVisible();

    // Logout
    await page.click('text=Logout');
    await expect(page).toHaveURL('/login');
  });

  test('Kundali Matching -> View Compatibility', async ({ page }) => {
    await page.goto('/matching');

    // Fill first chart
    await page.fill('[name="person1_name"]', 'Person A');
    await page.fill('[name="person1_dob"]', '1990-01-01');
    await page.fill('[name="person1_tob"]', '12:00');
    await page.fill('[name="person1_lat"]', '28.6139');
    await page.fill('[name="person1_lon"]', '77.2090');

    // Fill second chart
    await page.fill('[name="person2_name"]', 'Person B');
    await page.fill('[name="person2_dob"]', '1992-05-15');
    await page.fill('[name="person2_tob"]', '14:30');
    await page.fill('[name="person2_lat"]', '19.0760');
    await page.fill('[name="person2_lon"]', '72.8777');

    await page.click('button[type="submit"]');

    // Verify results
    await expect(page.locator('text=Ashtakoot')).toBeVisible();
    await expect(page.locator('text=Score')).toBeVisible();
  });

  test('Billing Page -> View Plans', async ({ page }) => {
    await page.goto('/billing');
    await expect(page.locator('text=Current Plan')).toBeVisible();
    await expect(page.locator('text=Upgrade')).toBeVisible();
  });

  test('Health Check Endpoints', async ({ page }) => {
    const response = await page.request.get('/health');
    expect(response.ok()).toBeTruthy();

    const data = await response.json();
    expect(data.status).toBe('ok');

    const readyResponse = await page.request.get('/health/ready');
    expect(readyResponse.ok()).toBeTruthy();
  });
});

test.describe('API Endpoints', () => {
  test('Auth endpoints accessible', async ({ request }) => {
    // Register
    const registerResponse = await request.post('/api/v1/auth/register', {
      data: {
        email: `api-test-${Date.now()}@example.com`,
        password: 'SecurePass123!',
        name: 'API Test User',
      },
    });
    expect(registerResponse.status()).toBe(200);

    const registerData = await registerResponse.json();
    expect(registerData.access_token).toBeDefined();

    // Login
    const loginResponse = await request.post('/api/v1/auth/login', {
      data: {
        email: `api-test-${Date.now()}@example.com`,
        password: 'SecurePass123!',
      },
    });
    expect(loginResponse.status()).toBe(200);
  });

  test('Chart CRUD', async ({ request }) => {
    // First register and login
    const registerResponse = await request.post('/api/v1/auth/register', {
      data: {
        email: `chart-test-${Date.now()}@example.com`,
        password: 'SecurePass123!',
        name: 'Chart Test User',
      },
    });
    const { access_token } = await registerResponse.json();

    const headers = { Authorization: `Bearer ${access_token}` };

    // Create chart
    const createResponse = await request.post('/api/v1/charts', {
      headers,
      data: {
        name: 'Test Chart',
        date_of_birth: '1990-01-01',
        time_of_birth: '12:00:00',
        latitude: 28.6139,
        longitude: 77.2090,
        timezone: 'Asia/Kolkata',
      },
    });
    expect(createResponse.status()).toBe(200);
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