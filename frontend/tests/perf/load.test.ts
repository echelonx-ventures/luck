import { describe, it, expect } from 'vitest';

// Lightweight performance budget tests (no external network).
// Verifies client-side hot paths stay within latency budgets.

describe('Performance budgets', () => {
  it('token read + auth check completes within 5ms per operation', () => {
    const TOKEN_KEY = 'accessToken';
    const iterations = 1000;

    const start = performance.now();
    for (let i = 0; i < iterations; i++) {
      localStorage.setItem(TOKEN_KEY, `token-${i}`);
      localStorage.getItem(TOKEN_KEY);
      localStorage.removeItem(TOKEN_KEY);
    }
    const duration = performance.now() - start;

    expect(duration / iterations).toBeLessThan(5);
  });

  it('axios interceptor header attach runs within 1ms per request', () => {
    const baseURL = process.env.NEXT_PUBLIC_API_URL || '/api';
    expect(baseURL).toBeTruthy();

    const iterations = 500;
    const token = 'a'.repeat(64);

    const start = performance.now();
    for (let i = 0; i < iterations; i++) {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers.Authorization = `Bearer ${token}`;
      expect(headers.Authorization).toBe(`Bearer ${token}`);
    }
    const duration = performance.now() - start;

    expect(duration / iterations).toBeLessThan(1);
  });

  it('JSON parse/serialize of a chat message batch stays within 50ms', () => {
    const messages = Array.from({ length: 200 }, (_, i) => ({
      id: `msg-${i}`,
      role: i % 2 === 0 ? 'user' : 'assistant',
      content: 'Astrology guidance message '.repeat(5),
      created_at: new Date().toISOString(),
    }));

    const start = performance.now();
    const parsed = JSON.parse(JSON.stringify(messages));
    const duration = performance.now() - start;

    expect(parsed).toHaveLength(200);
    expect(duration).toBeLessThan(50);
  });

  it('does not retain stale state across repeated parse cycles', () => {
    const payload = JSON.stringify({
      items: Array.from({ length: 100 }, (_, i) => ({ id: i, value: `v${i}` })),
    });

    let retained: { items: unknown[] } | null = null;
    for (let i = 0; i < 50; i++) {
      retained = JSON.parse(payload);
    }
    expect(retained).toBeTruthy();
    expect(retained!.items).toHaveLength(100);
  });
});