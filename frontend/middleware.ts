import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";
import createMiddleware from "next-intl/middleware";
import { locales, defaultLocale } from "./i18n";

// Public paths that don't require authentication
const publicPaths = [
  "/auth/login",
  "/auth/register",
  "/auth/forgot-password",
  "/auth/reset-password",
  "/api/auth", // API auth endpoints handled by backend
];

// Paths that require admin role
const adminPaths = [
  "/admin",
];

// Create the next-intl middleware
const intlMiddleware = createMiddleware({
  locales,
  defaultLocale,
  localePrefix: "always",
});

export default function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Check if path is public (no auth required)
  const isPublicPath = publicPaths.some(path =>
    pathname === path || pathname.startsWith(path + "/")
  );

  // Check if path requires admin
  const isAdminPath = adminPaths.some(path =>
    pathname === path || pathname.startsWith(path + "/")
  );

  // Get token from cookies
  const token = request.cookies.get("access_token")?.value;

  // If accessing protected route without token, redirect to login
  if (!isPublicPath && !token) {
    const loginUrl = new URL(`/${defaultLocale}/auth/login`, request.url);
    loginUrl.searchParams.set("redirect", pathname);
    return NextResponse.redirect(loginUrl);
  }

  // If accessing admin route, check for admin role (optional - can be enhanced with JWT decode)
  if (isAdminPath && token) {
    // Note: Full role validation should be done on the backend
    // Frontend middleware can only check for token presence
    // Backend will enforce RBAC
  }

  // Run next-intl middleware for locale handling
  return intlMiddleware(request);
}

export const config = {
  matcher: [
    // Match all paths except static files, api routes, and next internals
    "/((?!_next|api|.*\\..*).*)",
  ],
};