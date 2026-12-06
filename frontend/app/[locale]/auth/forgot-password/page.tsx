'use client';

import { useState } from 'react';
import Link from 'next/link';
import { Mail, Loader2, ArrowLeft } from 'lucide-react';
import { api } from '@/lib/api';
import { useTranslations } from 'next-intl';

export default function ForgotPasswordPage() {
  const t = useTranslations("auth.forgotPassword");
  const tCommon = useTranslations("common");
  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState('');
  const [resetToken, setResetToken] = useState('');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.post('/auth/forgot-password', { email });
      // The backend returns the reset_token for the frontend to construct
      // the reset link (in production this would be emailed).
      setResetToken(res.data.reset_token || '');
      setSent(true);
    } catch (err: any) {
      setError(err.response?.data?.detail || t("somethingWrong"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="w-full max-w-md">
      <div className="rounded-xl border border-border bg-card p-8 shadow-xl">
        <div className="mb-8 text-center">
          <div className="mb-2 text-3xl">🔑</div>
          <h1 className="text-2xl font-bold text-brand-600">{t("resetPassword")}</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {t("enterEmailForReset")}
          </p>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-destructive/50 bg-destructive/10 px-4 py-3 text-sm text-destructive">
            {error}
          </div>
        )}

        {sent ? (
          <div className="space-y-4">
            <div className="rounded-lg border border-border bg-muted/30 px-4 py-6 text-center">
              <Mail className="mx-auto mb-3 h-8 w-8 text-brand-600" />
              <p className="text-sm text-muted-foreground mb-2">
                {t("resetLinkSent")} <strong>{email}</strong>
              </p>
              {resetToken && (
                <div className="mt-4 rounded-lg bg-muted p-3 text-left">
                  <p className="text-xs text-muted-foreground mb-1">{t("resetLinkDevMode")}</p>
                  <Link
                    href={`/auth/reset-password/${resetToken}`}
                    className="text-sm text-brand-600 hover:underline break-all"
                  >
                    /auth/reset-password/{resetToken}
                  </Link>
                </div>
              )}
            </div>
            <Link
              href="/auth/login"
              className="flex items-center justify-center gap-2 text-sm text-brand-600 hover:underline"
            >
              <ArrowLeft className="h-4 w-4" />
              {t("backToLogin")}
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label htmlFor="email" className="mb-1.5 block text-sm font-medium text-foreground">
                {t("email")}
              </label>
              <div className="relative">
                <Mail className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <input
                  id="email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  autoComplete="email"
                  className="w-full rounded-lg border border-border bg-background py-2.5 pl-10 pr-3 text-sm text-foreground placeholder:text-muted-foreground/50 focus:border-brand-600 focus:outline-none focus:ring-1 focus:ring-brand-600"
                  placeholder="you@example.com"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-brand-700 disabled:opacity-50"
            >
              {loading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                t("sendResetLink")
              )}
            </button>

            <Link
              href="/auth/login"
              className="flex items-center justify-center gap-2 text-sm text-muted-foreground hover:text-brand-600"
            >
              <ArrowLeft className="h-4 w-4" />
              {t("backToLogin")}
            </Link>
          </form>
        )}
      </div>
    </div>
  );
}