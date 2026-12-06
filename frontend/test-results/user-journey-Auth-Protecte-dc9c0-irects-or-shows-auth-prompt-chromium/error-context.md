# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: user-journey.spec.ts >> Auth-Protected Page Redirect Tests >> Kundali Matching redirects or shows auth prompt
- Location: e2e/user-journey.spec.ts:201:5

# Error details

```
Error: expect(received).toBeTruthy()

Received: false
```

# Page snapshot

```yaml
- generic [active] [ref=e1]:
  - generic [ref=e6] [cursor=pointer]:
    - button "Open Next.js Dev Tools" [ref=e7]
    - generic [ref=e11]:
      - button "Open issues overlay" [ref=e12]:
        - generic [ref=e13]:
          - generic [aria-hidden] [ref=e14]: "2"
          - generic [ref=e15]: "3"
        - generic [ref=e16]:
          - text: Issue
          - generic [aria-hidden] [ref=e17]: s
      - button "Collapse issues badge" [ref=e18]
  - banner [ref=e21]:
    - generic [ref=e22]:
      - link "🪐 Luck" [ref=e23] [cursor=pointer]:
        - /url: /
        - generic [ref=e24]: 🪐
        - generic [ref=e25]: Luck
      - navigation [ref=e26]:
        - link "Home" [ref=e27] [cursor=pointer]:
          - /url: /
        - link "Charts" [ref=e28] [cursor=pointer]:
          - /url: /charts
        - link "Dashboard" [ref=e29] [cursor=pointer]:
          - /url: /dashboard
        - link "Chat" [ref=e30] [cursor=pointer]:
          - /url: /chat
        - link "Matching" [ref=e31] [cursor=pointer]:
          - /url: /matching
        - link "Predictions" [ref=e32] [cursor=pointer]:
          - /url: /predictions
        - link "Marketplace" [ref=e33] [cursor=pointer]:
          - /url: /marketplace
        - link "Billing" [ref=e34] [cursor=pointer]:
          - /url: /billing
        - link "Settings" [ref=e35] [cursor=pointer]:
          - /url: /settings
      - generic [ref=e36]:
        - button "Toggle theme" [ref=e37]
        - generic [ref=e40]:
          - link "Login" [ref=e41] [cursor=pointer]:
            - /url: /auth/login
          - link "Get Started" [ref=e42] [cursor=pointer]:
            - /url: /auth/register
  - generic [ref=e43]:
    - generic [ref=e44]: ⚠️
    - heading "Something went wrong" [level=1] [ref=e45]
    - paragraph [ref=e46]: "Failed to call `useTranslations` because the context from `NextIntlClientProvider` was not found. This can happen because: 1) You intended to render this component as a Server Component, the render failed, and therefore React attempted to render the component on the client instead. If this is the case, check the console for server errors. 2) You intended to render this component on the client side, but no context was found. Learn more about this error here: https://next-intl.dev/docs/environments/server-client-components#missing-context"
    - paragraph
    - button "Try Again" [ref=e47]
  - alert [ref=e48]
```

# Test source

```ts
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
  140 |       await expect(page.locator('body')).toBeVisible();
  141 |     });
  142 |   }
  143 | });
  144 | 
  145 | test.describe('Responsive Design', () => {
  146 |   test('Mobile viewport - Dashboard', async ({ page }) => {
  147 |     await page.setViewportSize({ width: 375, height: 667 });
  148 |     await page.goto(`${BASE_PATH}/dashboard`);
  149 |     await expect(page.locator('h1')).toBeVisible({ timeout: 10000 });
  150 |   });
  151 | 
  152 |   test('Tablet viewport - Charts', async ({ page }) => {
  153 |     await page.setViewportSize({ width: 768, height: 1024 });
  154 |     await page.goto(`${BASE_PATH}/charts`);
  155 |     await expect(page.locator('h1')).toBeVisible({ timeout: 10000 });
  156 |   });
  157 | 
  158 |   test('Desktop viewport - Marketplace', async ({ page }) => {
  159 |     await page.setViewportSize({ width: 1920, height: 1080 });
  160 |     await page.goto(`${BASE_PATH}/marketplace`);
  161 |     await expect(page.locator('h1')).toBeVisible({ timeout: 10000 });
  162 |   });
  163 | });
  164 | 
  165 | test.describe('Public Page Load Tests', () => {
  166 |   // Test that public locale-prefixed pages load without server errors
  167 |   // (pages that don't require authentication)
  168 |   const publicPages = [
  169 |     { path: '/', name: 'Homepage' },
  170 |   ];
  171 | 
  172 |   for (const { path, name } of publicPages) {
  173 |     test(`${name} loads without server error`, async ({ page }) => {
  174 |       await page.goto(`${BASE_PATH}${path}`);
  175 |       // Should not show "Something went wrong" error page
  176 |       await expect(page.locator('h1:has-text("Something went wrong")')).not.toBeVisible({ timeout: 5000 });
  177 |       // Page should have loaded something
  178 |       await expect(page.locator('body')).toBeVisible({ timeout: 10000 });
  179 |     });
  180 |   }
  181 | });
  182 | 
  183 | test.describe('Auth-Protected Page Redirect Tests', () => {
  184 |   // Test that auth-protected pages redirect to login when not authenticated
  185 |   const protectedPages = [
  186 |     { path: '/auth/login', name: 'Login Page' },
  187 |     { path: '/auth/register', name: 'Register Page' },
  188 |     { path: '/charts', name: 'Charts List' },
  189 |     { path: '/charts/new', name: 'New Chart Page' },
  190 |     { path: '/matching', name: 'Kundali Matching' },
  191 |     { path: '/chat', name: 'AI Chat' },
  192 |     { path: '/marketplace', name: 'Marketplace' },
  193 |     { path: '/billing', name: 'Billing' },
  194 |     { path: '/dashboard', name: 'Dashboard' },
  195 |     { path: '/settings', name: 'Settings' },
  196 |     { path: '/predictions', name: 'Predictions' },
  197 |     { path: '/reports', name: 'Reports' },
  198 |   ];
  199 | 
  200 |   for (const { path, name } of protectedPages) {
  201 |     test(`${name} redirects or shows auth prompt`, async ({ page }) => {
  202 |       await page.goto(`${BASE_PATH}${path}`);
  203 |       // Should either redirect to login or show login form
  204 |       // Both indicate proper auth protection
  205 |       const isLoginPage = page.url().includes('/auth/login');
  206 |       const hasLoginForm = await page.locator('form:has(input[name="email"]), form:has(input[type="email"])').count() > 0;
  207 |       const hasRedirectNotice = await page.locator('text=redirect, text=login, text=sign in, text=authenticate').count() > 0;
  208 | 
> 209 |       expect(isLoginPage || hasLoginForm || hasRedirectNotice).toBeTruthy();
      |                                                                ^ Error: expect(received).toBeTruthy()
  210 |     });
  211 |   }
  212 | });
```