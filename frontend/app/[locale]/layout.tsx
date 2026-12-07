import { notFound } from "next/navigation";
import { locales, defaultLocale, rtlLocales, type Locale } from "@/i18n/request";
import { LocaleProviders } from "@/components/locale-providers";

export const dynamic = "force-dynamic";

interface Props {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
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
        <LocaleProviders locale={locale as Locale}>
          {children}
        </LocaleProviders>
      </body>
    </html>
  );
}
