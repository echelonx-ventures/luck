"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { isAuthenticated, getAuthHeaders } from "@/lib/auth";
import { Loader2, Heart, Users, Star, AlertTriangle, CheckCircle, XCircle, ArrowRight, Sparkles, Brain, ChevronDown, ChevronUp } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

interface ChartSummary {
  id: string;
  name: string;
  birth_year: number;
  birth_month: number;
  birth_day: number;
  birth_hour: number;
  birth_minute: number;
  birth_latitude: number;
  birth_longitude: number;
}

interface NakshatraInfo {
  nakshatra: string;
  pada: number;
  lord: string;
  deity: string;
}

interface MatchRequest {
  chart_id_1: string;
  chart_id_2: string;
}

interface ManglikInfo {
  has_manglik_dosha: boolean;
  houses: number[];
  score: number;
}

interface MatchResponse {
  chart_1_name: string;
  chart_2_name: string;
  ashtakoot_score: number;
  ashtakoot_max: number;
  manglik_1: ManglikInfo;
  manglik_2: ManglikInfo;
  nakshatra_1: NakshatraInfo;
  nakshatra_2: NakshatraInfo;
  criteria: {
    varna: number;
    vashya: number;
    tara: number;
    yoni: number;
    graha_maitri: number;
    gana: number;
    bhakoot: number;
    nadi: number;
    total: number;
  };
  compatibility: string;
  recommendations: string[];
}

const ASHTAKOOT_CRITERIA = [
  { key: "varna", name: "Varna (Spiritual)", max: 1, description: "Spiritual compatibility & ego" },
  { key: "vashya", name: "Vashya (Control)", max: 2, description: "Mutual attraction & control" },
  { key: "tara", name: "Tara (Birth Star)", max: 3, description: "Health & well-being compatibility" },
  { key: "yoni", name: "Yoni (Nature)", max: 4, description: "Physical & sexual compatibility" },
  { key: "graha_maitri", name: "Graha Maitri (Friendship)", max: 5, description: "Mental compatibility & friendship" },
  { key: "gana", name: "Gana (Temperament)", max: 6, description: "Nature & temperament match" },
  { key: "bhakoot", name: "Bhakoot (Influence)", max: 7, description: "Prosperity & family welfare" },
  { key: "nadi", name: "Nadi (Health)", max: 8, description: "Genetic & health compatibility" },
];

const COMPATIBILITY_COLORS: Record<string, string> = {
  "Excellent": "bg-green-500",
  "Good": "bg-blue-500",
  "Fair": "bg-yellow-500",
  "Not Compatible": "bg-red-500",
};

const COMPATIBILITY_ICONS: Record<string, React.ReactNode> = {
  "Excellent": <CheckCircle className="w-5 h-5" />,
  "Good": <CheckCircle className="w-5 h-5" />,
  "Fair": <AlertTriangle className="w-5 h-5" />,
  "Not Compatible": <XCircle className="w-5 h-5" />,
};

const GANA_TYPES = {
  deva: "Deva (Divine)",
  manushya: "Manushya (Human)",
  rakshasa: "Rakshasa (Demon)",
};

const YONI_ANIMALS: Record<string, string> = {
  ashwa: "Horse", gaja: "Elephant", mesha: "Ram", sarpa: "Snake",
  shwan: "Dog", marjara: "Cat", matsya: "Fish", mahisha: "Buffalo",
  vyaghra: "Tiger", mriga: "Deer", vanara: "Monkey", naga: "Cobra",
};

export default function MatchingPage() {
  const t = useTranslations("matching");
  const tCommon = useTranslations("common");
  const router = useRouter();

  // Auth check
  if (typeof window !== "undefined" && !isAuthenticated()) {
    window.location.href = `/${window.location.pathname.split("/")[1] || "en"}/auth/login`;
    return null;
  }

  const [charts, setCharts] = useState<ChartSummary[]>([]);
  const [person1Id, setPerson1Id] = useState<string>("");
  const [person2Id, setPerson2Id] = useState<string>("");
  const [person1, setPerson1] = useState<ChartSummary | null>(null);
  const [person2, setPerson2] = useState<ChartSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [chartsLoading, setChartsLoading] = useState(false);
  const [matchLoading, setMatchLoading] = useState(false);
  const [matchData, setMatchData] = useState<MatchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Load user's charts
  useEffect(() => {
    loadCharts();
  }, []);

  const loadCharts = async () => {
    setChartsLoading(true);
    try {
      const response = await api.get("/charts", { headers: getAuthHeaders() });
      const chartList = response.data.map((c: any) => ({
        id: c.id,
        name: c.name,
        birth_year: c.birth_year,
        birth_month: c.birth_month,
        birth_day: c.birth_day,
        birth_hour: c.birth_hour,
        birth_minute: c.birth_minute,
        birth_latitude: c.birth_latitude,
        birth_longitude: c.birth_longitude,
      }));
      setCharts(chartList);
      if (chartList.length >= 2) {
        setPerson1Id(chartList[0].id);
        setPerson1(chartList[0]);
        setPerson2Id(chartList[1].id);
        setPerson2(chartList[1]);
      } else if (chartList.length === 1) {
        setPerson1Id(chartList[0].id);
        setPerson1(chartList[0]);
      }
    } catch (error) {
      console.error("Failed to load charts:", error);
    } finally {
      setChartsLoading(false);
      setLoading(false);
    }
  };

  const handleMatch = async () => {
    if (!person1Id || !person2Id || person1Id === person2Id) {
      setError(t("selectTwoDifferent"));
      return;
    }
    setError(null);
    setMatchLoading(true);
    try {
      const response = await api.post("/astrology/match", {
        chart_id_1: person1Id,
        chart_id_2: person2Id,
      }, { headers: getAuthHeaders() });
      setMatchData(response.data);
    } catch (err: any) {
      setError(err.response?.data?.detail || t("matchFailed"));
      setMatchData(null);
    } finally {
      setMatchLoading(false);
    }
  };

  const handlePerson1Change = (chartId: string) => {
    const chart = charts.find(c => c.id === chartId) || null;
    setPerson1Id(chartId);
    setPerson1(chart);
    setMatchData(null);
  };

  const handlePerson2Change = (chartId: string) => {
    const chart = charts.find(c => c.id === chartId) || null;
    setPerson2Id(chartId);
    setPerson2(chart);
    setMatchData(null);
  };

  const getScoreColor = (score: number, max: number) => {
    const percentage = (score / max) * 100;
    if (percentage >= 80) return "text-green-600";
    if (percentage >= 60) return "text-blue-600";
    if (percentage >= 40) return "text-yellow-600";
    return "text-red-600";
  };

  const getScoreBgColor = (score: number, max: number) => {
    const percentage = (score / max) * 100;
    if (percentage >= 80) return "bg-green-100";
    if (percentage >= 60) return "bg-blue-100";
    if (percentage >= 40) return "bg-yellow-100";
    return "bg-red-100";
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <Loader2 className="w-6 h-6 animate-spin" />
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
            {t("subtitle")}
          </p>
        </div>
        <Link
          href="/charts/new"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 transition-colors"
        >
          <Sparkles className="w-4 h-4" />
          {t("addChart")}
        </Link>
      </div>

      {/* Chart Selection */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Person 1 */}
        <div className="rounded-xl border p-6 bg-gradient-to-br from-pink-50 to-white lg:col-span-1">
          <h3 className="text-lg font-semibold mb-4 flex items-center gap-2 text-pink-700">
            <Users className="w-5 h-5" />
            {t("person1")}
          </h3>
          <select
            value={person1Id}
            onChange={(e) => handlePerson1Change(e.target.value)}
            disabled={chartsLoading}
            className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-pink-500 focus:border-pink-500 bg-white mb-4"
          >
            {charts.map((chart) => (
              <option key={chart.id} value={chart.id}>
                {chart.name}
              </option>
            ))}
            {charts.length === 0 && <option value="">{t("noChartsAvailable")}</option>}
          </select>
          {person1 && (
            <div className="space-y-2 text-sm">
              <p><span className="font-medium">{t("born")}:</span> {person1.birth_year}-{String(person1.birth_month).padStart(2, "0")}-{String(person1.birth_day).padStart(2, "0")}</p>
              <p><span className="font-medium">{t("time")}:</span> {String(person1.birth_hour).padStart(2, "0")}:{String(person1.birth_minute).padStart(2, "0")}</p>
              <p><span className="font-medium">{t("location")}:</span> {person1.birth_latitude.toFixed(2)}°, {person1.birth_longitude.toFixed(2)}°</p>
            </div>
          )}
        </div>

        {/* Compatibility Score (Center) */}
        <div className="rounded-xl border p-6 flex flex-col items-center justify-center bg-gradient-to-br from-purple-50 to-white lg:col-span-1">
          <h3 className="text-lg font-semibold mb-4 text-center text-purple-700">{t("compatibility")}</h3>

          {matchData ? (
            <div className="w-full max-w-xs">
              {/* Circular Score */}
              <div className="relative w-48 h-48 mx-auto mb-6">
                <svg className="w-full h-full transform -rotate-90">
                  <circle
                    cx="96"
                    cy="96"
                    r="88"
                    fill="none"
                    stroke="#e5e7eb"
                    strokeWidth="12"
                  />
                  <circle
                    cx="96"
                    cy="96"
                    r="88"
                    fill="none"
                    stroke={COMPATIBILITY_COLORS[matchData.compatibility] || "#6366f1"}
                    strokeWidth="12"
                    strokeDasharray={`${(matchData.ashtakoot_score / matchData.ashtakoot_max) * 553}`}
                    strokeDashoffset="0"
                    strokeLinecap="round"
                    className="transition-all duration-1000"
                  />
                </svg>
                <div className="absolute inset-0 flex flex-col items-center justify-center">
                  <span className="text-5xl font-bold text-gray-900">{matchData.ashtakoot_score}</span>
                  <span className="text-gray-500">/ {matchData.ashtakoot_max}</span>
                </div>
              </div>

              {/* Compatibility Level */}
              <div className="text-center mb-4">
                <span
                  className={`inline-flex items-center gap-2 px-4 py-2 rounded-full text-white font-semibold ${COMPATIBILITY_COLORS[matchData.compatibility] || "bg-indigo-500"}`}
                >
                  {COMPATIBILITY_ICONS[matchData.compatibility] || <Star className="w-5 h-5" />}
                  {t(matchData.compatibility.toLowerCase().replace(" ", "_"))}
                </span>
              </div>

              {/* Percentage */}
              <div className="text-center text-sm text-gray-600">
                {(matchData.ashtakoot_score / matchData.ashtakoot_max * 100).toFixed(1)}% {t("match")}
              </div>
            </div>
          ) : (
            <div className="text-center text-gray-400 py-8">
              <Heart className="w-16 h-16 mx-auto mb-4 opacity-30" />
              <p>{t("selectTwoCharts")}</p>
            </div>
          )}

          {/* Match Button */}
          <button
            onClick={handleMatch}
            disabled={matchLoading || !person1Id || !person2Id || person1Id === person2Id || charts.length < 2}
            className="mt-6 w-full max-w-xs px-6 py-3 bg-purple-600 text-white rounded-lg font-medium hover:bg-purple-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
          >
            {matchLoading ? (
              <>
                <Loader2 className="w-5 h-5 animate-spin" />
                {t("calculating")}
              </>
            ) : (
              <>
                <Heart className="w-5 h-5" />
                {t("calculateMatch")}
              </>
            )}
          </button>

          {error && (
            <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded-lg text-red-700 text-sm text-center">
              {error}
            </div>
          )}
        </div>

        {/* Person 2 */}
        <div className="rounded-xl border p-6 bg-gradient-to-br from-blue-50 to-white lg:col-span-1">
          <h3 className="text-lg font-semibold mb-4 flex items-center gap-2 text-blue-700">
            <Users className="w-5 h-5" />
            {t("person2")}
          </h3>
          <select
            value={person2Id}
            onChange={(e) => handlePerson2Change(e.target.value)}
            disabled={chartsLoading}
            className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 bg-white mb-4"
          >
            {charts.map((chart) => (
              <option key={chart.id} value={chart.id}>
                {chart.name}
              </option>
            ))}
            {charts.length === 0 && <option value="">{t("noChartsAvailable")}</option>}
          </select>
          {person2 && (
            <div className="space-y-2 text-sm">
              <p><span className="font-medium">{t("born")}:</span> {person2.birth_year}-{String(person2.birth_month).padStart(2, "0")}-{String(person2.birth_day).padStart(2, "0")}</p>
              <p><span className="font-medium">{t("time")}:</span> {String(person2.birth_hour).padStart(2, "0")}:{String(person2.birth_minute).padStart(2, "0")}</p>
              <p><span className="font-medium">{t("location")}:</span> {person2.birth_latitude.toFixed(2)}°, {person2.birth_longitude.toFixed(2)}°</p>
            </div>
          )}
        </div>
      </div>

      {/* Detailed Results */}
      {matchData && (
        <>
          {/* Ashtakoot Breakdown */}
          <section className="rounded-xl border p-6">
            <h2 className="text-2xl font-bold mb-6 flex items-center gap-2">
              <Brain className="w-6 h-6 text-purple-500" />
              {t("ashtakootBreakdown")}
            </h2>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b bg-muted/50">
                    <th className="text-left p-4">{t("criterion")}</th>
                    <th className="text-left p-4">{t("description")}</th>
                    <th className="text-center p-4">{t("score")}</th>
                    <th className="text-center p-4">{t("max")}</th>
                    <th className="text-center p-4">{t("percentage")}</th>
                    <th className="text-center p-4">{t("status")}</th>
                  </tr>
                </thead>
                <tbody>
                  {ASHTAKOOT_CRITERIA.map((criterion) => {
                    const criteriaKeys = matchData.criteria as Record<string, number>;
                    const score = criteriaKeys[criterion.key] || 0;
                    const percentage = (score / criterion.max) * 100;
                    return (
                      <tr key={criterion.key} className="border-b hover:bg-muted/30">
                        <td className="p-4 font-medium">{t(criterion.key)}</td>
                        <td className="p-4 text-sm text-muted-foreground">{criterion.description}</td>
                        <td className="p-4 text-center text-xl font-bold" style={{ color: getScoreColor(score, criterion.max) }}>
                          {score}
                        </td>
                        <td className="p-4 text-center text-muted-foreground">{criterion.max}</td>
                        <td className="p-4 text-center">
                          <div className="w-24 h-2 bg-gray-200 rounded-full mx-auto overflow-hidden">
                            <div
                              className="h-full rounded-full transition-all duration-500"
                              style={{
                                width: `${percentage}%`,
                                backgroundColor: getScoreBgColor(score, criterion.max).replace("bg-", "").replace("-100", "-500"),
                              }}
                            />
                          </div>
                          <span className="text-xs text-muted-foreground">{percentage.toFixed(0)}%</span>
                        </td>
                        <td className="p-4 text-center">
                          {percentage >= 80 ? (
                            <CheckCircle className="w-5 h-5 text-green-500 mx-auto" />
                          ) : percentage >= 60 ? (
                            <CheckCircle className="w-5 h-5 text-blue-500 mx-auto" />
                          ) : percentage >= 40 ? (
                            <AlertTriangle className="w-5 h-5 text-yellow-500 mx-auto" />
                          ) : (
                            <XCircle className="w-5 h-5 text-red-500 mx-auto" />
                          )}
                        </td>
                      </tr>
                    );
                  })}
                  <tr className="bg-primary/5 font-bold">
                    <td className="p-4">{t("total")}</td>
                    <td className="p-4"></td>
                    <td className="p-4 text-center text-2xl text-primary">{matchData.ashtakoot_score}</td>
                    <td className="p-4 text-center text-muted-foreground">{matchData.ashtakoot_max}</td>
                    <td className="p-4 text-center">
                      <span className="text-lg font-bold text-primary">
                        {(matchData.ashtakoot_score / matchData.ashtakoot_max * 100).toFixed(1)}%
                      </span>
                    </td>
                    <td className="p-4 text-center">
                      {COMPATIBILITY_ICONS[matchData.compatibility] || <Star className="w-5 h-5 mx-auto text-primary" />}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>

          {/* Nakshatra & Manglik */}
          <section className="rounded-xl border p-6">
            <h2 className="text-2xl font-bold mb-6 flex items-center gap-2">
              <Star className="w-6 h-6 text-amber-500" />
              {t("nakshatraManglik")}
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {/* Person 1 Nakshatra */}
              <div className="bg-gradient-to-br from-pink-50 to-white rounded-xl p-6">
                <h3 className="font-semibold text-lg text-pink-700 mb-4 flex items-center gap-2">
                  <Users className="w-5 h-5" />
                  {matchData.chart_1_name}
                </h3>
                <div className="space-y-3">
                  <div className="p-3 bg-white rounded-lg border">
                    <p className="text-sm text-muted-foreground">{t("birthNakshatra")}</p>
                    <p className="text-2xl font-bold text-pink-600">{matchData.nakshatra_1.nakshatra}</p>
                    <p className="text-sm text-muted-foreground">{t("pada")} {matchData.nakshatra_1.pada} • {t("lord")}: {matchData.nakshatra_1.lord}</p>
                    <p className="text-sm text-muted-foreground">{t("deity")}: {matchData.nakshatra_1.deity}</p>
                  </div>
                  <div className="p-3 bg-white rounded-lg border">
                    <p className="text-sm text-muted-foreground">{t("manglikDosha")}</p>
                    {matchData.manglik_1.has_manglik_dosha ? (
                      <div className="flex items-center gap-2 mt-1">
                        <AlertTriangle className="w-5 h-5 text-red-500" />
                        <span className="font-medium text-red-600">{t("present")}</span>
                      </div>
                    ) : (
                      <div className="flex items-center gap-2 mt-1">
                        <CheckCircle className="w-5 h-5 text-green-500" />
                        <span className="font-medium text-green-600">{t("absent")}</span>
                      </div>
                    )}
                    {matchData.manglik_1.houses.length > 0 && (
                      <p className="text-sm text-muted-foreground mt-1">
                        Mars {t("inHouses")}: {matchData.manglik_1.houses.join(", ")}
                      </p>
                    )}
                  </div>
                </div>
              </div>

              {/* Person 2 Nakshatra */}
              <div className="bg-gradient-to-br from-blue-50 to-white rounded-xl p-6">
                <h3 className="font-semibold text-lg text-blue-700 mb-4 flex items-center gap-2">
                  <Users className="w-5 h-5" />
                  {matchData.chart_2_name}
                </h3>
                <div className="space-y-3">
                  <div className="p-3 bg-white rounded-lg border">
                    <p className="text-sm text-muted-foreground">{t("birthNakshatra")}</p>
                    <p className="text-2xl font-bold text-blue-600">{matchData.nakshatra_2.nakshatra}</p>
                    <p className="text-sm text-muted-foreground">{t("pada")} {matchData.nakshatra_2.pada} • {t("lord")}: {matchData.nakshatra_2.lord}</p>
                    <p className="text-sm text-muted-foreground">{t("deity")}: {matchData.nakshatra_2.deity}</p>
                  </div>
                  <div className="p-3 bg-white rounded-lg border">
                    <p className="text-sm text-muted-foreground">{t("manglikDosha")}</p>
                    {matchData.manglik_2.has_manglik_dosha ? (
                      <div className="flex items-center gap-2 mt-1">
                        <AlertTriangle className="w-5 h-5 text-red-500" />
                        <span className="font-medium text-red-600">{t("present")}</span>
                      </div>
                    ) : (
                      <div className="flex items-center gap-2 mt-1">
                        <CheckCircle className="w-5 h-5 text-green-500" />
                        <span className="font-medium text-green-600">{t("absent")}</span>
                      </div>
                    )}
                    {matchData.manglik_2.houses.length > 0 && (
                      <p className="text-sm text-muted-foreground mt-1">
                        Mars {t("inHouses")}: {matchData.manglik_2.houses.join(", ")}
                      </p>
                    )}
                  </div>
                </div>
              </div>
            </div>

            {/* Manglik Cancellation */}
            {(matchData.manglik_1.has_manglik_dosha || matchData.manglik_2.has_manglik_dosha) && (
              <div className="mt-6 p-4 bg-amber-50 border border-amber-200 rounded-xl">
                <h4 className="font-semibold text-amber-800 mb-2 flex items-center gap-2">
                  <Brain className="w-5 h-5" />
                  {t("manglikCancellation")}
                </h4>
                <ul className="text-sm text-amber-700 space-y-1">
                  <li>• {t("bothManglikCancellation")}</li>
                  <li>• {t("sameHouseCancellation")}</li>
                  <li>• {t("jupiterAspectCancellation")}</li>
                  <li>• {t("consultAstrologer")}</li>
                </ul>
              </div>
            )}
          </section>

          {/* Recommendations */}
          <section className="rounded-xl border p-6">
            <h2 className="text-2xl font-bold mb-6 flex items-center gap-2">
              <Sparkles className="w-6 h-6 text-indigo-500" />
              {t("recommendations")}
            </h2>
            <div className="space-y-3">
              {matchData.recommendations.map((rec, index) => (
                <div key={index} className="flex items-start gap-3 p-4 bg-muted/30 rounded-lg">
                  <div className="w-8 h-8 rounded-full bg-indigo-100 flex items-center justify-center flex-shrink-0">
                    <span className="text-indigo-600 font-bold">{index + 1}</span>
                  </div>
                  <p className="text-gray-700">{rec}</p>
                </div>
              ))}
            </div>
          </section>

          {/* Action Buttons */}
          <div className="flex flex-wrap gap-4">
            <Link
              href="/reports"
              className="inline-flex items-center gap-2 px-6 py-3 rounded-lg bg-primary text-primary-foreground font-medium hover:bg-primary/90 transition-colors"
            >
              <ArrowRight className="w-4 h-4" />
              {t("generateReport")}
            </Link>
            <Link
              href="/charts/new"
              className="inline-flex items-center gap-2 px-6 py-3 rounded-lg border border-gray-300 text-gray-700 font-medium hover:bg-gray-50 transition-colors"
            >
              <Sparkles className="w-4 h-4" />
              {t("addAnotherChart")}
            </Link>
            <button className="inline-flex items-center gap-2 px-6 py-3 rounded-lg bg-gray-100 text-gray-700 font-medium hover:bg-gray-200 transition-colors">
              <ArrowRight className="w-4 h-4" />
              {t("saveMatchResult")}
            </button>
          </div>
        </>
      )}

      {/* Help Section */}
      <section className="rounded-xl border p-6 bg-muted/30">
        <h2 className="text-xl font-bold mb-4 flex items-center gap-2">
          <Brain className="w-5 h-5 text-indigo-500" />
          {t("understandingAshtakoot")}
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 text-sm">
          <div className="p-4 bg-white rounded-lg">
            <h4 className="font-semibold mb-2">30-36 {t("points")}</h4>
            <p className="text-muted-foreground">{t("excellentMatch")}</p>
          </div>
          <div className="p-4 bg-white rounded-lg">
            <h4 className="font-semibold mb-2">24-29 {t("points")}</h4>
            <p className="text-muted-foreground">{t("goodMatch")}</p>
          </div>
          <div className="p-4 bg-white rounded-lg">
            <h4 className="font-semibold mb-2">18-23 {t("points")}</h4>
            <p className="text-muted-foreground">{t("fairMatch")}</p>
          </div>
          <div className="p-4 bg-white rounded-lg">
            <h4 className="font-semibold mb-2">{t("below18")} {t("points")}</h4>
            <p className="text-muted-foreground">{t("notRecommended")}</p>
          </div>
        </div>
        <p className="mt-4 text-sm text-muted-foreground">
          <strong>{t("note")}:</strong> {t("ashtakootNote")}
        </p>
      </section>
    </div>
  );
}