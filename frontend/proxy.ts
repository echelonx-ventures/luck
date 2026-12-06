import createMiddleware from "next-intl/middleware";
import { locales, defaultLocale } from "./i18n/request";
import { NextRequest, NextResponse } from "next/server";

const intlMiddleware = createMiddleware({
  locales,
  defaultLocale,
  localePrefix: "always",
});

export function proxy(request: NextRequest) {
  return intlMiddleware(request);
}

export const config = {
  matcher: [
    // Match all paths except static files, api routes, and next internals
    "/((?!_next|api|.*\\..*).*)",
  ],
};