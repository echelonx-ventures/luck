import type { Metadata } from 'next';
import './globals.css';
import { Providers } from '@/components/providers';
import Navbar from '@/components/navbar';

export const metadata: Metadata = {
  title: 'Luck — Jyotish Platform',
  description: 'AI-powered Vedic astrology platform',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen bg-gray-50 text-gray-900">
        <Providers>
          <Navbar />
          {children}
        </Providers>
      </body>
    </html>
  );
}
