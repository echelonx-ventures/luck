"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { isAuthenticated, getAuthHeaders } from "@/lib/auth";
import { Loader2, Calendar, Clock, Brain, Sparkles, Zap, ChevronDown, ChevronUp, MessageSquare, ArrowRight } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

interface ChartSummary {
  id: string;
  name: string;
  birth_year: number;
  birth_month: number;
  birth_day: number;
}

interface TransitReading {
  id: string;
  chart_id: string;
  transit_date: string;
  transit_type: string;
  transiting_planet: string;
  transiting_sign: string;
  transiting_longitude: number;
  affected_house: number | null;
  affected_planet: string | null;
  aspect_type: string | null;
  interpretation: string | null;
}

interface TransitResponse {
  chart_id: string;
  transit_date: string;
  transits: TransitReading[];
  summary: string | null;
}

interface DashaPeriod {
  lord: string;
  start_date: string;
  end_date: string;
  years: number;
  level: number;
  is_current: boolean;
}

interface DashaResponse {
  chart_id: string;
  dasha_type: string;
  periods: DashaPeriod[];
  current_period: DashaPeriod | null;
}

interface YogaReading {
  id: string;
  chart_id: string;
  yoga_name: string;
  yoga_type: string;
  description: string | null;
  involved_planets: string[];
  involved_houses: number[];
  strength: number;
  is_active: boolean;
}

interface YogaResponse {
  chart_id: string;
  yogas: YogaReading[];
  summary: string | null;
}

interface AIChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
}

interface ChatCompletionRequest {
  messages: AIChatMessage[];
  model?: string;
  temperature?: number;
  max_tokens?: number;
  chart_context?: string;
}

interface ChatCompletionResponse {
  message: AIChatMessage;
  usage: {
    prompt_tokens: number;
    completion_tokens: number;
    total_tokens: number;
  };
  model: string;
}

const PLANET_SYMBOLS: Record<string, string> = {
  Sun: "☉",
  Moon: "☽",
  Mercury: "☿",
  Venus: "♀",
  Mars: "♂",
  Jupiter: "♃",
  Saturn: "♄",
  Uranus: "⛢",
  Neptune: "♆",
  Pluto: "♇",
  Rahu: "☊",
  Ketu: "☋",
};

const ASPECT_SYMBOLS: Record<string, string> = {
  conjunction: "☌",
  opposition: "☍",
  trine: "△",
  square: "□",
  sextile: "⚹",
};

const ASPECT_COLORS: Record<string, string> = {
  conjunction: "#8b5cf6",
  opposition: "#ef4444",
  trine: "#22c55e",
  square: "#f97316",
  sextile: "#3b82f6",
};

export default function PredictionsPage() {
  const t = useTranslations("predictions");
  const tCommon = useTranslations("common");
  const tAstrology = useTranslations("astrology");
  const router = useRouter();

  // Auth check
  if (typeof window !== "undefined" && !isAuthenticated()) {
    window.location.href = `/${window.location.pathname.split("/")[1] || "en"}/auth/login`;
    return null;
  }

  const [charts, setCharts] = useState<ChartSummary[]>([]);
  const [selectedChartId, setSelectedChartId] = useState<string>("");
  const [selectedChart, setSelectedChart] = useState<ChartSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [chartsLoading, setChartsLoading] = useState(false);

  // Transit state
  const [transitDate, setTransitDate] = useState(() => new Date().toISOString().split("T")[0]);
  const [transitData, setTransitData] = useState<TransitResponse | null>(null);
  const [transitLoading, setTransitLoading] = useState(false);

  // Dasha state
  const [dashaData, setDashaData] = useState<DashaResponse | null>(null);
  const [dashaLoading, setDashaLoading] = useState(false);

  // Yoga state
  const [yogaData, setYogaData] = useState<YogaResponse | null>(null);
  const [yogaLoading, setYogaLoading] = useState(false);

  // AI Chat state
  const [aiChatOpen, setAiChatOpen] = useState(false);
  const [chatMessages, setChatMessages] = useState<Array<{ role: string; content: string }>>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);

  // Load user's charts
  useEffect(() => {
    loadCharts();
  }, []);

  // Load predictions when chart changes
  useEffect(() => {
    if (selectedChartId) {
      loadTransits();
      loadDasha();
      loadYogas();
    }
  }, [selectedChartId, transitDate]);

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
      }));
      setCharts(chartList);
      if (chartList.length > 0 && !selectedChartId) {
        setSelectedChartId(chartList[0].id);
        setSelectedChart(chartList[0]);
      }
    } catch (error) {
      console.error("Failed to load charts:", error);
    } finally {
      setChartsLoading(false);
      setLoading(false);
    }
  };

  const loadTransits = async () => {
    if (!selectedChartId) return;
    setTransitLoading(true);
    try {
      const response = await api.post("/transit", {
        chart_id: selectedChartId,
        transit_date: transitDate,
        transit_type: "general",
      }, { headers: getAuthHeaders() });
      setTransitData(response.data);
    } catch (error) {
      console.error("Failed to load transits:", error);
      setTransitData(null);
    } finally {
      setTransitLoading(false);
    }
  };

  const loadDasha = async () => {
    if (!selectedChartId) return;
    setDashaLoading(true);
    try {
      const response = await api.get(`/dasha?chart_id=${selectedChartId}&dasha_type=vimsopaka&date=${transitDate}`, {
        headers: getAuthHeaders(),
      });
      setDashaData(response.data);
    } catch (error) {
      console.error("Failed to load dasha:", error);
      setDashaData(null);
    } finally {
      setDashaLoading(false);
    }
  };

  const loadYogas = async () => {
    if (!selectedChartId) return;
    setYogaLoading(true);
    try {
      const response = await api.post("/yoga", {
        chart_id: selectedChartId,
      }, { headers: getAuthHeaders() });
      setYogaData(response.data);
    } catch (error) {
      console.error("Failed to load yogas:", error);
      setYogaData(null);
    } finally {
      setYogaLoading(false);
    }
  };

  const handleChartChange = (chartId: string) => {
    const chart = charts.find(c => c.id === chartId) || null;
    setSelectedChartId(chartId);
    setSelectedChart(chart);
  };

  const sendChatMessage = async () => {
    if (!chatInput.trim() || !selectedChartId) return;

    const userMessage = chatInput;
    setChatInput("");
    setChatMessages(prev => [...prev, { role: "user", content: userMessage }]);
    setChatLoading(true);

    try {
      // Build context from current predictions
      let context = `${t("birthChart")}: ${selectedChart?.name || t("selectedChart")}\n`;
      context += `${t("dateOfBirth")}: ${selectedChart?.birth_year}-${String(selectedChart?.birth_month).padStart(2, "0")}-${String(selectedChart?.birth_day).padStart(2, "0")}\n\n`;

      if (transitData) {
        context += `${t("currentTransits")} (${transitDate}):\n`;
        transitData.transits.forEach(t => {
          const aspect = t.aspect_type ? ` (${t.aspect_type} to natal ${t.affected_planet})` : "";
          context += `- ${t.transiting_planet} in ${t.transiting_sign}${aspect}\n`;
        });
        context += "\n";
      }

      if (dashaData?.current_period) {
        const cp = dashaData.current_period;
        context += `${t("currentDasha")}: ${cp.lord} (${cp.start_date} to ${cp.end_date})\n\n`;
      }

      if (yogaData?.yogas.length) {
        context += `${t("activeYogas")}: ${yogaData.yogas.filter(y => y.is_active).map(y => y.yoga_name).join(", ")}\n\n`;
      }

      const response = await api.post("/ai-chat/completions", {
        messages: [
          {
            role: "system",
            content: `You are a knowledgeable Vedic astrologer. Provide insightful, personalized astrological predictions based on the user's birth chart, current transits, dasha periods, and yogas. Be specific, practical, and compassionate. Use Vedic astrology terminology appropriately.`
          },
          {
            role: "user",
            content: `${context}\n${t("userQuestion")}: ${userMessage}`
          }
        ],
        model: "llama-3-8b",
        temperature: 0.7,
        max_tokens: 1000,
      }, { headers: getAuthHeaders() });

      setChatMessages(prev => [...prev, { role: "assistant", content: response.data.message.content }]);
    } catch (error) {
      console.error("Chat error:", error);
      setChatMessages(prev => [...prev, { role: "assistant", content: t("chatError") }]);
    } finally {
      setChatLoading(false);
    }
  };

  const getSignSymbol = (sign: string) => {
    const symbols: Record<string, string> = {
      Aries: "♈", Taurus: "♉", Gemini: "♊", Cancer: "♋",
      Leo: "♌", Virgo: "♍", Libra: "♎", Scorpio: "♏",
      Sagittarius: "♐", Capricorn: "♑", Aquarius: "♒", Pisces: "♓",
    };
    return symbols[sign] || sign;
  };

  const formatDate = (dateStr: string) => {
    try {
      return new Date(dateStr).toLocaleDateString("en-US", {
        weekday: "short",
        month: "short",
        day: "numeric",
        year: "numeric",
      });
    } catch {
      return dateStr;
    }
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
        <div className="flex items-center gap-4">
          {/* Chart Selector */}
          <div className="relative">
            <select
              value={selectedChartId}
              onChange={(e) => handleChartChange(e.target.value)}
              disabled={chartsLoading}
              className="w-full sm:w-64 px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 bg-white appearance-none pr-10"
            >
              {charts.map((chart) => (
                <option key={chart.id} value={chart.id}>
                  {chart.name} ({chart.birth_year}-{String(chart.birth_month).padStart(2, "0")}-{String(chart.birth_day).padStart(2, "0")})
                </option>
              ))}
              {charts.length === 0 && <option value="">{t("noChartsAvailable")}</option>}
            </select>
            <ChevronDown className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none w-4 h-4" />
          </div>
          <Link
            href="/charts/new"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 transition-colors"
          >
            <Sparkles className="w-4 h-4" />
            {t("newChart")}
          </Link>
        </div>
      </div>

      {selectedChart && (
        <div className="bg-muted/30 rounded-xl p-4 flex items-center justify-between flex-wrap gap-4">
          <div className="flex items-center gap-4">
            <div className="p-3 bg-white rounded-lg border">
              <span className="text-3xl">{getSignSymbol("")}</span>
            </div>
            <div>
              <h2 className="font-semibold text-lg">{selectedChart.name}</h2>
              <p className="text-sm text-muted-foreground">
                {t("born")} {selectedChart.birth_year}-{String(selectedChart.birth_month).padStart(2, "0")}-{String(selectedChart.birth_day).padStart(2, "0")}
              </p>
            </div>
          </div>
          {/* Transit Date Picker */}
          <div className="flex items-center gap-2">
            <label htmlFor="transit-date" className="text-sm font-medium text-muted-foreground">{t("transitDate")}:</label>
            <input
              id="transit-date"
              type="date"
              value={transitDate}
              onChange={(e) => setTransitDate(e.target.value)}
              className="px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
              max={new Date().toISOString().split("T")[0]}
            />
          </div>
        </div>
      )}

      {/* Transit Timeline */}
      <section className="rounded-xl border p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-xl font-semibold flex items-center gap-2">
            <Clock className="w-5 h-5 text-orange-500" />
            {t("transitTimeline")}
          </h3>
          {transitLoading && <Loader2 className="w-5 h-5 animate-spin text-muted-foreground" />}
        </div>

        {transitData?.transits.length ? (
          <div className="space-y-3">
            {transitData.transits.map((transit) => (
              <div
                key={transit.id}
                className="flex flex-col sm:flex-row sm:items-center gap-4 p-4 bg-muted/30 rounded-lg border border-transparent hover:border-primary/20 transition-colors"
              >
                <div className="flex items-center gap-3 min-w-[180px]">
                  <div className="w-12 h-12 rounded-full bg-primary/10 flex items-center justify-center text-primary font-bold text-lg">
                    {PLANET_SYMBOLS[transit.transiting_planet] || transit.transiting_planet[0]}
                  </div>
                  <div>
                    <div className="font-medium">{transit.transiting_planet}</div>
                    <div className="text-sm text-muted-foreground flex items-center gap-1">
                      <span>{getSignSymbol(transit.transiting_sign)}</span>
                      <span>{transit.transiting_sign}</span>
                      <span>•</span>
                      <span>{transit.transiting_longitude}°</span>
                    </div>
                  </div>
                </div>

                {transit.aspect_type && transit.affected_planet && (
                  <div className="flex items-center gap-2 px-3 py-1.5 rounded-full text-sm font-medium"
                    style={{ backgroundColor: ASPECT_COLORS[transit.aspect_type] + "20", color: ASPECT_COLORS[transit.aspect_type] }}
                  >
                    {ASPECT_SYMBOLS[transit.aspect_type] || ""} {transit.aspect_type.charAt(0).toUpperCase() + transit.aspect_type.slice(1)} {t("to")} {transit.affected_planet}
                    {transit.affected_house && <span className="ml-1">({t("house")} {transit.affected_house})</span>}
                  </div>
                )}

                <div className="flex-1 text-sm text-muted-foreground">
                  {transit.interpretation || t("noInterpretation")}
                </div>
              </div>
            ))}
          </div>
        ) : transitLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
          </div>
        ) : (
          <div className="text-center py-8 text-muted-foreground">
            <Calendar className="w-10 h-10 mx-auto mb-2 opacity-50" />
            <p>{t("noTransitsFound")} {formatDate(transitDate)}</p>
          </div>
        )}

        {!transitData && !transitLoading && selectedChartId && (
          <div className="text-center py-8 text-muted-foreground">
            <p>{t("selectDateForTransits")}</p>
          </div>
        )}
      </section>

      {/* Dasha Periods */}
      <section className="rounded-xl border p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-xl font-semibold flex items-center gap-2">
            <Zap className="w-5 h-5 text-purple-500" />
            {t("vimshottariDasha")}
          </h3>
          {dashaLoading && <Loader2 className="w-5 h-5 animate-spin text-muted-foreground" />}
        </div>

        {dashaData?.periods.length ? (
          <div className="space-y-2">
            {dashaData.periods.map((period, index) => (
              <div
                key={`${period.lord}-${period.start_date}`}
                className={`flex items-center gap-4 p-3 rounded-lg transition-all ${
                  period.is_current
                    ? "bg-primary/10 border border-primary/30 shadow-sm"
                    : "bg-muted/30 border border-transparent hover:border-primary/20"
                }`}
              >
                <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold flex-shrink-0 ${
                  period.is_current ? "bg-primary text-primary-foreground" : "bg-white text-muted-foreground"
                }`}>
                  {index + 1}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-medium">{period.lord}</span>
                    {period.is_current && (
                      <span className="px-2 py-0.5 text-xs font-medium bg-primary/10 text-primary rounded-full">
                        {t("current")}
                      </span>
                    )}
                  </div>
                  <div className="text-sm text-muted-foreground">
                    {formatDate(period.start_date)} – {formatDate(period.end_date)} • {period.years} {t("years")}
                  </div>
                </div>
                {period.level > 0 && (
                  <span className="text-xs text-muted-foreground px-2 py-1 bg-white rounded">
                    {t("level")} {period.level}
                  </span>
                )}
              </div>
            ))}
          </div>
        ) : dashaLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
          </div>
        ) : (
          <div className="text-center py-8 text-muted-foreground">
            <Zap className="w-10 h-10 mx-auto mb-2 opacity-50" />
            <p>{t("dashaNotAvailable")}</p>
          </div>
        )}
      </section>

      {/* Yogas */}
      <section className="rounded-xl border p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-xl font-semibold flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-amber-500" />
            {t("activeYogasTitle")}
          </h3>
          {yogaLoading && <Loader2 className="w-5 h-5 animate-spin text-muted-foreground" />}
        </div>

        {yogaData?.yogas.length ? (
          <div className="space-y-3">
            {yogaData.yogas
              .filter(y => y.is_active)
              .map((yoga) => (
                <div
                  key={yoga.id}
                  className="p-4 bg-muted/30 rounded-lg border border-transparent hover:border-amber-200 transition-colors"
                >
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-1">
                        <span className="text-lg">{getSignSymbol("")}</span>
                        <h4 className="font-semibold text-lg">{yoga.yoga_name}</h4>
                        <span className="px-2 py-0.5 text-xs font-medium bg-amber-100 text-amber-800 rounded-full capitalize">
                          {yoga.yoga_type}
                        </span>
                        <span className="px-2 py-0.5 text-xs font-medium bg-green-100 text-green-800 rounded-full">
                          {t("strength")}: {yoga.strength}/10
                        </span>
                      </div>
                      {yoga.description && (
                        <p className="text-sm text-muted-foreground ml-6">{yoga.description}</p>
                      )}
                      {(yoga.involved_planets.length > 0 || yoga.involved_houses.length > 0) && (
                        <div className="mt-2 flex flex-wrap gap-2 ml-6 text-xs text-muted-foreground">
                          {yoga.involved_planets.map(p => (
                            <span key={p} className="px-2 py-0.5 bg-white rounded border">{p}</span>
                          ))}
                          {yoga.involved_houses.map(h => (
                            <span key={h} className="px-2 py-0.5 bg-white rounded border">{t("house")} {h}</span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            {yogaData.yogas.filter(y => !y.is_active).length > 0 && (
              <details className="mt-4">
                <summary className="text-sm text-muted-foreground cursor-pointer">
                  {t("showInactiveYogas", { count: yogaData.yogas.filter(y => !y.is_active).length })}
                </summary>
                <div className="mt-2 space-y-2">
                  {yogaData.yogas
                    .filter(y => !y.is_active)
                    .map((yoga) => (
                      <div key={yoga.id} className="p-3 bg-muted/30 rounded-lg text-sm opacity-60">
                        <span className="font-medium">{yoga.yoga_name}</span>
                        <span className="text-muted-foreground ml-2">({yoga.yoga_type})</span>
                      </div>
                    ))}
                </div>
              </details>
            )}
          </div>
        ) : yogaLoading ? (
          <div className="flex items-center justify-center py-8">
            <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
          </div>
        ) : (
          <div className="text-center py-8 text-muted-foreground">
            <Sparkles className="w-10 h-10 mx-auto mb-2 opacity-50" />
            <p>{t("noYogasFound")}</p>
          </div>
        )}
      </section>

      {/* AI Chat Assistant */}
      <section className="rounded-xl border p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-xl font-semibold flex items-center gap-2">
            <Brain className="w-5 h-5 text-indigo-500" />
            {t("aiAstrologer")}
          </h3>
          <button
            onClick={() => setAiChatOpen(!aiChatOpen)}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 transition-colors"
          >
            <MessageSquare className="w-4 h-4" />
            {aiChatOpen ? t("closeChat") : t("openChat")}
          </button>
        </div>

        {aiChatOpen && (
          <div className="border rounded-lg overflow-hidden bg-white">
            {/* Chat Messages */}
            <div className="h-[400px] overflow-y-auto p-4 space-y-4" id="chat-messages">
              {chatMessages.length === 0 && (
                <div className="text-center text-muted-foreground py-8">
                  <Brain className="w-12 h-12 mx-auto mb-3 opacity-30" />
                  <p className="font-medium">{t("askAnything")}</p>
                  <p className="text-sm mt-1">{t("chatExamples")}</p>
                </div>
              )}
              {chatMessages.map((msg, index) => (
                <div
                  key={index}
                  className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
                >
                  <div
                    className={`max-w-[80%] px-4 py-2 rounded-2xl ${
                      msg.role === "user"
                        ? "bg-indigo-600 text-white rounded-br-none"
                        : "bg-gray-100 text-gray-900 rounded-bl-none"
                    }`}
                  >
                    <p className="text-sm whitespace-pre-wrap">{msg.content}</p>
                  </div>
                </div>
              ))}
              {chatLoading && (
                <div className="flex justify-start">
                  <div className="max-w-[80%] px-4 py-2 rounded-2xl bg-gray-100 rounded-bl-none animate-pulse">
                    <div className="flex gap-1">
                      <div className="w-2 h-2 bg-gray-400 rounded-full" style={{ animationDelay: "0ms" }} />
                      <div className="w-2 h-2 bg-gray-400 rounded-full" style={{ animationDelay: "150ms" }} />
                      <div className="w-2 h-2 bg-gray-400 rounded-full" style={{ animationDelay: "300ms" }} />
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Chat Input */}
            <div className="border-t p-4">
              <div className="flex gap-2">
                <input
                  type="text"
                  value={chatInput}
                  onChange={(e) => setChatInput(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && sendChatMessage()}
                  placeholder={t("chatPlaceholder")}
                  disabled={chatLoading}
                  className="flex-1 px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 disabled:opacity-50"
                />
                <button
                  onClick={sendChatMessage}
                  disabled={chatLoading || !chatInput.trim() || !selectedChartId}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  <ArrowRight className="w-4 h-4" />
                  {t("send")}
                </button>
              </div>
              <p className="text-xs text-muted-foreground mt-2 text-center">
                {t("chatPoweredBy")}
              </p>
            </div>
          </div>
        )}
      </section>

      {/* Quick Actions */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Link href="/charts" className="rounded-xl border p-4 text-center hover:bg-muted/50 transition-colors">
          <Calendar className="w-8 h-8 mx-auto mb-2 text-muted-foreground" />
          <h4 className="font-semibold">{t("viewAllCharts")}</h4>
          <p className="text-sm text-muted-foreground mt-1">{t("manageCharts")}</p>
        </Link>
        <Link href="/reports" className="rounded-xl border p-4 text-center hover:bg-muted/50 transition-colors">
          <MessageSquare className="w-8 h-8 mx-auto mb-2 text-muted-foreground" />
          <h4 className="font-semibold">{t("generateReports")}</h4>
          <p className="text-sm text-muted-foreground mt-1">{t("createPdfReports")}</p>
        </Link>
        <Link href="/matching" className="rounded-xl border p-4 text-center hover:bg-muted/50 transition-colors">
          <Sparkles className="w-8 h-8 mx-auto mb-2 text-muted-foreground" />
          <h4 className="font-semibold">{t("kundaliMatching")}</h4>
          <p className="text-sm text-muted-foreground mt-1">{t("checkCompatibility")}</p>
        </Link>
      </div>
    </div>
  );
}