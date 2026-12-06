"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Loader2, Star, Plus } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

interface BirthChart {
  id: string;
  name: string;
  birth_year: number;
  birth_month: number;
  birth_day: number;
  created_at: string;
}

export default function ChartsPage() {
  const t = useTranslations("charts");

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

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <Loader2 className="w-6 h-6 animate-spin" />
      </div>
    );
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">{t("title")}</h1>
        <Link
          href="/charts/new"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90"
        >
          <Plus className="w-4 h-4" /> {t("createNew")}
        </Link>
      </div>

      {error && (
        <div className="rounded-xl border p-4 mb-4 text-sm text-red-600">
          {error}
        </div>
      )}

      {charts.length === 0 ? (
        <div className="rounded-xl border p-12 text-center">
          <Star className="w-12 h-12 mx-auto mb-4 text-muted-foreground" />
          <h3 className="text-lg font-semibold mb-1">{t("noCharts")}</h3>
          <p className="text-sm text-muted-foreground mb-4">
            {t("createFirstChart")}
          </p>
          <Link
            href="/charts/new"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-primary text-primary-foreground text-sm font-medium"
          >
            {t("createNew")}
          </Link>
        </div>
      ) : (
        <div className="grid gap-3">
          {charts.map((chart) => (
            <Link
              key={chart.id}
              href={`/charts/${chart.id}`}
              className="block rounded-xl border p-4 hover:shadow-md transition-shadow"
            >
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="font-semibold">{chart.name}</h3>
                  <p className="text-sm text-muted-foreground">
                    {chart.birth_year}-{String(chart.birth_month).padStart(2, "0")}-
                    {String(chart.birth_day).padStart(2, "0")}
                  </p>
                </div>
                <p className="text-xs text-muted-foreground">
                  {new Date(chart.created_at).toLocaleDateString()}
                </p>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}