"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { isAuthenticated, getAuthHeaders } from "@/lib/auth";
import { api } from "@/lib/api";
import { useTranslations } from "next-intl";
import { ChevronLeft } from "lucide-react";

export default function NewChartPage() {
  const t = useTranslations("charts");
  const tCommon = useTranslations("common");
  const tAstrology = useTranslations("astrology");

  if (typeof window !== "undefined" && !isAuthenticated()) {
    window.location.href = `/${window.location.pathname.split("/")[1] || "en"}/auth/login`;
    return null;
  }

  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [formData, setFormData] = useState({
    name: "",
    birth_year: new Date().getFullYear().toString(),
    birth_month: (new Date().getMonth() + 1).toString(),
    birth_day: new Date().getDate().toString(),
    birth_hour: "6",
    birth_minute: "0",
    birth_second: "0",
    birth_latitude: "19.0760",
    birth_longitude: "72.8777",
    timezone: "Asia/Kolkata",
    ayanamsa: "lahiri",
    house_system: "placidus",
  });
  const [errors, setErrors] = useState<Record<string, string>>({});

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const validate = () => {
    const newErrors: Record<string, string> = {};
    if (!formData.name.trim()) newErrors.name = "Name is required";
    if (!formData.birth_year || parseInt(formData.birth_year) < 1900 || parseInt(formData.birth_year) > new Date().getFullYear()) {
      newErrors.birth_year = "Valid year is required";
    }
    if (!formData.birth_month || parseInt(formData.birth_month) < 1 || parseInt(formData.birth_month) > 12) {
      newErrors.birth_month = "Month must be 1-12";
    }
    if (!formData.birth_day || parseInt(formData.birth_day) < 1 || parseInt(formData.birth_day) > 31) {
      newErrors.birth_day = "Day must be 1-31";
    }
    if (parseFloat(formData.birth_latitude) < -90 || parseFloat(formData.birth_latitude) > 90) {
      newErrors.birth_latitude = "Latitude must be -90 to 90";
    }
    if (parseFloat(formData.birth_longitude) < -180 || parseFloat(formData.birth_longitude) > 180) {
      newErrors.birth_longitude = "Longitude must be -180 to 180";
    }
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validate()) return;

    setLoading(true);
    setError("");
    setSuccess("");

    try {
      const response = await api.post("/charts", {
        name: formData.name,
        birth_year: parseInt(formData.birth_year),
        birth_month: parseInt(formData.birth_month),
        birth_day: parseInt(formData.birth_day),
        birth_hour: parseFloat(formData.birth_hour),
        birth_minute: parseFloat(formData.birth_minute),
        birth_second: parseFloat(formData.birth_second),
        birth_latitude: parseFloat(formData.birth_latitude),
        birth_longitude: parseFloat(formData.birth_longitude),
        timezone: formData.timezone,
        ayanamsa: formData.ayanamsa,
        house_system: formData.house_system,
      }, { headers: getAuthHeaders() });

      setSuccess("Chart created successfully! Redirecting...");
      setTimeout(() => router.push(`/charts/${response.data.chart.id}`), 1500);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to create chart");
    } finally {
      setLoading(false);
    }
  };

  const ayanamsaOptions = [
    { value: "lahiri", label: tAstrology("ayanasmas.lahiri") },
    { value: "ramesh_bali", label: tAstrology("ayanasmas.raman") },
    { value: "krishnamurti", label: tAstrology("ayanasmas.krishnamurti") },
    { value: "chandrahari", label: "Chandrahari" },
    { value: "deyl", label: "Deyl" },
    { value: "fagan_brady", label: "Fagan-Bradley" },
    { value: "usha_shashi", label: "Usha Shashi" },
    { value: "jan_Ve_radhye", label: "Jan Vedhye" },
    { value: "tropical", label: tAstrology("ayanasmas.tropical") },
  ];

  const houseSystemOptions = [
    { value: "placidus", label: tAstrology("houseSystems.placidus") },
    { value: "whole_sign", label: tAstrology("houseSystems.wholeSign") },
    { value: "koch", label: tAstrology("houseSystems.koch") },
    { value: "equal", label: tAstrology("houseSystems.equal") },
    { value: "regiomontanus", label: tAstrology("houseSystems.regiomontanus") },
    { value: "porphyry", label: tAstrology("houseSystems.porphyrius") },
    { value: "campanus", label: tAstrology("houseSystems.campanus") },
    { value: "alchemy", label: tAstrology("houseSystems.alchemy") },
    { value: "morinus", label: tAstrology("houseSystems.morinus") },
    { value: "axum", label: "Axum" },
  ];

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <div className="mb-8">
        <Link href="/charts" className="text-indigo-600 hover:text-indigo-800 mb-4 inline-block flex items-center gap-1">
          <ChevronLeft className="w-4 h-4" /> {tCommon("back")}
        </Link>
        <h1 className="text-3xl font-bold text-gray-900">{t("createNew")}</h1>
        <p className="text-gray-600 mt-2">Enter birth details to calculate your Vedic astrology chart</p>
      </div>

      {error && (
        <div className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg text-red-700">
          {error}
        </div>
      )}

      {success && (
        <div className="mb-6 p-4 bg-green-50 border border-green-200 rounded-lg text-green-700">
          {success}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-8">
        {/* Personal Information */}
        <div className="bg-white border border-gray-200 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-gray-900 mb-4">Personal Information</h2>
          <div className="space-y-4">
            <div>
              <label htmlFor="name" className="block text-sm font-medium text-gray-700 mb-1">{t("chartType")} *</label>
              <input
                type="text"
                id="name"
                name="name"
                value={formData.name}
                onChange={handleChange}
                placeholder="e.g. My Birth Chart"
                className={`w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 ${errors.name ? 'border-red-500' : 'border-gray-300'}`}
              />
              {errors.name && <p className="mt-1 text-sm text-red-600">{errors.name}</p>}
            </div>
          </div>
        </div>

        {/* Birth Date & Time */}
        <div className="bg-white border border-gray-200 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-gray-900 mb-4">{t("birthDate")} &amp; {t("birthTime")}</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label htmlFor="birth_year" className="block text-sm font-medium text-gray-700 mb-1">{t("birthDate")} (Year) *</label>
              <input
                type="number"
                id="birth_year"
                name="birth_year"
                value={formData.birth_year}
                onChange={handleChange}
                min="1900"
                max="2100"
                className={`w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 ${errors.birth_year ? 'border-red-500' : 'border-gray-300'}`}
              />
              {errors.birth_year && <p className="mt-1 text-sm text-red-600">{errors.birth_year}</p>}
            </div>
            <div>
              <label htmlFor="birth_month" className="block text-sm font-medium text-gray-700 mb-1">{t("birthDate")} (Month) *</label>
              <input
                type="number"
                id="birth_month"
                name="birth_month"
                value={formData.birth_month}
                onChange={handleChange}
                min="1"
                max="12"
                className={`w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 ${errors.birth_month ? 'border-red-500' : 'border-gray-300'}`}
              />
              {errors.birth_month && <p className="mt-1 text-sm text-red-600">{errors.birth_month}</p>}
            </div>
            <div>
              <label htmlFor="birth_day" className="block text-sm font-medium text-gray-700 mb-1">{t("birthDate")} (Day) *</label>
              <input
                type="number"
                id="birth_day"
                name="birth_day"
                value={formData.birth_day}
                onChange={handleChange}
                min="1"
                max="31"
                className={`w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 ${errors.birth_day ? 'border-red-500' : 'border-gray-300'}`}
              />
              {errors.birth_day && <p className="mt-1 text-sm text-red-600">{errors.birth_day}</p>}
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mt-4">
            <div>
              <label htmlFor="birth_hour" className="block text-sm font-medium text-gray-700 mb-1">{t("birthTime")} (Hour 0-23)</label>
              <input
                type="number"
                id="birth_hour"
                name="birth_hour"
                value={formData.birth_hour}
                onChange={handleChange}
                min="0"
                max="23"
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
              />
            </div>
            <div>
              <label htmlFor="birth_minute" className="block text-sm font-medium text-gray-700 mb-1">{t("birthTime")} (Minute 0-59)</label>
              <input
                type="number"
                id="birth_minute"
                name="birth_minute"
                value={formData.birth_minute}
                onChange={handleChange}
                min="0"
                max="59"
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
              />
            </div>
            <div>
              <label htmlFor="birth_second" className="block text-sm font-medium text-gray-700 mb-1">{t("birthTime")} (Second 0-59)</label>
              <input
                type="number"
                id="birth_second"
                name="birth_second"
                value={formData.birth_second}
                onChange={handleChange}
                min="0"
                max="59"
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
              />
            </div>
          </div>
        </div>

        {/* Birth Location */}
        <div className="bg-white border border-gray-200 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-gray-900 mb-4">{t("birthPlace")}</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label htmlFor="birth_latitude" className="block text-sm font-medium text-gray-700 mb-1">{t("latitude")} (-90 to 90)</label>
              <input
                type="number"
                step="0.0001"
                id="birth_latitude"
                name="birth_latitude"
                value={formData.birth_latitude}
                onChange={handleChange}
                className={`w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 ${errors.birth_latitude ? 'border-red-500' : 'border-gray-300'}`}
              />
              <p className="mt-1 text-xs text-gray-500">North: positive, South: negative. Mumbai: 19.0760</p>
              {errors.birth_latitude && <p className="mt-1 text-sm text-red-600">{errors.birth_latitude}</p>}
            </div>
            <div>
              <label htmlFor="birth_longitude" className="block text-sm font-medium text-gray-700 mb-1">{t("longitude")} (-180 to 180)</label>
              <input
                type="number"
                step="0.0001"
                id="birth_longitude"
                name="birth_longitude"
                value={formData.birth_longitude}
                onChange={handleChange}
                className={`w-full px-4 py-2 border rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 ${errors.birth_longitude ? 'border-red-500' : 'border-gray-300'}`}
              />
              <p className="mt-1 text-xs text-gray-500">East: positive, West: negative. Mumbai: 72.8777</p>
              {errors.birth_longitude && <p className="mt-1 text-sm text-red-600">{errors.birth_longitude}</p>}
            </div>
          </div>
        </div>

        {/* Timezone */}
        <div className="bg-white border border-gray-200 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-gray-900 mb-4">{t("timezone")}</h2>
          <div>
            <label htmlFor="timezone" className="block text-sm font-medium text-gray-700 mb-1">{t("timezone")}</label>
            <input
              type="text"
              id="timezone"
              name="timezone"
              value={formData.timezone}
              onChange={handleChange}
              placeholder="e.g. Asia/Kolkata, America/New_York"
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
            />
            <p className="mt-1 text-xs text-gray-500">IANA timezone format</p>
          </div>
        </div>

        {/* Calculation Parameters */}
        <div className="bg-white border border-gray-200 rounded-lg p-6">
          <h2 className="text-xl font-semibold text-gray-900 mb-4">Calculation Parameters</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label htmlFor="ayanamsa" className="block text-sm font-medium text-gray-700 mb-1">{t("ayanamsa")}</label>
              <select
                id="ayanamsa"
                name="ayanamsa"
                value={formData.ayanamsa}
                onChange={handleChange}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
              >
                {ayanamsaOptions.map((opt) => (
                  <option key={opt.value} value={opt.value}>{opt.label}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="house_system" className="block text-sm font-medium text-gray-700 mb-1">{t("houseSystem")}</label>
              <select
                id="house_system"
                name="house_system"
                value={formData.house_system}
                onChange={handleChange}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
              >
                {houseSystemOptions.map((opt) => (
                  <option key={opt.value} value={opt.value}>{opt.label}</option>
                ))}
              </select>
            </div>
          </div>
        </div>

        {/* Submit */}
        <div className="flex justify-end gap-4">
          <Link href="/charts">
            <button type="button" className="px-6 py-3 border border-gray-300 rounded-lg text-gray-700 hover:bg-gray-50 transition-colors">
              {tCommon("cancel")}
            </button>
          </Link>
          <button
            type="submit"
            disabled={loading}
            className="px-6 py-3 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {loading ? "Creating..." : t("createNew")}
          </button>
        </div>
      </form>
    </div>
  );
}