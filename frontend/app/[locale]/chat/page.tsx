"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { isAuthenticated, getAuthHeaders } from "@/lib/auth";
import { Loader2, Send, X, MessageSquare, Bot, User, Star, Calendar, Clock, AlertCircle, CheckCircle, Settings, Plus, Trash2, Menu, X as XIcon, ChevronLeft } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

interface ChatSession {
  id: string;
  title: string;
  status: string;
  message_count: number;
  total_tokens_used: number;
  created_at: string;
  updated_at: string;
}

interface ChatMessage {
  id: string;
  session_id: string;
  role: "user" | "assistant" | "system";
  content: string;
  tokens_used?: number;
  model_used?: string;
  created_at: string;
}

interface ChatCompletionRequest {
  session_id: string;
  message: string;
  temperature?: number;
  max_tokens?: number;
  stream?: boolean;
}

interface ChatCompletionResponse {
  message: ChatMessage;
  session: ChatSession;
}

interface ChatUsage {
  messages_this_month: number;
  messages_limit: number;
  tokens_this_month: number;
  tokens_limit: number;
  sessions_this_month: number;
  sessions_limit: number;
  tier: string;
  can_chat: boolean;
  limit_exceeded: boolean;
}

interface AstrologerBooking {
  id: string;
  astrologer_id: string;
  astrologer_name: string;
  astrologer_specialization: string;
  scheduled_at: string;
  duration_minutes: number;
  timezone: string;
  price_cents: number;
  currency: string;
  status: string;
  user_notes?: string;
}

interface AvailableSlot {
  slot: string;
}

const ASTROLOGER_SPECIALIZATIONS = [
  "Vedic Astrology",
  "Nadi Astrology",
  "Prashna (Horary)",
  "Medical Astrology",
  "Financial Astrology",
  "Relationship Astrology",
  "Career Guidance",
  "Muhurta (Electional)",
];

export default function ChatPage() {
  const t = useTranslations("chat");
  const tCommon = useTranslations("common");
  const router = useRouter();

  // Auth check
  if (typeof window !== "undefined" && !isAuthenticated()) {
    window.location.href = `/${window.location.pathname.split("/")[1] || "en"}/auth/login`;
    return null;
  }

  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [currentSessionId, setCurrentSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [newMessage, setNewMessage] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [usage, setUsage] = useState<ChatUsage | null>(null);
  const [showNewSession, setShowNewSession] = useState(false);
  const [newSessionTitle, setNewSessionTitle] = useState("");
  const [showBooking, setShowBooking] = useState(false);
  const [bookingAstrologer, setBookingAstrologer] = useState("");
  const [bookingDate, setBookingDate] = useState("");
  const [bookingTime, setBookingTime] = useState("");
  const [bookingDuration, setBookingDuration] = useState(30);
  const [availableSlots, setAvailableSlots] = useState<string[]>([]);
  const [slotsLoading, setSlotsLoading] = useState(false);
  const [showSidebar, setShowSidebar] = useState(true);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Load sessions and usage on mount
  useEffect(() => {
    loadSessions();
    loadUsage();
  }, []);

  // Load messages when session changes
  useEffect(() => {
    if (currentSessionId) {
      loadMessages(currentSessionId);
    } else {
      setMessages([]);
    }
  }, [currentSessionId]);

  // Scroll to bottom when messages change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streaming]);

  const loadSessions = async () => {
    try {
      const response = await api.get("/ai-chat/sessions", { headers: getAuthHeaders() });
      setSessions(response.data.items || []);
      if (response.data.items?.length > 0 && !currentSessionId) {
        setCurrentSessionId(response.data.items[0].id);
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to load sessions");
    } finally {
      setLoading(false);
    }
  };

  const loadUsage = async () => {
    try {
      const response = await api.get("/ai-chat/usage", { headers: getAuthHeaders() });
      setUsage(response.data);
    } catch (err) {
      console.error("Failed to load usage:", err);
    }
  };

  const loadMessages = async (sessionId: string) => {
    setLoading(true);
    try {
      const response = await api.get(`/ai-chat/sessions/${sessionId}/messages`, { headers: getAuthHeaders() });
      setMessages(response.data.items || []);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to load messages");
    } finally {
      setLoading(false);
    }
  };

  const createSession = async () => {
    if (!newSessionTitle.trim()) return;
    try {
      const response = await api.post("/ai-chat/sessions", { title: newSessionTitle }, { headers: getAuthHeaders() });
      setSessions([response.data, ...sessions]);
      setCurrentSessionId(response.data.id);
      setShowNewSession(false);
      setNewSessionTitle("");
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to create session");
    }
  };

  const deleteSession = async (sessionId: string) => {
    try {
      await api.delete(`/ai-chat/sessions/${sessionId}`, { headers: getAuthHeaders() });
      setSessions(sessions.filter(s => s.id !== sessionId));
      if (currentSessionId === sessionId) {
        setCurrentSessionId(sessions[1]?.id || null);
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to delete session");
    }
  };

  const handleSendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newMessage.trim() || !currentSessionId || sending) return;

    const userMessage = newMessage;
    setNewMessage("");
    setSending(true);
    setError(null);

    try {
      const request: ChatCompletionRequest = {
        session_id: currentSessionId,
        message: userMessage,
        stream: true,
        temperature: 0.7,
      };

      const response = await fetch(`${api.defaults.baseURL}/ai-chat/completions/stream`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...getAuthHeaders(),
        },
        body: JSON.stringify(request),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Failed to send message");
      }

      setStreaming(true);
      const reader = response.body?.getReader();
      const decoder = new TextDecoder();
      let assistantMessage = "";
      let messageId = "";

      // Add optimistic user message
      setMessages(prev => [...prev, {
        id: `temp-${Date.now()}`,
        session_id: currentSessionId,
        role: "user",
        content: userMessage,
        created_at: new Date().toISOString(),
      }]);

      if (reader) {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          const chunk = decoder.decode(value);
          const lines = chunk.split("\n").filter(line => line.trim());

          for (const line of lines) {
            if (line.startsWith("data: ")) {
              const data = line.slice(6);
              if (data === "[DONE]") continue;

              try {
                const parsed = JSON.parse(data);
                if (parsed.delta) {
                  assistantMessage += parsed.delta;
                  // Update last message (assistant) optimistically
                  setMessages(prev => {
                    const lastIdx = prev.length - 1;
                    if (lastIdx >= 0 && prev[lastIdx].role === "assistant") {
                      const updated = [...prev];
                      updated[lastIdx] = { ...updated[lastIdx], content: assistantMessage };
                      return updated;
                    } else {
                      return [...prev, {
                        id: parsed.message_id || `temp-${Date.now()}`,
                        session_id: currentSessionId,
                        role: "assistant",
                        content: assistantMessage,
                        created_at: new Date().toISOString(),
                      }];
                    }
                  });
                }
                if (parsed.message_id) {
                  messageId = parsed.message_id;
                }
              } catch {
                // Ignore parse errors
              }
            }
          }
        }
      }

      // Reload messages to get the final saved version
      await loadMessages(currentSessionId);
      await loadUsage();
    } catch (err: any) {
      setError(err.message || "Failed to send message");
      // Remove optimistic assistant message on error
      setMessages(prev => prev.filter(m => m.role !== "assistant" || !m.id.startsWith("temp-")));
    } finally {
      setSending(false);
      setStreaming(false);
    }
  };

  const loadAvailableSlots = async () => {
    if (!bookingAstrologer || !bookingDate) return;
    setSlotsLoading(true);
    try {
      const response = await api.get(`/ai-chat/astrologers/${bookingAstrologer}/slots`, {
        headers: getAuthHeaders(),
        params: { date: bookingDate, duration_minutes: bookingDuration },
      });
      setAvailableSlots(response.data);
    } catch (err) {
      console.error("Failed to load slots:", err);
    } finally {
      setSlotsLoading(false);
    }
  };

  const handleBooking = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!bookingAstrologer || !bookingDate || !bookingTime) return;

    try {
      await api.post("/ai-chat/bookings", {
        astrologer_id: bookingAstrologer,
        astrologer_name: bookingAstrologer,
        astrologer_specialization: "Vedic Astrology",
        scheduled_at: `${bookingDate}T${bookingTime}:00`,
        duration_minutes: bookingDuration,
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
        price_cents: 5000,
        currency: "USD",
      }, { headers: getAuthHeaders() });

      setShowBooking(false);
      setBookingAstrologer("");
      setBookingDate("");
      setBookingTime("");
      setAvailableSlots([]);
      await loadUsage();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to create booking");
    }
  };

  const formatDate = (dateStr: string) => {
    return new Date(dateStr).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  const formatDateOnly = (dateStr: string) => {
    return new Date(dateStr).toLocaleDateString("en-US", {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  };

  if (loading && sessions.length === 0) {
    return (
      <div className="flex h-screen items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin" />
      </div>
    );
  }

  return (
    <div className="flex h-screen bg-background">
      {/* Sidebar */}
      <aside className={`fixed inset-y-0 left-0 z-40 w-72 transform transition-transform duration-200 lg:relative lg:translate-x-0 ${
        showSidebar ? "translate-x-0" : "-translate-x-full"
      } bg-card border-r border-border flex flex-col`}>
        <div className="flex items-center justify-between p-4 border-b border-border">
          <h2 className="text-lg font-semibold flex items-center gap-2">
            <MessageSquare className="w-5 h-5 text-brand-600" />
            {t("title")}
          </h2>
          <button
            onClick={() => setShowSidebar(!showSidebar)}
            className="lg:hidden p-2 rounded-md hover:bg-accent"
            aria-label="Toggle sidebar"
          >
            {showSidebar ? <XIcon className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>

        {/* Usage indicator */}
        {usage && (
          <div className="p-4 border-b border-border bg-muted/30">
            <div className="flex items-center justify-between text-sm mb-2">
              <span className="text-muted-foreground">{t("sessionLimit")} (Monthly)</span>
              <span className="font-medium">{usage.messages_this_month}/{usage.messages_limit}</span>
            </div>
            <div className="w-full h-2 bg-muted rounded-full overflow-hidden">
              <div
                className="h-full bg-brand-600 transition-all duration-300"
                style={{ width: `${Math.min(100, (usage.messages_this_month / usage.messages_limit) * 100)}%` }}
              />
            </div>
            <p className="text-xs text-muted-foreground mt-1">
              Tier: {usage.tier} • {usage.can_chat ? tCommon("active") : t("sessionLimit")}
            </p>
          </div>
        )}

        {/* Sessions list */}
        <div className="flex-1 overflow-y-auto p-3">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-medium text-muted-foreground uppercase tracking-wider">
              {t("chatHistory")}
            </h3>
            <button
              onClick={() => setShowNewSession(true)}
              className="p-2 rounded-md hover:bg-accent text-muted-foreground"
              aria-label="New conversation"
            >
              <Plus className="w-4 h-4" />
            </button>
          </div>

          {sessions.length === 0 ? (
            <div className="text-center py-8 text-muted-foreground">
              <MessageSquare className="w-12 h-12 mx-auto mb-2 opacity-30" />
              <p className="text-sm">{t("noChats")}</p>
              <p className="text-xs mt-1">{t("startNewChat")}</p>
            </div>
          ) : (
            <ul className="space-y-1">
              {sessions.map((session) => (
                <li key={session.id}>
                  <button
                    onClick={() => setCurrentSessionId(session.id)}
                    className={`w-full text-left p-3 rounded-lg transition-colors ${
                      currentSessionId === session.id
                        ? "bg-brand-50 text-brand-700"
                        : "hover:bg-accent text-foreground"
                    }`}
                  >
                    <div className="font-medium truncate mb-1">{session.title || t("newChat")}</div>
                    <div className="flex items-center gap-2 text-xs text-muted-foreground">
                      <span>{session.message_count} messages</span>
                      <span>•</span>
                      <span>{formatDateOnly(session.updated_at)}</span>
                    </div>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Footer actions */}
        <div className="p-3 border-t border-border space-y-2">
          <Link
            href="/marketplace"
            className="flex items-center gap-2 px-3 py-2 rounded-lg border border-border text-sm hover:bg-accent transition-colors"
          >
            <User className="w-4 h-4" />
            {t("bookAstrologer")}
          </Link>
          <button
            onClick={() => setShowBooking(true)}
            className="flex w-full items-center gap-2 px-3 py-2 rounded-lg border border-border text-sm hover:bg-accent transition-colors"
          >
            <Calendar className="w-4 h-4" />
            {t("bookAstrologer")}
          </button>
        </div>
      </aside>

      {/* Mobile sidebar overlay */}
      {showSidebar && (
        <div
          className="fixed inset-0 z-30 bg-black/50 lg:hidden"
          onClick={() => setShowSidebar(false)}
          aria-hidden="true"
        />
      )}

      {/* Main chat area */}
      <main className="flex-1 flex flex-col lg:ml-0 min-w-0">
        {/* Chat header */}
        <header className="flex items-center justify-between p-4 border-b border-border bg-background sticky top-0 z-10">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setShowSidebar(true)}
              className="lg:hidden p-2 rounded-md hover:bg-accent"
              aria-label="Open sidebar"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div>
              {currentSessionId ? (
                <>
                  <h1 className="font-semibold">
                    {sessions.find(s => s.id === currentSessionId)?.title || t("newChat")}
                  </h1>
                  <p className="text-xs text-muted-foreground">AI Vedic Astrologer • Streaming</p>
                </>
              ) : (
                <>
                  <h1 className="font-semibold">{t("title")}</h1>
                  <p className="text-xs text-muted-foreground">{t("startNewChat")}</p>
                </>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2">
            {usage && !usage.can_chat && (
              <span className="px-2 py-1 text-xs rounded-full bg-amber-100 text-amber-700">
                {t("sessionLimit")}
              </span>
            )}
            {currentSessionId && (
              <button
                onClick={() => deleteSession(currentSessionId)}
                className="p-2 rounded-md hover:bg-accent text-muted-foreground"
                aria-label="Delete conversation"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            )}
          </div>
        </header>

        {/* Messages area */}
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {currentSessionId ? (
            messages.length === 0 ? (
              <div className="flex flex-col items-center justify-center h-full text-center text-muted-foreground">
                <Bot className="w-16 h-16 mb-4 opacity-30" />
                <h3 className="text-lg font-medium mb-2">{t("title")}</h3>
                <p className="text-sm max-w-xs mb-4">
                  Ask me about your birth chart, planetary transits, dashas, yogas, or any Vedic astrology question.
                </p>
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <button className="p-2 rounded border border-border hover:bg-accent text-left">
                    "What does my Saturn return mean?"
                  </button>
                  <button className="p-2 rounded border border-border hover:bg-accent text-left">
                    "Explain my current dasha period"
                  </button>
                  <button className="p-2 rounded border border-border hover:bg-accent text-left">
                    "How will Jupiter transit affect me?"
                  </button>
                  <button className="p-2 rounded border border-border hover:bg-accent text-left">
                    "What yogas are in my chart?"
                  </button>
                </div>
              </div>
            ) : (
              <>
                {messages.map((message, index) => (
                  <div
                    key={message.id}
                    className={`flex gap-3 ${message.role === "user" ? "justify-end" : "justify-start"}`}
                  >
                    {message.role !== "user" && (
                      <div className="w-8 h-8 rounded-full bg-brand-100 flex items-center justify-center flex-shrink-0">
                        <Bot className="w-4 h-4 text-brand-600" />
                      </div>
                    )}
                    <div
                      className={`max-w-[70%] ${
                        message.role === "user" ? "order-2" : "order-1"
                      }`}
                    >
                      <div
                        className={`rounded-2xl px-4 py-2 ${
                          message.role === "user"
                            ? "bg-brand-600 text-white rounded-br-md"
                            : "bg-muted rounded-bl-md"
                        }`}
                      >
                        <p className="whitespace-pre-wrap">{message.content}</p>
                      </div>
                      <div className="flex items-center gap-2 mt-1 text-xs text-muted-foreground">
                        {message.role === "user" ? (
                          <User className="w-3 h-3" />
                        ) : (
                          <>
                            <Bot className="w-3 h-3" />
                            {message.model_used && <span>{message.model_used}</span>}
                            {message.tokens_used && (
                              <>
                                <span>•</span>
                                <span>{message.tokens_used} tokens</span>
                              </>
                            )}
                          </>
                        )}
                        <span>{formatDate(message.created_at)}</span>
                      </div>
                    </div>
                    {message.role === "user" && (
                      <div className="w-8 h-8 rounded-full bg-gray-200 flex items-center justify-center flex-shrink-0">
                        <User className="w-4 h-4 text-gray-600" />
                      </div>
                    )}
                  </div>
                ))}
                {streaming && (
                  <div className="flex gap-3 justify-start">
                    <div className="w-8 h-8 rounded-full bg-brand-100 flex items-center justify-center flex-shrink-0">
                      <Bot className="w-4 h-4 text-brand-600 animate-pulse" />
                    </div>
                    <div className="max-w-[70%]">
                      <div className="bg-muted rounded-2xl rounded-bl-md px-4 py-2">
                        <div className="flex gap-1">
                          <span className="w-2 h-2 rounded-full bg-brand-400 animate-bounce" style={{ animationDelay: "0ms" }} />
                          <span className="w-2 h-2 rounded-full bg-brand-400 animate-bounce" style={{ animationDelay: "150ms" }} />
                          <span className="w-2 h-2 rounded-full bg-brand-400 animate-bounce" style={{ animationDelay: "300ms" }} />
                        </div>
                      </div>
                    </div>
                  </div>
                )}
                <div ref={messagesEndRef} />
              </>
            )
          ) : (
            <div className="flex flex-col items-center justify-center h-full text-center text-muted-foreground">
              <MessageSquare className="w-16 h-16 mb-4 opacity-30" />
              <h3 className="text-lg font-medium mb-2">{t("title")}</h3>
              <p className="text-sm">{t("startNewChat")}</p>
            </div>
          )}
        </div>

        {/* Input area */}
        {currentSessionId && (
          <form onSubmit={handleSendMessage} className="p-4 border-t border-border bg-background">
            {error && (
              <div className="mb-3 p-3 rounded-lg bg-destructive/10 border border-destructive/20 text-destructive text-sm flex items-center gap-2">
                <AlertCircle className="w-4 h-4 flex-shrink-0" />
                <span>{error}</span>
                <button onClick={() => setError(null)} className="ml-auto text-destructive/60 hover:text-destructive">
                  <X className="w-4 h-4" />
                </button>
              </div>
            )}
            <div className="flex items-end gap-2">
              <textarea
                ref={textareaRef}
                value={newMessage}
                onChange={(e) => setNewMessage(e.target.value)}
                placeholder={usage?.can_chat ? t("messagePlaceholder") : t("upgradePlan")}
                disabled={sending || streaming || !usage?.can_chat}
                className="flex-1 min-h-[44px] max-h-[200px] px-4 py-3 border border-border rounded-xl resize-none focus:ring-2 focus:ring-brand-500 focus:border-transparent bg-background"
                rows={1}
                style={{ overflowY: "auto" }}
              />
              <button
                type="submit"
                disabled={!newMessage.trim() || sending || streaming || !usage?.can_chat}
                className="flex-shrink-0 p-3 rounded-xl bg-brand-600 text-white hover:bg-brand-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                aria-label="Send message"
              >
                {streaming ? (
                  <Loader2 className="w-5 h-5 animate-spin" />
                ) : (
                  <Send className="w-5 h-5" />
                )}
              </button>
            </div>
            <p className="text-xs text-muted-foreground mt-2 text-center">
              Powered by local LLM (Llama 3) • Your data stays private
            </p>
          </form>
        )}
      </main>

      {/* New Session Modal */}
      {showNewSession && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-background rounded-xl p-6 w-full max-w-md">
            <h3 className="text-lg font-semibold mb-4">{t("newChat")}</h3>
            <input
              type="text"
              value={newSessionTitle}
              onChange={(e) => setNewSessionTitle(e.target.value)}
              placeholder="Conversation title (optional)"
              className="w-full px-4 py-2 border border-border rounded-lg mb-4 focus:ring-2 focus:ring-brand-500"
              autoFocus
            />
            <div className="flex gap-2 justify-end">
              <button
                onClick={() => { setShowNewSession(false); setNewSessionTitle(""); }}
                className="px-4 py-2 border border-border rounded-lg hover:bg-accent"
              >
                {tCommon("cancel")}
              </button>
              <button
                onClick={createSession}
                disabled={!newSessionTitle.trim()}
                className="px-4 py-2 bg-brand-600 text-white rounded-lg hover:bg-brand-700 disabled:opacity-50"
              >
                {tCommon("create")}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Booking Modal */}
      {showBooking && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-background rounded-xl p-6 w-full max-w-lg max-h-[90vh] overflow-y-auto">
            <h3 className="text-lg font-semibold mb-4 flex items-center gap-2">
              <Calendar className="w-5 h-5" />
              {t("bookingModal")}
            </h3>
            <form onSubmit={handleBooking}>
              <div className="space-y-4 mb-4">
                <div>
                  <label className="block text-sm font-medium mb-1">{t("availableAstrologers")}</label>
                  <select
                    value={bookingAstrologer}
                    onChange={(e) => setBookingAstrologer(e.target.value)}
                    className="w-full px-4 py-2 border border-border rounded-lg focus:ring-2 focus:ring-brand-500"
                  >
                    <option value="">{tCommon("search")}...</option>
                    {ASTROLOGER_SPECIALIZATIONS.map((spec) => (
                      <option key={spec} value={spec.toLowerCase().replace(/\s+/g, "-")}>
                        {spec} Specialist
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">Date</label>
                  <input
                    type="date"
                    value={bookingDate}
                    onChange={(e) => { setBookingDate(e.target.value); loadAvailableSlots(); }}
                    min={new Date().toISOString().split("T")[0]}
                    className="w-full px-4 py-2 border border-border rounded-lg focus:ring-2 focus:ring-brand-500"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">{t("selectSlot")}</label>
                  {slotsLoading ? (
                    <div className="w-full px-4 py-2 border border-border rounded-lg bg-muted">
                      <Loader2 className="w-5 h-5 animate-spin mx-auto" />
                    </div>
                  ) : availableSlots.length > 0 ? (
                    <select
                      value={bookingTime}
                      onChange={(e) => setBookingTime(e.target.value)}
                      className="w-full px-4 py-2 border border-border rounded-lg focus:ring-2 focus:ring-brand-500"
                    >
                      <option value="">{t("selectSlot")}</option>
                      {availableSlots.map((slot) => (
                        <option key={slot} value={slot.slice(11, 16)}>
                          {new Date(slot).toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit" })}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <div className="w-full px-4 py-2 border border-border rounded-lg bg-muted text-muted-foreground text-sm">
                      {t("selectSlot")} {tCommon("first")}
                    </div>
                  )}
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">Duration</label>
                  <select
                    value={bookingDuration}
                    onChange={(e) => { setBookingDuration(Number(e.target.value)); loadAvailableSlots(); }}
                    className="w-full px-4 py-2 border border-border rounded-lg focus:ring-2 focus:ring-brand-500"
                  >
                    <option value={30}>30 minutes ($50)</option>
                    <option value={60}>60 minutes ($90)</option>
                    <option value={90}>90 minutes ($130)</option>
                  </select>
                </div>
              </div>
              <div className="flex gap-2 justify-end">
                <button
                  type="button"
                  onClick={() => { setShowBooking(false); setBookingAstrologer(""); setBookingDate(""); setBookingTime(""); setAvailableSlots([]); }}
                  className="px-4 py-2 border border-border rounded-lg hover:bg-accent"
                >
                  {tCommon("cancel")}
                </button>
                <button
                  type="submit"
                  disabled={!bookingAstrologer || !bookingDate || !bookingTime}
                  className="px-4 py-2 bg-brand-600 text-white rounded-lg hover:bg-brand-700 disabled:opacity-50"
                >
                  {t("confirmBooking")}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}