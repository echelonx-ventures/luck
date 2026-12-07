import { notFound } from "next/navigation";
import { locales, defaultLocale, rtlLocales, type Locale } from "@/i18n/request";
import { NextIntlClientProvider } from "next-intl";

export const dynamic = "force-dynamic";

interface Props {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
}

export async function generateStaticParams() {
  return locales.map((locale) => ({ locale }));
}

export default async function LocaleLayout({ children, params }: Props) {
  const { locale } = await params;

  if (!locales.includes(locale as Locale)) {
    notFound();
  }

  const isRtl = rtlLocales.includes(locale as Locale);

  return (
    <html lang={locale} dir={isRtl ? "rtl" : "ltr"} suppressHydrationWarning>
      <head>
        <link
          rel="alternate"
          hrefLang="x-default"
          href={`/${defaultLocale}`}
        />
        {locales.map((l) => (
          <link
            key={l}
            rel="alternate"
            hrefLang={l}
            href={`/${l}`}
          />
        ))}
      </head>
      <body className={`min-h-screen bg-gray-50 text-gray-900 ${isRtl ? "rtl" : ""}`}>
        <NextIntlClientProvider locale={locale}>{children}</NextIntlClientProvider>
      </body>
    </html>
  );
}