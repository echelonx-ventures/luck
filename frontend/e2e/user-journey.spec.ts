import { test, expect } from '@playwright/test';

const LOCALE = 'en';
const BASE_PATH = `/${LOCALE}`;

test.describe.configure({ retries: 2 });

test.describe('Critical User Journey 1: Register → Create Chart → Generate Report → Download', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto(`${BASE_PATH}/`);
  });

  test('Complete chart creation and report flow', async ({ page }) => {
    // Step 1: Register new user
    await page.goto(`${BASE_PATH}/auth/register`);
    await expect(page.locator('h1')).toContainText(/Register|Sign Up/);

    const testEmail = `test-${Date.now()}@example.com`;
    await page.fill('[name="email"]', testEmail);
    await page.fill('[name="password"]', 'SecurePass123!');
    await page.fill('[name="name"]', 'Test User');
    await page.click('button[type="submit"]');

    // Should redirect to dashboard or charts page
    await expect(page).toHaveURL(new RegExp(`${BASE_PATH}/(dashboard|charts)`));

    // Step 2: Create Birth Chart
    await page.goto(`${BASE_PATH}/charts/new`);
    await expect(page.locator('h1')).toContainText(/Create|New Chart/);

    await page.fill('[name="name"]', 'My Birth Chart');
    await page.fill('[name="date_of_birth"]', '1990-01-01');
    await page.fill('[name="time_of_birth"]', '12:00');
    await page.fill('[name="latitude"]', '28.6139');
    await page.fill('[name="longitude"]', '77.2090');
    await page.fill('[name="timezone"]', 'Asia/Kolkata');
    await page.click('button[type="submit"]');

    // Should redirect to chart detail page
    await expect(page).toHaveURL(new RegExp(`${BASE_PATH}/charts/[a-f0-9-]+`));

    // Step 3: View Chart - verify key data is displayed
    await expect(page.locator('text=My Birth Chart')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Planetary Positions')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Houses')).toBeVisible({ timeout: 10000 });

    // Step 4: Generate Report
    await page.click('text=Generate Report');
    await page.waitForSelector('text=Report Generated', { timeout: 60000 });

    // Step 5: Download Report
    const downloadPromise = page.waitForEvent('download');
    await page.click('text=Download PDF');
    const download = await downloadPromise;

    expect(download.suggestedFilename()).toMatch(/\.pdf$/);
  });
});

test.describe('Critical User Journey 2: Login → Dashboard → Settings → Billing → Upgrade', () => {
  test('Complete authenticated user flow with billing', async ({ page }) => {
    // Step 1: Login
    await page.goto(`${BASE_PATH}/auth/login`);
    await expect(page.locator('h1')).toContainText(/Login|Sign In/);

    // Use existing test user or create one
    await page.fill('[name="email"]', 'test@example.com');
    await page.fill('[name="password"]', 'password123');
    await page.click('button[type="submit"]');

    await expect(page).toHaveURL(new RegExp(`${BASE_PATH}/dashboard`));
    await expect(page.locator('text=Welcome')).toBeVisible({ timeout: 10000 });

    // Step 2: Navigate to Settings
    await page.goto(`${BASE_PATH}/settings`);
    await expect(page.locator('text=Profile')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Notifications')).toBeVisible({ timeout: 5000 });

    // Step 3: Navigate to Billing
    await page.goto(`${BASE_PATH}/billing`);
    await expect(page.locator('text=Current Plan')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Upgrade')).toBeVisible({ timeout: 5000 });

    // Step 4: View available plans
    await expect(page.locator('text=Free')).toBeVisible({ timeout: 5000 });
    await expect(page.locator('text=Pro')).toBeVisible({ timeout: 5000 });
    await expect(page.locator('text=Enterprise')).toBeVisible({ timeout: 5000 });
  });
});

test.describe('Critical User Journey 3: Kundali Matching → View Compatibility → Generate Report', () => {
  test('Complete Kundali matching flow', async ({ page }) => {
    await page.goto(`${BASE_PATH}/matching`);
    await expect(page.locator('h1')).toContainText(/Match|Compatibility|Kundali/);

    // Fill first person details
    await page.fill('[name="person1_name"]', 'Person A');
    await page.fill('[name="person1_dob"]', '1990-01-01');
    await page.fill('[name="person1_tob"]', '12:00');
    await page.fill('[name="person1_lat"]', '28.6139');
    await page.fill('[name="person1_lon"]', '77.2090');
    await page.fill('[name="person1_timezone"]', 'Asia/Kolkata');

    // Fill second person details
    await page.fill('[name="person2_name"]', 'Person B');
    await page.fill('[name="person2_dob"]', '1992-05-15');
    await page.fill('[name="person2_tob"]', '14:30');
    await page.fill('[name="person2_lat"]', '19.0760');
    await page.fill('[name="person2_lon"]', '72.8777');
    await page.fill('[name="person2_timezone"]', 'Asia/Kolkata');

    // Submit matching
    await page.click('button[type="submit"]');

    // Verify results - Ashtakoot score
    await expect(page.locator('text=Ashtakoot')).toBeVisible({ timeout: 30000 });
    await expect(page.locator('text=Score')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Guna')).toBeVisible({ timeout: 10000 });

    // Verify detailed compatibility sections
    await expect(page.locator('text=Mental Compatibility')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Physical Compatibility')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Emotional Compatibility')).toBeVisible({ timeout: 10000 });
  });
});

test.describe('Critical User Journey 4: AI Chat → Predictions → Human Astrologer Booking', () => {
  test('Complete AI chat and astrologer booking flow', async ({ page }) => {
    // Login first (assuming authenticated state)
    await page.goto(`${BASE_PATH}/auth/login`);
    await page.fill('[name="email"]', 'test@example.com');
    await page.fill('[name="password"]', 'password123');
    await page.click('button[type="submit"]');
    await expect(page).toHaveURL(new RegExp(`${BASE_PATH}/dashboard`));

    // Step 1: Navigate to Chat
    await page.goto(`${BASE_PATH}/chat`);
    await expect(page.locator('h1')).toContainText(/Chat|AI Astrologer/);

    // Step 2: Send a message
    await page.fill('[placeholder*="Ask"]', 'What does my birth chart say about my career?');
    await page.click('button[type="submit"]');

    // Wait for AI response (streaming)
    await page.waitForSelector('[data-testid="ai-response"]', { timeout: 60000 });
    await expect(page.locator('[data-testid="ai-response"]')).toBeVisible();

    // Step 3: Navigate to Predictions
    await page.goto(`${BASE_PATH}/predictions`);
    await expect(page.locator('h1')).toContainText(/Prediction|Transit/);
    await expect(page.locator('text=Transit Timeline')).toBeVisible({ timeout: 10000 });

    // Step 4: Navigate to Marketplace to book human astrologer
    await page.goto(`${BASE_PATH}/marketplace`);
    await expect(page.locator('h1')).toContainText(/Marketplace|Astrologers/);

    // Find and click on an astrologer
    await expect(page.locator('[data-testid="astrologer-card"]').first()).toBeVisible({ timeout: 10000 });
    await page.locator('[data-testid="astrologer-card"]').first().click();

    // Verify booking page
    await expect(page.locator('text=Book Session')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Select Time')).toBeVisible({ timeout: 5000 });
  });
});

test.describe('Critical User Journey 5: Marketplace → Astrologer Search → Booking Flow', () => {
  test('Complete marketplace booking flow', async ({ page }) => {
    // Login
    await page.goto(`${BASE_PATH}/auth/login`);
    await page.fill('[name="email"]', 'test@example.com');
    await page.fill('[name="password"]', 'password123');
    await page.click('button[type="submit"]');
    await expect(page).toHaveURL(new RegExp(`${BASE_PATH}/dashboard`));

    // Step 1: Browse marketplace
    await page.goto(`${BASE_PATH}/marketplace`);
    await expect(page.locator('h1')).toContainText(/Marketplace|Astrologers/);

    // Step 2: Filter astrologers
    await expect(page.locator('text=Specialization')).toBeVisible({ timeout: 10000 });
    await page.selectOption('select[name="specialization"]', 'Vedic Astrology');
    await page.selectOption('select[name="language"]', 'English');

    // Step 3: View astrologer profile
    await page.locator('[data-testid="astrologer-card"]').first().click();
    await expect(page.locator('text=About')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Experience')).toBeVisible({ timeout: 5000 });
    await expect(page.locator('text=Reviews')).toBeVisible({ timeout: 5000 });

    // Step 4: Book session
    await page.click('text=Book Session');
    await expect(page.locator('text=Select Date')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Select Time Slot')).toBeVisible({ timeout: 5000 });

    // Step 5: Confirm booking
    await page.click('[data-testid="time-slot"]:first-child');
    await page.click('text=Confirm Booking');
    await expect(page.locator('text=Booking Confirmed')).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Meeting Link')).toBeVisible({ timeout: 5000 });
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
    await expect(page.locator('h1')).toBeVisible({ timeout: 10000 });
  });

  test('Tablet viewport - Charts', async ({ page }) => {
    await page.setViewportSize({ width: 768, height: 1024 });
    await page.goto(`${BASE_PATH}/charts`);
    await expect(page.locator('h1')).toBeVisible({ timeout: 10000 });
  });

  test('Desktop viewport - Marketplace', async ({ page }) => {
    await page.setViewportSize({ width: 1920, height: 1080 });
    await page.goto(`${BASE_PATH}/marketplace`);
    await expect(page.locator('h1')).toBeVisible({ timeout: 10000 });
  });
});