# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: user-journey.spec.ts >> Page Load Tests >> Dashboard loads without server error
- Location: e2e/user-journey.spec.ts:185:5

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

```
Error: Channel closed
```