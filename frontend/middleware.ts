import createMiddleware from "next-intl/middleware";
import { locales, defaultLocale } from "./i18n/request";
import { isProtectedRoute, getLocaleFromPathname } from "./lib/routes";
import { NextResponse, NextRequest } from "next/server";

const intlMiddleware = createMiddleware({
  locales,
  defaultLocale,
  localePrefix: "always",
});

const TOKEN_COOKIE = "luck_token";

export default function middleware(request: NextRequest) {
  const pathname = request.nextUrl.pathname;

  // Check if locale is in path
  const pathnameHasLocale = locales.some(
    (locale) => pathname.startsWith(`/${locale}/`) || pathname === `/${locale}`
  );

  // If no locale prefix and not root, redirect to default locale
  if (!pathnameHasLocale && pathname !== "/") {
    return NextResponse.redirect(new URL(`/${defaultLocale}${pathname}`, request.url));
  }

  // If root, redirect to default locale
  if (pathname === "/") {
    return NextResponse.redirect(new URL(`/${defaultLocale}/`, request.url));
  }

  // ── Auth protection ──────────────────────────────────────────────
  // Protect locale-prefixed app routes. The token is read from the
  // httpOnly cookie (set by the login flow) OR the luck_token cookie.
  if (isProtectedRoute(pathname)) {
    const token =
      request.cookies.get(TOKEN_COOKIE)?.value ||
      request.cookies.get("luck_token")?.value;

    if (!token) {
      const locale = getLocaleFromPathname(pathname) || defaultLocale;
      const loginUrl = new URL(`/${locale}/auth/login`, request.url);
      loginUrl.searchParams.set("callbackUrl", pathname);
      return NextResponse.redirect(loginUrl);
    }
  }

  // Let next-intl middleware handle valid locales
  return intlMiddleware(request);
}

export const config = {
  matcher: [
    "/((?!_next|api|.*\\..*).*)",
  ],
};