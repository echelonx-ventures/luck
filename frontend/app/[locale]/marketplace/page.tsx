"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { isAuthenticated, getAuthHeaders } from "@/lib/auth";
import { Loader2, Star, MapPin, Clock, Calendar, ArrowRight, CheckCircle, AlertTriangle, User, Search, Filter, ChevronDown, ChevronUp } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

interface Astrologer {
  id: string;
  name: string;
  specialization: string[];
  experience_years: number;
  rating: number;
  review_count: number;
  hourly_rate_cents: number;
  currency: string;
  languages: string[];
  timezone: string;
  bio: string;
  avatar_url?: string;
  is_available: boolean;
  next_available_slot?: string;
}

interface Booking {
  id: string;
  astrologer_id: string;
  astrologer_name: string;
  scheduled_at: string;
  duration_minutes: number;
  status: string;
  price_cents: number;
}

const SPECIALIZATIONS = [
  "Vedic Astrology",
  "Nadi Astrology",
  "Prashna (Horary)",
  "Medical Astrology",
  "Financial Astrology",
  "Relationship Astrology",
  "Career Guidance",
  "Muhurta (Electional)",
];

const LANGUAGES = [
  "English",
  "Hindi",
  "Sanskrit",
  "Tamil",
  "Telugu",
  "Kannada",
  "Malayalam",
  "Marathi",
  "Gujarati",
  "Bengali",
];

export default function MarketplacePage() {
  const t = useTranslations("marketplace");
  const tCommon = useTranslations("common");
  const router = useRouter();

  if (typeof window !== "undefined" && !isAuthenticated()) {
    window.location.href = `/${window.location.pathname.split("/")[1] || "en"}/auth/login`;
    return null;
  }

  const [astrologers, setAstrologers] = useState<Astrologer[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedSpecializations, setSelectedSpecializations] = useState<string[]>([]);
  const [selectedLanguages, setSelectedLanguages] = useState<string[]>([]);
  const [minRating, setMinRating] = useState(0);
  const [maxPrice, setMaxPrice] = useState(500);
  const [showFilters, setShowFilters] = useState(false);
  const [bookingAstrologer, setBookingAstrologer] = useState<Astrologer | null>(null);
  const [bookingDate, setBookingDate] = useState("");
  const [bookingTime, setBookingTime] = useState("");
  const [bookingDuration, setBookingDuration] = useState(60);
  const [availableSlots, setAvailableSlots] = useState<string[]>([]);
  const [slotsLoading, setSlotsLoading] = useState(false);
  const [bookingLoading, setBookingLoading] = useState(false);
  const [myBookings, setMyBookings] = useState<Booking[]>([]);
  const [showMyBookings, setShowMyBookings] = useState(false);
  const [bookingsLoading, setBookingsLoading] = useState(false);

  useEffect(() => {
    loadAstrologers();
    loadMyBookings();
  }, []);

  const loadAstrologers = async () => {
    setLoading(true);
    try {
      const response = await api.get("/marketplace/astrologers", { headers: getAuthHeaders() });
      setAstrologers(response.data.items || []);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to load astrologers");
    } finally {
      setLoading(false);
    }
  };

  const loadMyBookings = async () => {
    setBookingsLoading(true);
    try {
      const response = await api.get("/ai-chat/bookings", { headers: getAuthHeaders() });
      setMyBookings(response.data.items || []);
    } catch (err) {
      console.error("Failed to load bookings:", err);
    } finally {
      setBookingsLoading(false);
    }
  };

  const loadAvailableSlots = async () => {
    if (!bookingAstrologer || !bookingDate) return;
    setSlotsLoading(true);
    try {
      const response = await api.get(`/ai-chat/astrologers/${bookingAstrologer.id}/slots`, {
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

    setBookingLoading(true);
    try {
      await api.post("/ai-chat/bookings", {
        astrologer_id: bookingAstrologer.id,
        astrologer_name: bookingAstrologer.name,
        astrologer_specialization: bookingAstrologer.specialization[0] || "Vedic Astrology",
        scheduled_at: `${bookingDate}T${bookingTime}:00`,
        duration_minutes: bookingDuration,
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
        price_cents: bookingAstrologer.hourly_rate_cents * (bookingDuration / 60),
        currency: bookingAstrologer.currency,
      }, { headers: getAuthHeaders() });

      closeBookingModal();
      await loadMyBookings();
      setShowMyBookings(true);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to create booking");
    } finally {
      setBookingLoading(false);
    }
  };

  const openBookingModal = (astrologer: Astrologer) => {
    setBookingAstrologer(astrologer);
    setBookingDate("");
    setBookingTime("");
    setAvailableSlots([]);
  };

  const closeBookingModal = () => {
    setBookingAstrologer(null);
    setBookingDate("");
    setBookingTime("");
    setAvailableSlots([]);
    setError(null);
  };

  const cancelBooking = async (bookingId: string) => {
    try {
      await api.delete(`/ai-chat/bookings/${bookingId}`, { headers: getAuthHeaders() });
      await loadMyBookings();
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to cancel booking");
    }
  };

  const filteredAstrologers = astrologers.filter((astrologer) => {
    const matchesSearch = astrologer.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      astrologer.specialization.some(s => s.toLowerCase().includes(searchQuery.toLowerCase())) ||
      astrologer.bio.toLowerCase().includes(searchQuery.toLowerCase());

    const matchesSpecialization = selectedSpecializations.length === 0 ||
      selectedSpecializations.some(s => astrologer.specialization.includes(s));

    const matchesLanguage = selectedLanguages.length === 0 ||
      selectedLanguages.some(l => astrologer.languages.includes(l));

    const matchesRating = astrologer.rating >= minRating;

    const matchesPrice = (astrologer.hourly_rate_cents / 100) <= maxPrice;

    return matchesSearch && matchesSpecialization && matchesLanguage && matchesRating && matchesPrice;
  });

  const formatPrice = (cents: number, currency: string) => {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: currency,
      minimumFractionDigits: 0,
      maximumFractionDigits: 0,
    }).format(cents / 100);
  };

  const formatDateTime = (dateStr: string) => {
    return new Date(dateStr).toLocaleString("en-US", {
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

  const getStatusColor = (status: string) => {
    switch (status) {
      case "confirmed": return "bg-green-100 text-green-700";
      case "pending": return "bg-amber-100 text-amber-700";
      case "completed": return "bg-blue-100 text-blue-700";
      case "cancelled": return "bg-red-100 text-red-700";
      default: return "bg-gray-100 text-gray-700";
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case "confirmed": return <CheckCircle className="w-3 h-3" />;
      case "pending": return <Clock className="w-3 h-3" />;
      case "completed": return <CheckCircle className="w-3 h-3" />;
      case "cancelled": return <AlertTriangle className="w-3 h-3" />;
      default: return <Clock className="w-3 h-3" />;
    }
  };

  if (loading && astrologers.length === 0) {
    return (
      <div className="flex items-center justify-center py-20">
        <Loader2 className="w-8 h-8 animate-spin" />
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
            Connect with certified Vedic astrologers for personalized consultations
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowFilters(!showFilters)}
            className="inline-flex items-center gap-2 px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium hover:bg-gray-50 transition-colors"
          >
            <Filter className="w-4 h-4" />
            {t("filters")}
            {(selectedSpecializations.length + selectedLanguages.length + (minRating > 0 ? 1 : 0) + (maxPrice < 500 ? 1 : 0)) > 0 && (
              <span className="px-2 py-0.5 text-xs bg-brand-100 text-brand-700 rounded-full">
                {selectedSpecializations.length + selectedLanguages.length + (minRating > 0 ? 1 : 0) + (maxPrice < 500 ? 1 : 0)}
              </span>
            )}
          </button>
          <button
            onClick={() => setShowMyBookings(!showMyBookings)}
            className="inline-flex items-center gap-2 px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium hover:bg-gray-50 transition-colors"
          >
            <Calendar className="w-4 h-4" />
            {t("myBookings")}
            {myBookings.length > 0 && (
              <span className="px-2 py-0.5 text-xs bg-brand-100 text-brand-700 rounded-full">
                {myBookings.length}
              </span>
            )}
          </button>
        </div>
      </div>

      {/* Filters Panel */}
      {showFilters && (
        <div className="rounded-xl border p-6 bg-muted/30 space-y-6">
          <div className="flex items-center justify-between">
            <h3 className="text-lg font-semibold">{t("filters")}</h3>
            <button
              onClick={() => {
                setSelectedSpecializations([]);
                setSelectedLanguages([]);
                setMinRating(0);
                setMaxPrice(500);
              }}
              className="text-sm text-brand-600 hover:underline"
            >
              Clear All
            </button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {/* Search */}
            <div className="lg:col-span-2">
              <label className="block text-sm font-medium mb-1">{t("searchAstrologers")}</label>
              <div className="relative">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search by name, specialization, or bio..."
                  className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand-500"
                />
              </div>
            </div>

            {/* Specializations */}
            <div>
              <label className="block text-sm font-medium mb-1">{t("specialization")}</label>
              <div className="space-y-1 max-h-48 overflow-y-auto">
                {SPECIALIZATIONS.map((spec) => (
                  <label key={spec} className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={selectedSpecializations.includes(spec)}
                      onChange={(e) => setSelectedSpecializations(
                        e.target.checked
                          ? [...selectedSpecializations, spec]
                          : selectedSpecializations.filter(s => s !== spec)
                      )}
                      className="rounded border-gray-300 text-brand-600 focus:ring-brand-500"
                    />
                    <span className="text-sm">{spec}</span>
                  </label>
                ))}
              </div>
            </div>

            {/* Languages */}
            <div>
              <label className="block text-sm font-medium mb-1">{t("language")}</label>
              <div className="space-y-1 max-h-48 overflow-y-auto">
                {LANGUAGES.map((lang) => (
                  <label key={lang} className="flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={selectedLanguages.includes(lang)}
                      onChange={(e) => setSelectedLanguages(
                        e.target.checked
                          ? [...selectedLanguages, lang]
                          : selectedLanguages.filter(l => l !== lang)
                      )}
                      className="rounded border-gray-300 text-brand-600 focus:ring-brand-500"
                    />
                    <span className="text-sm">{lang}</span>
                  </label>
                ))}
              </div>
            </div>

            {/* Rating & Price */}
            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium mb-1">Minimum Rating: {minRating > 0 ? `${minRating}+` : "Any"}</label>
                <input
                  type="range"
                  min="0"
                  max="5"
                  step="0.5"
                  value={minRating}
                  onChange={(e) => setMinRating(Number(e.target.value))}
                  className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-brand-600"
                />
              </div>
              <div>
                <label className="block text-sm font-medium mb-1">Max Hourly Rate: ${maxPrice}</label>
                <input
                  type="range"
                  min="50"
                  max="500"
                  step="50"
                  value={maxPrice}
                  onChange={(e) => setMaxPrice(Number(e.target.value))}
                  className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-brand-600"
                />
              </div>
            </div>
          </div>
        </div>
      )}

      {/* My Bookings Panel */}
      {showMyBookings && (
        <div className="rounded-xl border p-6 bg-muted/30">
          <h3 className="text-lg font-semibold mb-4 flex items-center gap-2">
            <Calendar className="w-5 h-5" />
            {t("myBookings")}
          </h3>
          {bookingsLoading ? (
            <div className="flex justify-center py-8">
              <Loader2 className="w-6 h-6 animate-spin" />
            </div>
          ) : myBookings.length === 0 ? (
            <div className="text-center py-8 text-muted-foreground">
              <Calendar className="w-12 h-12 mx-auto mb-2 opacity-30" />
              <p>No upcoming bookings</p>
              <p className="text-sm mt-1">Book a consultation with an astrologer to see it here</p>
            </div>
          ) : (
            <div className="space-y-3">
              {myBookings
                .filter(b => b.status !== "cancelled" && new Date(b.scheduled_at) > new Date())
                .sort((a, b) => new Date(a.scheduled_at).getTime() - new Date(b.scheduled_at).getTime())
                .map((booking) => (
                  <div key={booking.id} className="flex items-center justify-between p-4 bg-white rounded-lg border">
                    <div className="flex items-center gap-4">
                      <div className="w-12 h-12 rounded-full bg-brand-100 flex items-center justify-center">
                        <User className="w-6 h-6 text-brand-600" />
                      </div>
                      <div>
                        <p className="font-medium">{booking.astrologer_name}</p>
                        <p className="text-sm text-muted-foreground">{formatDateTime(booking.scheduled_at)} • {booking.duration_minutes} min</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className={`inline-flex items-center gap-1 px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(booking.status)}`}>
                        {getStatusIcon(booking.status)}
                        {booking.status.charAt(0).toUpperCase() + booking.status.slice(1)}
                      </span>
                      {booking.status !== "completed" && booking.status !== "cancelled" && (
                        <button
                          onClick={() => cancelBooking(booking.id)}
                          className="text-sm text-red-600 hover:underline"
                        >
                          Cancel
                        </button>
                      )}
                    </div>
                  </div>
                ))}
            </div>
          )}
        </div>
      )}

      {/* Astrologers Grid */}
      <section>
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-2xl font-bold">
            {t("availableAstrologers")} ({filteredAstrologers.length})
          </h2>
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <span>Sort by:</span>
            <select className="px-3 py-1 border border-gray-300 rounded-lg text-sm">
              <option value="rating">Highest Rated</option>
              <option value="price_low">Price: Low to High</option>
              <option value="price_high">Price: High to Low</option>
              <option value="experience">Most Experienced</option>
              <option value="availability">Available Soonest</option>
            </select>
          </div>
        </div>

        {error && (
          <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg text-red-700 flex items-center justify-between">
            <span>{error}</span>
            <button onClick={() => setError(null)} className="text-red-500 hover:text-red-700">
              <AlertTriangle className="w-5 h-5" />
            </button>
          </div>
        )}

        {filteredAstrologers.length === 0 ? (
          <div className="text-center py-16">
            <User className="w-16 h-16 mx-auto mb-4 text-muted-foreground/30" />
            <h3 className="text-lg font-semibold mb-2">{t("noAstrologers")}</h3>
            <p className="text-muted-foreground mb-4">{t("adjustFilters")}</p>
            <button
              onClick={() => {
                setSearchQuery("");
                setSelectedSpecializations([]);
                setSelectedLanguages([]);
                setMinRating(0);
                setMaxPrice(500);
              }}
              className="px-4 py-2 text-brand-600 hover:underline"
            >
              Clear all filters
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {filteredAstrologers.map((astrologer) => (
              <div key={astrologer.id} className="rounded-xl border bg-white overflow-hidden hover:shadow-lg transition-shadow">
                <div className="relative h-40 bg-gradient-to-br from-brand-100 to-indigo-100">
                  {astrologer.avatar_url ? (
                    <img
                      src={astrologer.avatar_url}
                      alt={astrologer.name}
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <div className="w-full h-full flex items-center justify-center">
                      <User className="w-16 h-16 text-brand-300" />
                    </div>
                  )}
                  <div className="absolute bottom-0 left-0 right-0 px-4 py-2 bg-gradient-to-t from-black/60 to-transparent">
                    <div className="flex items-center justify-between">
                      <span className="text-white text-sm font-medium">
                        {astrologer.is_available ? (
                          <span className="flex items-center gap-1 bg-green-500/90 px-2 py-1 rounded-full">
                            <span className="w-1.5 h-1.5 rounded-full bg-white" />
                            Available Now
                          </span>
                        ) : (
                          <span className="flex items-center gap-1 bg-amber-500/90 px-2 py-1 rounded-full">
                            <Clock className="w-3 h-3" />
                            {astrologer.next_available_slot
                              ? `Next: ${formatDateOnly(astrologer.next_available_slot)}`
                              : "Check Availability"}
                          </span>
                        )}
                      </span>
                      <span className="text-white font-bold text-lg">
                        {formatPrice(astrologer.hourly_rate_cents, astrologer.currency)}/hr
                      </span>
                    </div>
                  </div>
                </div>

                <div className="p-5 space-y-4">
                  <div>
                    <h3 className="text-lg font-semibold">{astrologer.name}</h3>
                    <p className="text-sm text-muted-foreground mt-0.5">{astrologer.experience_years}+ {t("yearsExperience")}</p>
                  </div>

                  <div className="flex items-center gap-3">
                    <div className="flex items-center gap-1">
                      <Star className="w-4 h-4 fill-yellow-400 text-yellow-400" />
                      <span className="font-medium">{astrologer.rating.toFixed(1)}</span>
                      <span className="text-sm text-muted-foreground">({astrologer.review_count})</span>
                    </div>
                    <span className="text-muted-foreground">•</span>
                    <div className="flex items-center gap-1 text-sm text-muted-foreground">
                      <MapPin className="w-3 h-3" />
                      <span>{astrologer.timezone}</span>
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-1">
                    {astrologer.specialization.slice(0, 3).map((spec) => (
                      <span key={spec} className="px-2 py-0.5 text-xs bg-brand-50 text-brand-700 rounded-full">
                        {spec}
                      </span>
                    ))}
                    {astrologer.specialization.length > 3 && (
                      <span className="px-2 py-0.5 text-xs bg-gray-100 text-gray-600 rounded-full">
                        +{astrologer.specialization.length - 3} more
                      </span>
                    )}
                  </div>

                  <div className="flex flex-wrap gap-1">
                    {astrologer.languages.slice(0, 4).map((lang) => (
                      <span key={lang} className="px-2 py-0.5 text-xs bg-gray-50 text-gray-600 rounded-full border">
                        {lang}
                      </span>
                    ))}
                    {astrologer.languages.length > 4 && (
                      <span className="px-2 py-0.5 text-xs bg-gray-100 text-gray-500 rounded-full">
                        +{astrologer.languages.length - 4}
                      </span>
                    )}
                  </div>

                  <p className="text-sm text-muted-foreground line-clamp-3">{astrologer.bio}</p>

                  <button
                    onClick={() => openBookingModal(astrologer)}
                    disabled={!astrologer.is_available}
                    className="w-full py-2.5 rounded-lg bg-brand-600 text-white font-medium hover:bg-brand-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
                  >
                    <Calendar className="w-4 h-4" />
                    {astrologer.is_available ? t("bookNow") : t("viewProfile")}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Booking Modal */}
      {bookingAstrologer && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-background rounded-xl p-6 w-full max-w-lg max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold">{t("bookingModal")}</h3>
              <button onClick={closeBookingModal} className="p-2 hover:bg-accent rounded-lg">
                <AlertTriangle className="w-5 h-5" />
              </button>
            </div>

            <div className="mb-4 p-4 bg-brand-50 rounded-lg">
              <div className="flex items-center gap-3">
                <div className="w-12 h-12 rounded-full bg-brand-100 flex items-center justify-center">
                  <User className="w-6 h-6 text-brand-600" />
                </div>
                <div>
                  <p className="font-semibold">{bookingAstrologer.name}</p>
                  <p className="text-sm text-muted-foreground">{bookingAstrologer.specialization[0]}</p>
                  <p className="text-sm text-brand-600 font-medium">
                    {formatPrice(bookingAstrologer.hourly_rate_cents, bookingAstrologer.currency)}/hr
                  </p>
                </div>
              </div>
            </div>

            <form onSubmit={handleBooking}>
              <div className="space-y-4 mb-6">
                <div>
                  <label className="block text-sm font-medium mb-1">Date</label>
                  <input
                    type="date"
                    value={bookingDate}
                    onChange={(e) => { setBookingDate(e.target.value); loadAvailableSlots(); }}
                    min={new Date().toISOString().split("T")[0]}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand-500"
                    required
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">{t("selectSlot")}</label>
                  {slotsLoading ? (
                    <div className="w-full px-4 py-2 border border-gray-300 rounded-lg bg-muted">
                      <Loader2 className="w-5 h-5 animate-spin mx-auto" />
                    </div>
                  ) : availableSlots.length > 0 ? (
                    <select
                      value={bookingTime}
                      onChange={(e) => setBookingTime(e.target.value)}
                      className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand-500"
                      required
                    >
                      <option value="">{t("selectSlot")}</option>
                      {availableSlots.map((slot) => (
                        <option key={slot} value={slot.slice(11, 16)}>
                          {new Date(slot).toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit" })}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <div className="w-full px-4 py-2 border border-gray-300 rounded-lg bg-muted text-muted-foreground text-sm">
                      No available slots. Select a date first.
                    </div>
                  )}
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">Duration</label>
                  <select
                    value={bookingDuration}
                    onChange={(e) => { setBookingDuration(Number(e.target.value)); loadAvailableSlots(); }}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand-500"
                  >
                    <option value={30}>30 minutes ({formatPrice(bookingAstrologer.hourly_rate_cents / 2, bookingAstrologer.currency)})</option>
                    <option value={60}>60 minutes ({formatPrice(bookingAstrologer.hourly_rate_cents, bookingAstrologer.currency)})</option>
                    <option value={90}>90 minutes ({formatPrice(bookingAstrologer.hourly_rate_cents * 1.5, bookingAstrologer.currency)})</option>
                  </select>
                </div>
              </div>

              <div className="flex gap-3">
                <button
                  type="button"
                  onClick={closeBookingModal}
                  className="flex-1 px-4 py-2 border border-gray-300 rounded-lg hover:bg-accent"
                >
                  {tCommon("cancel")}
                </button>
                <button
                  type="submit"
                  disabled={!bookingDate || !bookingTime || bookingLoading}
                  className="flex-1 px-4 py-2 bg-brand-600 text-white rounded-lg hover:bg-brand-700 disabled:opacity-50"
                >
                  {bookingLoading ? (
                    <span className="flex items-center justify-center gap-2">
                      <Loader2 className="w-4 h-4 animate-spin" />
                      Booking...
                    </span>
                  ) : (
                    t("confirmBooking")
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}