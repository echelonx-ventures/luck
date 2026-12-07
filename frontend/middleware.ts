import createMiddleware from "next-intl/middleware";
import { locales, defaultLocale } from "./i18n/request";
import { NextResponse, NextRequest } from "next/server";

const intlMiddleware = createMiddleware({
  locales,
  defaultLocale,
  localePrefix: "always",
});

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
  
  // Let next-intl middleware handle valid locales
  return intlMiddleware(request);
}

export const config = {
  matcher: [
    "/((?!_next|api|.*\\..*).*)",
  ],
};
