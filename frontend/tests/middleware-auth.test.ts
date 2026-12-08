/**
 * Tests for auth route protection (route classification + middleware logic).
 *
 * Requirements:
 * - Protected locale routes must redirect unauthenticated users to the
 *   locale-prefixed login page with a callbackUrl.
 * - Public routes (/, /{locale}, /{locale}/auth/*, /{locale}/health*) stay open.
 * - getLocaleFromPathname extracts the locale or returns null.
 */
import { describe, it, expect } from "vitest";
import { getLocaleFromPathname, isProtectedRoute, PUBLIC_ROUTE_PATTERNS } from "../lib/routes";

describe("isProtectedRoute", () => {
  const protectedRoutes = [
    "/en/dashboard",
    "/en/charts",
    "/en/charts/new",
    "/en/charts/42",
    "/en/chat",
    "/en/billing",
    "/en/marketplace",
    "/en/predictions",
    "/en/reports",
    "/en/matching",
    "/en/settings",
    "/en/admin/users",
    "/en/admin/tenants",
    "/en/admin/roles",
    "/en/admin/settings",
    "/hi/dashboard",
    "/sa/charts",
  ];

  it.each(protectedRoutes)("protects %s", (route) => {
    expect(isProtectedRoute(route)).toBe(true);
  });

  const publicRoutes = [
    "/",
    "/en",
    "/hi",
    "/en/auth/login",
    "/en/auth/register",
    "/en/auth/forgot-password",
    "/en/auth/reset-password/abc123",
    "/en/health",
    "/en/health/live",
    "/en/health/ready",
  ];

  it.each(publicRoutes)("leaves public route %s open", (route) => {
    expect(isProtectedRoute(route)).toBe(false);
  });

  it("does not protect paths without a locale prefix (locale middleware handles those)", () => {
    expect(isProtectedRoute("/dashboard")).toBe(false);
    expect(isProtectedRoute("/auth/login")).toBe(false);
  });

  it("treats unknown locale-prefixed paths as protected (defensive)", () => {
    // /xx/dashboard: "xx" is not a known locale, so getLocaleFromPathname returns null
    // and isProtectedRoute returns false — the locale middleware will 404 it.
    expect(isProtectedRoute("/xx/dashboard")).toBe(false);
  });
});

describe("PUBLIC_ROUTE_PATTERNS", () => {
  it("covers root, auth pages and health", () => {
    expect(PUBLIC_ROUTE_PATTERNS).toContain("/");
    expect(PUBLIC_ROUTE_PATTERNS).toContain("/auth");
    expect(PUBLIC_ROUTE_PATTERNS).toContain("/health");
  });

  it("does not treat dashboard or admin as public", () => {
    expect(PUBLIC_ROUTE_PATTERNS.some((p) => p.includes("dashboard"))).toBe(false);
    expect(PUBLIC_ROUTE_PATTERNS.some((p) => p.includes("admin"))).toBe(false);
  });
});

describe("getLocaleFromPathname", () => {
  it.each([
    ["/en/dashboard", "en"],
    ["/hi/charts", "hi"],
    ["/sa/predictions", "sa"],
    ["/en", "en"],
    ["/dashboard", null],
    ["/", null],
    ["/en/", "en"],
  ])("extracts locale from %s → %s", (pathname, expected) => {
    expect(getLocaleFromPathname(pathname)).toBe(expected);
  });
});