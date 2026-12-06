"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { api } from "@/lib/api";
import Link from "next/link";
import { useTranslations } from "next-intl";
import {
  BarChart3,
  Calendar,
  Star,
  AlertTriangle,
  Sparkles,
  Clock,
  User,
  Moon,
} from "lucide-react";

interface BirthChart {
  id: string;
  name: string;
  birth_year: number;
  birth_month: number;
  birth_day: number;
  created_at: string;
}

export default function DashboardPage() {
  const t = useTranslations("common");
  const tNav = useTranslations("navigation");
  const tCharts = useTranslations("charts");
  const tAdmin = useTranslations("admin");
  const { user } = useAuth();
  const [charts, setCharts] = useState<BirthChart[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get("/charts")
      .then((r) => setCharts(r.data))
      .catch((e) =>
        setError(e.response?.data?.detail || "Failed to load charts")
      )
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-8">
      {/* Welcome header */}
      <div className="rounded-2xl bg-gradient-to-r from-brand-600 to-indigo-600 p-6 text-white">
        <h1 className="text-2xl font-bold">
          Welcome, {user?.name || "Guest"}
        </h1>
        <p className="text-brand-100 mt-1">
          {user?.role === "admin"
            ? "Administrator — full access to all features"
            : "Your personal Jyotish dashboard"}
        </p>
      </div>

      {/* Quick stats */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-border bg-card p-5">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-100 text-brand-600">
              <Star className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm text-muted-foreground">{tCharts("title")}</p>
              <p className="text-2xl font-bold">{loading ? "..." : charts.length}</p>
            </div>
          </div>
        </div>

        <Link
          href="/charts"
          className="rounded-xl border border-border bg-card p-5 hover:shadow-md transition-shadow"
        >
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-amber-100 text-amber-600">
              <BarChart3 className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm text-muted-foreground">View Charts</p>
              <p className="text-lg font-semibold text-amber-600">Browse →</p>
            </div>
          </div>
        </Link>

        <Link
          href="/charts/new"
          className="rounded-xl border border-border bg-card p-5 hover:shadow-md transition-shadow"
        >
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-100 text-emerald-600">
              <Calendar className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm text-muted-foreground">New Chart</p>
              <p className="text-lg font-semibold text-emerald-600">Create →</p>
            </div>
          </div>
        </Link>

        <Link
          href="/reports"
          className="rounded-xl border border-border bg-card p-5 hover:shadow-md transition-shadow"
        >
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-violet-100 text-violet-600">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm text-muted-foreground">Reports</p>
              <p className="text-lg font-semibold text-violet-600">Generate →</p>
            </div>
          </div>
        </Link>
      </div>

      {/* Recent charts */}
      <div className="rounded-xl border border-border bg-card">
        <div className="flex items-center justify-between border-b border-border p-5">
          <h2 className="text-lg font-semibold">{tCharts("title")}</h2>
          <Link
            href="/charts"
            className="text-sm text-brand-600 hover:underline"
          >
            View all
          </Link>
        </div>

        {error && (
          <div className="p-5">
            <div className="rounded-lg border border-destructive/50 bg-destructive/10 px-4 py-3 text-sm text-destructive">
              {error}
            </div>
          </div>
        )}

        {loading ? (
          <div className="flex items-center justify-center py-12">
            <Clock className="h-6 w-6 animate-spin text-muted-foreground" />
          </div>
        ) : charts.length === 0 ? (
          <div className="p-12 text-center">
            <Moon className="mx-auto mb-4 h-12 w-12 text-muted-foreground" />
            <h3 className="text-lg font-semibold mb-1">{tCharts("noCharts")}</h3>
            <p className="text-sm text-muted-foreground mb-4">
              Create your first birth chart to see predictions and analysis.
            </p>
            <Link
              href="/charts/new"
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
            >
              {tCharts("createFirstChart")}
            </Link>
          </div>
        ) : (
          <div className="divide-y divide-border">
            {charts.map((chart) => (
              <Link
                key={chart.id}
                href={`/charts/${chart.id}`}
                className="flex items-center justify-between p-5 hover:bg-accent/50 transition-colors"
              >
                <div className="flex items-center gap-3">
                  <Star className="h-4 w-4 text-amber-500" />
                  <div>
                    <p className="font-medium">{chart.name}</p>
                    <p className="text-sm text-muted-foreground">
                      {chart.birth_year}-{String(chart.birth_month).padStart(2, "0")}-
                      {String(chart.birth_day).padStart(2, "0")}
                    </p>
                  </div>
                </div>
                <p className="text-xs text-muted-foreground">
                  {new Date(chart.created_at).toLocaleDateString()}
                </p>
              </Link>
            ))}
          </div>
        )}
      </div>

      {/* Admin section */}
      {user?.role === "admin" && (
        <div className="rounded-xl border border-border bg-card">
          <div className="border-b border-border p-5">
            <h2 className="text-lg font-semibold">{tAdmin("tenants")}</h2>
          </div>
          <div className="grid grid-cols-1 gap-3 p-5 sm:grid-cols-2 lg:grid-cols-3">
            <Link
              href="/admin/users"
              className="flex items-center gap-3 rounded-lg border border-border p-4 hover:shadow-md transition-shadow"
            >
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-blue-100 text-blue-600">
                <User className="h-5 w-5" />
              </div>
              <span className="font-medium">Manage Users</span>
            </Link>

            <Link
              href="/admin/roles"
              className="flex items-center gap-3 rounded-lg border border-border p-4 hover:shadow-md transition-shadow"
            >
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-orange-100 text-orange-600">
                <AlertTriangle className="h-5 w-5" />
              </div>
              <span className="font-medium">Roles & Permissions</span>
            </Link>

            <Link
              href="/admin/settings"
              className="flex items-center gap-3 rounded-lg border border-border p-4 hover:shadow-md transition-shadow"
            >
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-gray-100 text-gray-600">
                <BarChart3 className="h-5 w-5" />
              </div>
              <span className="font-medium">Settings</span>
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}