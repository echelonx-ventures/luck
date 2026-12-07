import createMiddleware from "next-intl/middleware";
import { locales, defaultLocale } from "./i18n/request";
import { NextResponse, NextRequest } from "next/server";

const intlMiddleware = createMiddleware({
  locales,
  defaultLocale,
  localePrefix: "always",
});

export default function middleware(request: NextRequest) {
  console.log("[MIDDLEWARE] Request:", request.url, request.nextUrl.pathname);
  const response = intlMiddleware(request);
  console.log("[MIDDLEWARE] Response:", response.headers.get("location") || "no redirect");
  return response;
}

export const config = {
  matcher: [
    // Match all paths except static files, api routes, and next internals
    "/((?!_next|api|.*\\..*).*)",
  ],
};