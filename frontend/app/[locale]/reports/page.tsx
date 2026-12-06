"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Loader2, FileText } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

interface Report {
  id: number;
  title: string;
  type: string;
  created_at: string;
  status: string;
}

export default function ReportsPage() {
  const t = useTranslations("reports");
  const tCommon = useTranslations("common");
  const [reports, setReports] = useState<Report[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get("/reports")
      .then((r) => setReports(r.data))
      .catch(() => {
        // Reports endpoint may not exist yet — show empty state
        setReports([]);
      })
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
    <div className="max-w-7xl mx-auto px-4 py-8">
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">{t("title")}</h1>
      </div>

      {error && (
        <div className="rounded-xl border p-4 mb-4 text-sm text-red-600">
          {error}
        </div>
      )}

      {reports.length === 0 ? (
        <div className="rounded-xl border p-12 text-center">
          <FileText className="w-12 h-12 mx-auto mb-4 text-muted-foreground" />
          <h3 className="text-lg font-semibold mb-1">{t("noReports")}</h3>
          <p className="text-sm text-muted-foreground mb-4">
            {t("generateFirstReport")}
          </p>
          <Link
            href="/charts"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90"
          >
            {tCommon("viewCharts")}
          </Link>
        </div>
      ) : (
        <div className="grid gap-3">
          {reports.map((report) => (
            <div key={report.id} className="rounded-xl border p-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="font-semibold">{report.title}</h3>
                  <p className="text-sm text-muted-foreground">
                    {report.type} &middot;{" "}
                    {new Date(report.created_at).toLocaleDateString()}
                  </p>
                </div>
                <span
                  className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                    report.status === "completed"
                      ? "bg-green-100 text-green-700"
                      : "bg-yellow-100 text-yellow-700"
                  }`}
                >
                  {t(report.status)}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}