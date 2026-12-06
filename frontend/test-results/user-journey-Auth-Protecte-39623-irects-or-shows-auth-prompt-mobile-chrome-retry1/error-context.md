# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: user-journey.spec.ts >> Auth-Protected Page Redirect Tests >> Register Page redirects or shows auth prompt
- Location: e2e/user-journey.spec.ts:201:5

# Error details

```
Error: expect(received).toBeTruthy()

Received: false
```

```
Error: Channel closed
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
      - generic [ref=e26]:
        - button "Toggle theme" [ref=e27]
        - button "Toggle menu" [ref=e30]
  - generic [ref=e32]:
    - generic [ref=e33]: ⚠️
    - heading "Something went wrong" [level=1] [ref=e34]
    - paragraph [ref=e35]: "Failed to call `useTranslations` because the context from `NextIntlClientProvider` was not found. This can happen because: 1) You intended to render this component as a Server Component, the render failed, and therefore React attempted to render the component on the client instead. If this is the case, check the console for server errors. 2) You intended to render this component on the client side, but no context was found. Learn more about this error here: https://next-intl.dev/docs/environments/server-client-components#missing-context"
    - paragraph
    - button "Try Again" [ref=e36]
  - alert [ref=e37]
```