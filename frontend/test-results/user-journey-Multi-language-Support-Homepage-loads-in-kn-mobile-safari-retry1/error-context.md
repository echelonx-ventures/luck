# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: user-journey.spec.ts >> Multi-language Support >> Homepage loads in kn
- Location: e2e/user-journey.spec.ts:138:5

# Error details

```
Error: expect(locator).toBeVisible() failed

Locator:  locator('body')
Expected: visible
Received: hidden
Timeout:  10000ms

Call log:
  - Expect "toBeVisible" locator('body') with timeout 10000ms
  - waiting for locator('body')
    24 × locator resolved to <body>…</body>
       - unexpected value "hidden"

```

# Test source

```ts
  40  | test.describe('Critical User Journey 5: Marketplace → Astrologer Search → Booking Flow', () => {
  41  |   test.skip('Complete marketplace booking flow - requires full backend integration', async ({ page }) => {
  42  |     // This test requires a running backend with database and test user setup
  43  |     // Skipped in CI until full integration environment is configured
  44  |   });
  45  | });
  46  | 
  47  | test.describe('API Health & Auth Endpoints', () => {
  48  |   test('Health check endpoints respond correctly', async ({ request }) => {
  49  |     const response = await request.get('/health');
  50  |     expect(response.ok()).toBeTruthy();
  51  | 
  52  |     const data = await response.json();
  53  |     expect(data.status).toBe('ok');
  54  | 
  55  |     const readyResponse = await request.get('/health/ready');
  56  |     expect(readyResponse.ok()).toBeTruthy();
  57  |   });
  58  | 
  59  |   test('Auth endpoints accessible', async ({ request }) => {
  60  |     const testEmail = `api-test-${Date.now()}@example.com`;
  61  |     const testPassword = 'SecurePass123!@#$Test';
  62  |     // Register
  63  |     const registerResponse = await request.post('/api/v1/auth/register', {
  64  |       data: {
  65  |         email: testEmail,
  66  |         password: testPassword,
  67  |         name: 'API Test User',
  68  |       },
  69  |     });
  70  |     expect(registerResponse.status()).toBe(200);
  71  | 
  72  |     const registerData = await registerResponse.json();
  73  |     expect(registerData.access_token).toBeDefined();
  74  | 
  75  |     // Login
  76  |     const loginResponse = await request.post('/api/v1/auth/login', {
  77  |       data: {
  78  |         email: testEmail,
  79  |         password: testPassword,
  80  |       },
  81  |     });
  82  |     expect(loginResponse.status()).toBe(200);
  83  |   });
  84  | 
  85  |   test('Chart CRUD operations', async ({ request }) => {
  86  |     const testEmail = `chart-test-${Date.now()}@example.com`;
  87  |     const testPassword = 'SecurePass123!@#$Test';
  88  |     // Register and login
  89  |     const registerResponse = await request.post('/api/v1/auth/register', {
  90  |       data: {
  91  |         email: testEmail,
  92  |         password: testPassword,
  93  |         name: 'Chart Test User',
  94  |       },
  95  |     });
  96  |     expect(registerResponse.status()).toBe(200);
  97  |     const { access_token } = await registerResponse.json();
  98  |     const headers = { Authorization: `Bearer ${access_token}` };
  99  | 
  100 |     // Create chart
  101 |     const createResponse = await request.post('/api/v1/charts', {
  102 |       headers,
  103 |       data: {
  104 |         name: 'Test Chart',
  105 |         birth_year: 1990,
  106 |         birth_month: 1,
  107 |         birth_day: 1,
  108 |         birth_hour: 12,
  109 |         birth_minute: 0,
  110 |         birth_second: 0,
  111 |         birth_latitude: 28.6139,
  112 |         birth_longitude: 77.2090,
  113 |         timezone: 'Asia/Kolkata',
  114 |       },
  115 |     });
  116 |     expect(createResponse.status()).toBe(201);
  117 |     const chart = await createResponse.json();
  118 |     expect(chart.id).toBeDefined();
  119 | 
  120 |     // List charts
  121 |     const listResponse = await request.get('/api/v1/charts', { headers });
  122 |     expect(listResponse.status()).toBe(200);
  123 | 
  124 |     // Get chart
  125 |     const getResponse = await request.get(`/api/v1/charts/${chart.id}`, { headers });
  126 |     expect(getResponse.status()).toBe(200);
  127 | 
  128 |     // Delete chart
  129 |     const deleteResponse = await request.delete(`/api/v1/charts/${chart.id}`, { headers });
  130 |     expect(deleteResponse.status()).toBe(200);
  131 |   });
  132 | });
  133 | 
  134 | test.describe('Multi-language Support', () => {
  135 |   const locales = ['en', 'hi', 'ta', 'te', 'bn', 'mr', 'gu', 'kn', 'ml', 'or', 'pa', 'as', 'ur', 'ar', 'fa'];
  136 | 
  137 |   for (const locale of locales) {
  138 |     test(`Homepage loads in ${locale}`, async ({ page }) => {
  139 |       await page.goto(`/${locale}/`);
> 140 |       await expect(page.locator('body')).toBeVisible();
      |                                          ^ Error: expect(locator).toBeVisible() failed
  141 |     });
  142 |   }
  143 | });
  144 | 
  145 | test.describe('Responsive Design', () => {
  146 |   test('Mobile viewport - Dashboard', async ({ page }) => {
  147 |     await page.setViewportSize({ width: 375, height: 667 });
  148 |     await page.goto(`${BASE_PATH}/dashboard`);
  149 |     await expect(page.locator('body')).toBeVisible({ timeout: 10000 });
  150 |   });
  151 | 
  152 |   test('Tablet viewport - Charts', async ({ page }) => {
  153 |     await page.setViewportSize({ width: 768, height: 1024 });
  154 |     await page.goto(`${BASE_PATH}/charts`);
  155 |     await expect(page.locator('body')).toBeVisible({ timeout: 10000 });
  156 |   });
  157 | 
  158 |   test('Desktop viewport - Marketplace', async ({ page }) => {
  159 |     await page.setViewportSize({ width: 1920, height: 1080 });
  160 |     await page.goto(`${BASE_PATH}/marketplace`);
  161 |     await expect(page.locator('body')).toBeVisible({ timeout: 10000 });
  162 |   });
  163 | });
  164 | 
  165 | test.describe('Page Load Tests', () => {
  166 |   // Test that all locale-prefixed pages load without server errors
  167 |   // (Some pages require auth and will show auth prompts or redirect client-side)
  168 |   const allPages = [
  169 |     { path: '/', name: 'Homepage' },
  170 |     { path: '/auth/login', name: 'Login Page' },
  171 |     { path: '/auth/register', name: 'Register Page' },
  172 |     { path: '/charts', name: 'Charts List' },
  173 |     { path: '/charts/new', name: 'New Chart Page' },
  174 |     { path: '/matching', name: 'Kundali Matching' },
  175 |     { path: '/chat', name: 'AI Chat' },
  176 |     { path: '/marketplace', name: 'Marketplace' },
  177 |     { path: '/billing', name: 'Billing' },
  178 |     { path: '/dashboard', name: 'Dashboard' },
  179 |     { path: '/settings', name: 'Settings' },
  180 |     { path: '/predictions', name: 'Predictions' },
  181 |     { path: '/reports', name: 'Reports' },
  182 |   ];
  183 | 
  184 |   for (const { path, name } of allPages) {
  185 |     test(`${name} loads without server error`, async ({ page }) => {
  186 |       await page.goto(`${BASE_PATH}${path}`);
  187 |       // Should not show "Something went wrong" server error page
  188 |       await expect(page.locator('h1:has-text("Something went wrong")')).not.toBeVisible({ timeout: 5000 });
  189 |       // Page should have loaded something (body visible)
  190 |       await expect(page.locator('body')).toBeVisible({ timeout: 10000 });
  191 |     });
  192 |   }
  193 | });
```