'use client';

import { NextIntlClientProvider } from 'next-intl';
import { Providers } from '@/components/providers';
import { Locale } from '@/i18n/request';

interface LocaleProvidersProps {
  children: React.ReactNode;
  locale: Locale;
}

export function LocaleProviders({ children, locale }: LocaleProvidersProps) {
  return (
    <NextIntlClientProvider locale={locale}>
      <Providers>
        {children}
      </Providers>
    </NextIntlClientProvider>
  );
}
