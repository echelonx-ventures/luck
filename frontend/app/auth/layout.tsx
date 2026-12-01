'use client';

import { ThemeProvider } from 'next-themes';

// NOTE: AuthProvider is already provided by app/layout.tsx → providers.tsx.
// We don't wrap again here so that login state flows to the shared provider
// and persists after redirect to /dashboard.

export default function AuthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <ThemeProvider attribute="class" defaultTheme="dark" enableSystem={false}>
      <main className="flex flex-1 items-center justify-center bg-gradient-to-br from-background via-muted/20 to-background min-h-[calc(100vh-3.5rem)]">
        {children}
      </main>
    </ThemeProvider>
  );
}
