import { locales } from "@/i18n/request";

/**
 * Route classification for middleware auth protection.
 *
 * Public routes are reachable without a token.
 * Everything else under a locale prefix is protected.
 */
export const PUBLIC_ROUTE_PATTERNS = [
  "/",                          // root → redirect to default locale
  "/auth",                      // all auth pages (login, register, forgot, reset)
  "/health",                    // health probes
] as const;

/**
 * Extract the locale from a pathname like "/en/dashboard".
 * Returns null if no locale prefix is present.
 */
export function getLocaleFromPathname(pathname: string): string | null {
  const parts = pathname.split("/");
  // parts[0] is "" (leading /), parts[1] is the first segment
  if (parts.length < 2) return null;
  const candidate = parts[1];
  return locales.includes(candidate as typeof locales[number]) ? candidate : null;
}

/**
 * Determine whether a pathname requires authentication.
 *
 * Rules:
 * - Root "/" is public (middleware redirects it to default locale).
 * - Paths starting with "/{locale}/auth/" are public.
 * - Paths starting with "/{locale}/health" are public.
 * - All other locale-prefixed paths are protected.
 * - Paths without a locale prefix are handled by the locale redirect
 *   (not auth-protected here; middleware redirects them first).
 */
export function isProtectedRoute(pathname: string): boolean {
  // No locale prefix → will be redirected by the locale middleware, not auth-checked
  if (!getLocaleFromPathname(pathname)) return false;

  const withoutLocale = pathname.replace(/^\/[^/]+/, ""); // strip "/en" etc.

  // Locale root ("/en" → "") is public (marketing/dashboard landing handled by layout)
  if (withoutLocale === "" || withoutLocale === "/") return false;

  // Public: auth pages, health
  if (PUBLIC_ROUTE_PATTERNS.some((p) => p !== "/" && withoutLocale.startsWith(p))) {
    return false;
  }

  return true;
}