"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { isAuthenticated, getAuthHeaders } from "@/lib/auth";
import { Loader2, CreditCard, Calendar, AlertTriangle, CheckCircle, XCircle, ArrowRight, Download, RefreshCw, Settings, DollarSign, Receipt, TrendingUp, Shield } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

interface BillingPlan {
  id: number;
  name: string;
  description: string | null;
  amount: number;
  currency: string;
  interval: "month" | "year";
  interval_count: number;
  features: Record<string, any>;
  is_active: boolean;
  is_public: boolean;
  stripe_product_id: string;
  stripe_price_id: string;
}

interface Subscription {
  id: number;
  plan_id: number;
  status: string;
  current_period_start: string | null;
  current_period_end: string | null;
  trial_start: string | null;
  trial_end: string | null;
  cancel_at_period_end: boolean;
  cancellation_reason: string | null;
  plan: BillingPlan;
  is_active: boolean;
  is_trialing: boolean;
  is_past_due: boolean;
  days_until_renewal: number | null;
}

interface Invoice {
  id: number;
  number: string;
  status: string;
  subtotal: number;
  tax: number;
  total: number;
  currency: string;
  period_start: string;
  period_end: string;
  invoice_date: string;
  due_date: string | null;
  paid_at: string | null;
  hosted_invoice_url: string | null;
  pdf_url: string | null;
}

interface UsageSummary {
  metric_name: string;
  total_quantity: number;
  period_start: string;
  period_end: string;
}

const PLAN_FEATURES = {
  charts_per_month: "Charts per month",
  predictions_per_month: "Predictions per month",
  reports_per_month: "PDF reports per month",
  ai_chat_messages: "AI chat messages per month",
  matching_per_month: "Kundali matches per month",
  astrologer_bookings: "Astrologer bookings per month",
  api_calls_per_month: "API calls per month",
  white_label_reports: "White-label reports",
  priority_support: "Priority support",
  custom_integrations: "Custom integrations",
};

export default function BillingPage() {
  const t = useTranslations("billing");
  const tCommon = useTranslations("common");
  const router = useRouter();

  if (typeof window !== "undefined" && !isAuthenticated()) {
    window.location.href = `/${window.location.pathname.split("/")[1] || "en"}/auth/login`;
    return null;
  }

  const [plans, setPlans] = useState<BillingPlan[]>([]);
  const [subscription, setSubscription] = useState<Subscription | null>(null);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [usage, setUsage] = useState<UsageSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [subscriptionLoading, setSubscriptionLoading] = useState(false);
  const [invoicesLoading, setInvoicesLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [checkoutLoading, setCheckoutLoading] = useState<string | null>(null);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    setLoading(true);
    try {
      await Promise.all([
        loadPlans(),
        loadSubscription(),
        loadInvoices(),
        loadUsage(),
      ]);
    } catch (err) {
      console.error("Failed to load billing data:", err);
    } finally {
      setLoading(false);
    }
  };

  const loadPlans = async () => {
    try {
      const response = await api.get("/billing/plans", { headers: getAuthHeaders() });
      setPlans(response.data.plans || []);
    } catch (err) {
      console.error("Failed to load plans:", err);
    }
  };

  const loadSubscription = async () => {
    setSubscriptionLoading(true);
    try {
      const response = await api.get("/billing/subscription", { headers: getAuthHeaders() });
      setSubscription(response.data);
    } catch (err: any) {
      if (err.response?.status !== 404) {
        console.error("Failed to load subscription:", err);
      }
      setSubscription(null);
    } finally {
      setSubscriptionLoading(false);
    }
  };

  const loadInvoices = async () => {
    setInvoicesLoading(true);
    try {
      const response = await api.get("/billing/invoices", { headers: getAuthHeaders() });
      setInvoices(response.data || []);
    } catch (err) {
      console.error("Failed to load invoices:", err);
    } finally {
      setInvoicesLoading(false);
    }
  };

  const loadUsage = async () => {
    try {
      const response = await api.get("/billing/usage", { headers: getAuthHeaders() });
      setUsage(response.data || []);
    } catch (err) {
      console.error("Failed to load usage:", err);
    }
  };

  const handleSubscribe = async (planId: number) => {
    setCheckoutLoading(String(planId));
    setError(null);
    try {
      const response = await api.post("/billing/subscription/checkout", {
        plan_id: planId,
        success_url: `${window.location.origin}/billing?success=true`,
        cancel_url: `${window.location.origin}/billing?canceled=true`,
      }, { headers: getAuthHeaders() });

      window.location.href = response.data.url;
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to create checkout session");
    } finally {
      setCheckoutLoading(null);
    }
  };

  const handleChangePlan = async (planId: number) => {
    setCheckoutLoading(String(planId));
    setError(null);
    try {
      await api.post(`/billing/subscription/change-plan?plan_id=${planId}`, {}, { headers: getAuthHeaders() });
      setSuccess(t("subscriptionActive"));
      await loadSubscription();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to change plan");
    } finally {
      setCheckoutLoading(null);
    }
  };

  const handleCancelSubscription = async (cancelAtPeriodEnd: boolean) => {
    if (!window.confirm(cancelAtPeriodEnd
      ? "Cancel at end of billing period? You'll keep access until then."
      : "Cancel immediately? This cannot be undone.")) {
      return;
    }

    setSubscriptionLoading(true);
    setError(null);
    try {
      await api.post("/billing/subscription/cancel", {
        cancel_at_period_end: cancelAtPeriodEnd,
      }, { headers: getAuthHeaders() });
      setSuccess(cancelAtPeriodEnd
        ? "Subscription will be cancelled at the end of the billing period"
        : "Subscription cancelled immediately");
      await loadSubscription();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to cancel subscription");
    } finally {
      setSubscriptionLoading(false);
    }
  };

  const handlePauseSubscription = async () => {
    if (!window.confirm("Pause your subscription? You won't be charged while paused.")) return;

    setSubscriptionLoading(true);
    setError(null);
    try {
      await api.post("/billing/subscription/pause", {
        pause_behavior: "void",
      }, { headers: getAuthHeaders() });
      setSuccess("Subscription paused");
      await loadSubscription();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to pause subscription");
    } finally {
      setSubscriptionLoading(false);
    }
  };

  const handleResumeSubscription = async () => {
    setSubscriptionLoading(true);
    setError(null);
    try {
      await api.post("/billing/subscription/resume", {}, { headers: getAuthHeaders() });
      setSuccess(t("subscriptionActive"));
      await loadSubscription();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to resume subscription");
    } finally {
      setSubscriptionLoading(false);
    }
  };

  const handleOpenPortal = async () => {
    try {
      const response = await api.post("/billing/subscription/portal", {
        return_url: `${window.location.origin}/billing`,
      }, { headers: getAuthHeaders() });
      window.location.href = response.data.url;
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to open billing portal");
    }
  };

  const downloadInvoicePdf = async (invoiceId: number) => {
    try {
      const response = await api.get(`/billing/invoices/${invoiceId}/pdf`, {
        headers: getAuthHeaders(),
        responseType: "blob",
      });

      const blob = new Blob([response.data], { type: "application/pdf" });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `invoice-${invoiceId}.pdf`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError("Failed to download PDF");
    }
  };

  const formatPrice = (amount: number, currency: string, interval: string, intervalCount: number) => {
    const formatted = new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: currency.toUpperCase(),
      minimumFractionDigits: 0,
      maximumFractionDigits: 0,
    }).format(amount / 100);

    if (interval === "year") {
      return `${formatted} / year`;
    }
    return intervalCount > 1 ? `${formatted} / ${intervalCount} months` : `${formatted} / month`;
  };

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return "—";
    return new Date(dateStr).toLocaleDateString("en-US", {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  };

  const getStatusBadge = (status: string) => {
    const styles: Record<string, string> = {
      active: "bg-green-100 text-green-700",
      trialing: "bg-blue-100 text-blue-700",
      past_due: "bg-amber-100 text-amber-700",
      paused: "bg-gray-100 text-gray-700",
      cancelled: "bg-red-100 text-red-700",
      incomplete: "bg-gray-100 text-gray-700",
    };
    return styles[status] || "bg-gray-100 text-gray-700";
  };

  const getInvoiceStatusBadge = (status: string) => {
    const styles: Record<string, string> = {
      paid: "bg-green-100 text-green-700",
      open: "bg-blue-100 text-blue-700",
      draft: "bg-gray-100 text-gray-700",
      void: "bg-red-100 text-red-700",
      uncollectible: "bg-red-100 text-red-700",
    };
    return styles[status] || "bg-gray-100 text-gray-700";
  };

  const currentPlan = subscription?.plan;

  if (loading) {
    return (
      <div className="max-w-7xl mx-auto px-4 py-8">
        <div className="flex items-center justify-center py-20">
          <Loader2 className="w-8 h-8 animate-spin" />
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 py-8 space-y-8">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold">{t("title")}</h1>
          <p className="text-muted-foreground mt-1">
            {t("manageSubscription")}
          </p>
        </div>
        {subscription && (
          <button
            onClick={handleOpenPortal}
            className="inline-flex items-center gap-2 px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium hover:bg-gray-50 transition-colors"
          >
            <Settings className="w-4 h-4" />
            {t("billingPortal")}
          </button>
        )}
      </div>

      {error && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-lg text-red-700 flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError(null)} className="text-red-500 hover:text-red-700">
            <XCircle className="w-5 h-5" />
          </button>
        </div>
      )}

      {success && (
        <div className="p-4 bg-green-50 border border-green-200 rounded-lg text-green-700 flex items-center justify-between">
          <span>{success}</span>
          <button onClick={() => setSuccess(null)} className="text-green-500 hover:text-green-700">
            <XCircle className="w-5 h-5" />
          </button>
        </div>
      )}

      {/* Current Subscription */}
      <section className="rounded-xl border bg-card">
        <div className="p-6 border-b border-border">
          <h2 className="text-xl font-semibold flex items-center gap-2">
            <CreditCard className="w-5 h-5" />
            {t("currentPlan")}
          </h2>
        </div>

        {subscriptionLoading ? (
          <div className="p-6 flex items-center justify-center">
            <Loader2 className="w-6 h-6 animate-spin" />
          </div>
        ) : subscription ? (
          <div className="p-6">
            <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
              {/* Plan Info */}
              <div className="lg:col-span-2 space-y-4">
                <div className="flex items-start justify-between gap-4 p-4 rounded-xl border bg-muted/30">
                  <div>
                    <div className="flex items-center gap-2 mb-1">
                      <h3 className="text-lg font-semibold">{currentPlan?.name}</h3>
                      <span className={`px-2 py-0.5 text-xs rounded-full ${getStatusBadge(subscription.status)}`}>
                        {subscription.status.charAt(0).toUpperCase() + subscription.status.slice(1).replace("_", " ")}
                      </span>
                    </div>
                    <p className="text-muted-foreground">{currentPlan?.description}</p>
                    <p className="text-2xl font-bold text-brand-600 mt-2">
                      {formatPrice(currentPlan?.amount || 0, currentPlan?.currency || "usd", currentPlan?.interval || "month", currentPlan?.interval_count || 1)}
                    </p>
                  </div>
                  {subscription.is_active && !subscription.cancel_at_period_end && (
                    <button
                      onClick={() => handleChangePlan(currentPlan?.id || 0)}
                      disabled={checkoutLoading === String(currentPlan?.id)}
                      className="px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium hover:bg-gray-50 transition-colors disabled:opacity-50 whitespace-nowrap"
                    >
                      {t("changePlan")}
                    </button>
                  )}
                </div>

                {/* Billing Details */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div className="p-4 rounded-lg border bg-muted/30">
                    <p className="text-sm text-muted-foreground">{t("billingPeriod")}</p>
                    <p className="font-medium">
                      {formatDate(subscription.current_period_start)} – {formatDate(subscription.current_period_end)}
                    </p>
                  </div>
                  <div className="p-4 rounded-lg border bg-muted/30">
                    <p className="text-sm text-muted-foreground">
                      {subscription.cancel_at_period_end ? t("cancelsOn") : t("nextRenewal")}
                    </p>
                    <p className="font-medium">
                      {formatDate(subscription.current_period_end)}
                      {subscription.days_until_renewal !== null && (
                        <span className="ml-2 text-sm text-muted-foreground">
                          ({subscription.days_until_renewal} days)
                        </span>
                      )}
                    </p>
                  </div>
                  {subscription.trial_end && (
                    <div className="p-4 rounded-lg border bg-amber-50">
                      <p className="text-sm text-amber-700">Trial ends: {formatDate(subscription.trial_end)}</p>
                    </div>
                  )}
                  {subscription.cancellation_reason && (
                    <div className="p-4 rounded-lg border bg-red-50">
                      <p className="text-sm text-red-700">Cancellation reason: {subscription.cancellation_reason}</p>
                    </div>
                  )}
                </div>

                {/* Actions */}
                <div className="flex flex-wrap gap-3 pt-4 border-t border-border">
                  {subscription.cancel_at_period_end && (
                    <button
                      onClick={() => handleResumeSubscription()}
                      disabled={subscriptionLoading}
                      className="px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50"
                    >
                      {t("resume")}
                    </button>
                  )}

                  {subscription.status === "active" && !subscription.cancel_at_period_end && (
                    <>
                      <button
                        onClick={() => handleCancelSubscription(true)}
                        disabled={subscriptionLoading}
                        className="px-4 py-2 border border-gray-300 rounded-lg text-gray-700 hover:bg-gray-50 disabled:opacity-50"
                      >
                        {t("cancelAtPeriodEnd")}
                      </button>
                      <button
                        onClick={() => handleCancelSubscription(false)}
                        disabled={subscriptionLoading}
                        className="px-4 py-2 border border-red-300 rounded-lg text-red-700 hover:bg-red-50 disabled:opacity-50"
                      >
                        {t("cancel")}
                      </button>
                      <button
                        onClick={handlePauseSubscription}
                        disabled={subscriptionLoading}
                        className="px-4 py-2 border border-gray-300 rounded-lg text-gray-700 hover:bg-gray-50 disabled:opacity-50"
                      >
                        Pause Subscription
                      </button>
                    </>
                  )}
                </div>
              </div>

              {/* Features */}
              <div className="lg:col-span-2">
                <h4 className="font-semibold mb-4">{t("features")}</h4>
                <div className="space-y-2">
                  {Object.entries(PLAN_FEATURES).map(([key, label]) => {
                    const value = currentPlan?.features?.[key];
                    const isEnabled = value === true || (typeof value === "number" && value > 0);
                    const displayValue = typeof value === "number" ? value.toLocaleString() : (isEnabled ? tCommon("yes") : tCommon("no"));
                    return (
                      <div key={key} className="flex items-center justify-between p-3 rounded-lg border bg-muted/30">
                        <div className="flex items-center gap-3">
                          <span className={`w-5 h-5 rounded-full flex items-center justify-center ${isEnabled ? "bg-green-100 text-green-600" : "bg-gray-100 text-gray-400"}`}>
                            {isEnabled ? <CheckCircle className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
                          </span>
                          <span className="text-sm">{label}</span>
                        </div>
                        <span className="text-sm font-medium text-muted-foreground">{displayValue}</span>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="p-12 text-center">
            <CreditCard className="w-16 h-16 mx-auto mb-4 text-muted-foreground/30" />
            <h3 className="text-lg font-semibold mb-2">{t("noInvoices")}</h3>
            <p className="text-muted-foreground mb-6 max-w-md mx-auto">
              You're currently on the free tier. Upgrade to unlock more features and higher limits.
            </p>
            <Link
              href="#plans"
              className="inline-flex items-center gap-2 px-6 py-3 rounded-lg bg-brand-600 text-white font-medium hover:bg-brand-700 transition-colors"
            >
              <ArrowRight className="w-4 h-4" />
              {t("upgrade")}
            </Link>
          </div>
        )}
      </section>

      {/* Available Plans */}
      <section id="plans" className="rounded-xl border bg-card">
        <div className="p-6 border-b border-border">
          <h2 className="text-xl font-semibold flex items-center gap-2">
            <DollarSign className="w-5 h-5" />
            {t("plan")}
          </h2>
        </div>
        <div className="p-6">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {plans.filter(p => p.is_public && p.is_active).map((plan) => {
              const isCurrent = subscription?.plan_id === plan.id;
              return (
                <div
                  key={plan.id}
                  className={`relative rounded-xl border p-6 transition-all ${
                    isCurrent
                      ? "border-brand-500 bg-brand-50 shadow-lg"
                      : "hover:shadow-md"
                  }`}
                >
                  {isCurrent && (
                    <div className="absolute -top-3 -right-3 px-2 py-0.5 bg-brand-600 text-white text-xs rounded-full font-medium">
                      Current Plan
                    </div>
                  )}

                  <div className="text-center mb-4">
                    <h3 className="text-lg font-semibold">{plan.name}</h3>
                    <p className="text-sm text-muted-foreground mt-1">{plan.description}</p>
                  </div>

                  <div className="text-center mb-6">
                    <span className="text-4xl font-bold text-gray-900">
                      {formatPrice(plan.amount, plan.currency, plan.interval, plan.interval_count)}
                    </span>
                  </div>

                  <ul className="space-y-3 mb-6">
                    {Object.entries(PLAN_FEATURES).map(([key, label]) => {
                      const value = plan.features?.[key];
                      const isEnabled = value === true || (typeof value === "number" && value > 0);
                      const displayValue = typeof value === "number" ? value.toLocaleString() : (isEnabled ? "✓" : "✗");
                      return (
                        <li key={key} className="flex items-center gap-2 text-sm">
                          <span className={`w-4 h-4 rounded-full flex items-center justify-center ${isEnabled ? "bg-green-100 text-green-600" : "bg-gray-100 text-gray-400"}`}>
                            {isEnabled ? <CheckCircle className="w-2.5 h-2.5" /> : <XCircle className="w-2.5 h-2.5" />}
                          </span>
                          <span>{label}</span>
                          {typeof value === "number" && value > 0 && (
                            <span className="ml-auto text-muted-foreground">{value.toLocaleString()}</span>
                          )}
                        </li>
                      );
                    })}
                  </ul>

                  <button
                    onClick={() => isCurrent ? handleChangePlan(plan.id) : handleSubscribe(plan.id)}
                    disabled={checkoutLoading === String(plan.id) || (isCurrent && subscription?.cancel_at_period_end)}
                    className={`w-full py-3 rounded-lg font-medium transition-colors ${
                      isCurrent
                        ? "bg-gray-100 text-gray-700 border border-gray-300"
                        : "bg-brand-600 text-white hover:bg-brand-700"
                    } disabled:opacity-50 disabled:cursor-not-allowed`}
                  >
                    {checkoutLoading === String(plan.id) ? (
                      <span className="flex items-center justify-center gap-2">
                        <Loader2 className="w-4 h-4 animate-spin" />
                        Processing...
                      </span>
                    ) : isCurrent ? (
                      subscription?.cancel_at_period_end
                        ? "Resuming..."
                        : t("currentPlan")
                    ) : (
                      t("subscribe")
                    )}
                  </button>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Invoices */}
      <section className="rounded-xl border bg-card">
        <div className="p-6 border-b border-border">
          <h2 className="text-xl font-semibold flex items-center gap-2">
            <Receipt className="w-5 h-5" />
            {t("invoices")}
          </h2>
        </div>
        <div className="p-6">
          {invoicesLoading ? (
            <div className="flex justify-center py-8">
              <Loader2 className="w-6 h-6 animate-spin" />
            </div>
          ) : invoices.length === 0 ? (
            <div className="text-center py-8 text-muted-foreground">
              <Receipt className="w-12 h-12 mx-auto mb-2 opacity-30" />
              <p>{t("noInvoices")}</p>
              <p className="text-sm mt-1">Invoices will appear here after your first payment</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b bg-muted/50">
                    <th className="text-left p-4">{t("invoiceNumber")}</th>
                    <th className="text-left p-4">{t("date")}</th>
                    <th className="text-right p-4">{t("amount")}</th>
                    <th className="text-center p-4">{t("status")}</th>
                    <th className="text-right p-4">{t("actions")}</th>
                  </tr>
                </thead>
                <tbody>
                  {invoices.map((invoice) => (
                    <tr key={invoice.id} className="border-b hover:bg-muted/30">
                      <td className="p-4">
                        <p className="font-medium">#{invoice.number}</p>
                        <p className="text-sm text-muted-foreground">{formatDate(invoice.invoice_date)}</p>
                      </td>
                      <td className="p-4">
                        {formatDate(invoice.period_start)} – {formatDate(invoice.period_end)}
                      </td>
                      <td className="p-4 text-right font-medium">
                        {new Intl.NumberFormat("en-US", {
                          style: "currency",
                          currency: invoice.currency.toUpperCase(),
                        }).format(invoice.total / 100)}
                      </td>
                      <td className="p-4 text-center">
                        <span className={`px-2 py-1 rounded-full text-xs font-medium ${getInvoiceStatusBadge(invoice.status)}`}>
                          {invoice.status.charAt(0).toUpperCase() + invoice.status.slice(1)}
                        </span>
                      </td>
                      <td className="p-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          {invoice.pdf_url && (
                            <button
                              onClick={() => downloadInvoicePdf(invoice.id)}
                              className="p-2 rounded-lg hover:bg-accent text-muted-foreground transition-colors"
                              title="Download PDF"
                            >
                              <Download className="w-4 h-4" />
                            </button>
                          )}
                          {invoice.hosted_invoice_url && (
                            <a
                              href={invoice.hosted_invoice_url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="p-2 rounded-lg hover:bg-accent text-muted-foreground transition-colors"
                              title="View in Stripe"
                            >
                              <ArrowRight className="w-4 h-4" />
                            </a>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>

      {/* Usage */}
      <section className="rounded-xl border bg-card">
        <div className="p-6 border-b border-border">
          <h2 className="text-xl font-semibold flex items-center gap-2">
            <TrendingUp className="w-5 h-5" />
            {t("usage")}
          </h2>
        </div>
        <div className="p-6">
          {usage.length === 0 ? (
            <div className="text-center py-8 text-muted-foreground">
              <TrendingUp className="w-12 h-12 mx-auto mb-2 opacity-30" />
              <p>No usage data available</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {usage.map((item) => (
                <div key={item.metric_name} className="p-4 rounded-lg border bg-muted/30">
                  <p className="text-sm text-muted-foreground mb-1">
                    {item.metric_name.replace(/_/g, " ").replace(/\b\w/g, l => l.toUpperCase())}
                  </p>
                  <p className="text-3xl font-bold text-brand-600">{item.total_quantity.toLocaleString()}</p>
                  <p className="text-xs text-muted-foreground mt-1">
                    {formatDate(item.period_start)} – {formatDate(item.period_end)}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}