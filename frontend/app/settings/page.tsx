"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { isAuthenticated, getAuthHeaders } from "@/lib/auth";
import { Loader2, User, Mail, Lock, Bell, Globe, Shield, Save, AlertCircle, CheckCircle, X, Eye, EyeOff } from "lucide-react";

interface UserProfile {
  id: string;
  email: string;
  name: string;
  role: string;
  is_active: boolean;
  language: string;
  notifications_enabled: boolean;
  two_fa_enabled: boolean;
}

interface NotificationSettings {
  email_chart_ready: boolean;
  email_prediction_ready: boolean;
  email_report_ready: boolean;
  email_marketing: boolean;
  push_chart_ready: boolean;
  push_prediction_ready: boolean;
}

const LANGUAGES = [
  { code: "en", name: "English" },
  { code: "hi", name: "Hindi (हिंदी)" },
  { code: "sa", name: "Sanskrit (संस्कृत)" },
  { code: "te", name: "Telugu (తెలుగు)" },
  { code: "ta", name: "Tamil (தமிழ்)" },
  { code: "kn", name: "Kannada (ಕನ್ನಡ)" },
  { code: "ml", name: "Malayalam (മലയാളം)" },
  { code: "mr", name: "Marathi (मराठी)" },
  { code: "gu", name: "Gujarati (ગુજરાતી)" },
  { code: "bn", name: "Bengali (বাংলা)" },
];

export default function SettingsPage() {
  const router = useRouter();

  if (typeof window !== "undefined" && !isAuthenticated()) {
    window.location.href = "/auth/login";
    return null;
  }

  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [notifications, setNotifications] = useState<NotificationSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const [passwordData, setPasswordData] = useState({
    current_password: "",
    new_password: "",
    confirm_password: "",
  });
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [deletePassword, setDeletePassword] = useState("");

  useEffect(() => {
    loadProfile();
    loadNotifications();
  }, []);

  const loadProfile = async () => {
    try {
      const response = await api.get("/auth/me", { headers: getAuthHeaders() });
      setProfile({
        id: response.data.id.toString(),
        email: response.data.email,
        name: response.data.name,
        role: response.data.role,
        is_active: response.data.is_active,
        language: response.data.language || "en",
        notifications_enabled: response.data.notifications_enabled ?? true,
        two_fa_enabled: response.data.two_fa_enabled ?? false,
      });
    } catch (err) {
      console.error("Failed to load profile:", err);
    }
  };

  const loadNotifications = async () => {
    try {
      const response = await api.get("/notifications/settings", { headers: getAuthHeaders() });
      setNotifications(response.data);
    } catch (err) {
      // Notifications settings endpoint might not exist yet
      setNotifications({
        email_chart_ready: true,
        email_prediction_ready: true,
        email_report_ready: true,
        email_marketing: false,
        push_chart_ready: true,
        push_prediction_ready: true,
      });
    } finally {
      setLoading(false);
    }
  };

  const handleProfileUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profile) return;
    setSaving("profile");
    setError(null);
    try {
      await api.patch("/auth/me", {
        name: profile.name,
        language: profile.language,
      }, { headers: getAuthHeaders() });
      setSuccess("Profile updated successfully");
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to update profile");
    } finally {
      setSaving(null);
    }
  };

  const handleNotificationUpdate = async () => {
    if (!notifications) return;
    setSaving("notifications");
    setError(null);
    try {
      await api.patch("/notifications/settings", notifications, { headers: getAuthHeaders() });
      setSuccess("Notification preferences updated");
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to update notifications");
    } finally {
      setSaving(null);
    }
  };

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    if (passwordData.new_password !== passwordData.confirm_password) {
      setError("New passwords do not match");
      return;
    }
    if (passwordData.new_password.length < 12) {
      setError("Password must be at least 12 characters");
      return;
    }
    setSaving("password");
    setError(null);
    try {
      await api.put("/auth/password", {
        old_password: passwordData.current_password,
        new_password: passwordData.new_password,
      }, { headers: getAuthHeaders() });
      setSuccess("Password changed successfully");
      setPasswordData({ current_password: "", new_password: "", confirm_password: "" });
      setShowPassword(false);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to change password");
    } finally {
      setSaving(null);
    }
  };

  const handleDeleteAccount = async () => {
    if (!deletePassword) {
      setError("Please enter your password to confirm");
      return;
    }
    setSaving("delete");
    setError(null);
    try {
      await api.delete("/auth/account", {
        headers: getAuthHeaders(),
        data: { password: deletePassword },
      });
      // Clear auth and redirect
      localStorage.removeItem("luck_token");
      window.location.href = "/auth/login";
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to delete account");
    } finally {
      setSaving(null);
    }
  };

  const handle2FAToggle = async () => {
    // TODO: Implement 2FA setup/verification flow
    setError("2FA setup coming soon");
  };

  const formatDate = (dateStr: string | null) => {
    if (!dateStr) return "—";
    return new Date(dateStr).toLocaleDateString("en-US", {
      year: "numeric",
      month: "long",
      day: "numeric",
    });
  };

  if (loading) {
    return (
      <div className="max-w-4xl mx-auto px-4 py-8">
        <div className="flex items-center justify-center py-20">
          <Loader2 className="w-8 h-8 animate-spin" />
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-3xl font-bold">Settings</h1>
        <p className="text-muted-foreground mt-1">
          Manage your profile, preferences, and account security
        </p>
      </div>

      {error && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-lg text-red-700 flex items-center justify-between">
          <span>{error}</span>
          <button onClick={() => setError(null)} className="text-red-500 hover:text-red-700">
            <X className="w-5 h-5" />
          </button>
        </div>
      )}

      {success && (
        <div className="p-4 bg-green-50 border border-green-200 rounded-lg text-green-700 flex items-center justify-between">
          <span>{success}</span>
          <button onClick={() => setSuccess(null)} className="text-green-500 hover:text-green-700">
            <X className="w-5 h-5" />
          </button>
        </div>
      )}

      {/* Profile Section */}
      <section className="rounded-xl border bg-card">
        <div className="p-6 border-b border-border">
          <h2 className="text-xl font-semibold flex items-center gap-2">
            <User className="w-5 h-5" />
            Profile
          </h2>
        </div>
        <form onSubmit={handleProfileUpdate} className="p-6 space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <label className="block text-sm font-medium mb-1">Name</label>
              <input
                type="text"
                value={profile?.name || ""}
                onChange={(e) => setProfile(prev => prev ? { ...prev, name: e.target.value } : null)}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand-500"
                required
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Email</label>
              <input
                type="email"
                value={profile?.email || ""}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg bg-muted"
                disabled
              />
              <p className="text-xs text-muted-foreground mt-1">Email cannot be changed</p>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Language</label>
              <select
                value={profile?.language || "en"}
                onChange={(e) => setProfile(prev => prev ? { ...prev, language: e.target.value } : null)}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand-500"
              >
                {LANGUAGES.map((lang) => (
                  <option key={lang.code} value={lang.code}>{lang.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">Role</label>
              <input
                type="text"
                value={profile?.role || ""}
                className="w-full px-4 py-2 border border-gray-300 rounded-lg bg-muted"
                disabled
              />
            </div>
          </div>

          <div className="flex items-center justify-between pt-4 border-t border-border">
            <div className="flex items-center gap-3">
              <Shield className="w-5 h-5 text-muted-foreground" />
              <span className="text-sm text-muted-foreground">Account status: </span>
              <span className={`font-medium ${profile?.is_active ? "text-green-600" : "text-red-600"}`}>
                {profile?.is_active ? "Active" : "Inactive"}
              </span>
            </div>
            <button
              type="submit"
              disabled={saving === "profile"}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-brand-600 text-white font-medium hover:bg-brand-700 disabled:opacity-50"
            >
              {saving === "profile" ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Save className="w-4 h-4" />
              )}
              Save Changes
            </button>
          </div>
        </form>
      </section>

      {/* Notifications Section */}
      <section className="rounded-xl border bg-card">
        <div className="p-6 border-b border-border">
          <h2 className="text-xl font-semibold flex items-center gap-2">
            <Bell className="w-5 h-5" />
            Notifications
          </h2>
        </div>
        <div className="p-6 space-y-4">
          {notifications && (
            <>
              <h3 className="font-medium text-sm text-muted-foreground uppercase tracking-wider mb-3">Email Notifications</h3>
              <div className="space-y-3">
                {[
                  { key: "email_chart_ready", label: "Chart Ready", desc: "When your birth chart is generated" },
                  { key: "email_prediction_ready", label: "Prediction Ready", desc: "When AI predictions are complete" },
                  { key: "email_report_ready", label: "Report Ready", desc: "When PDF reports are generated" },
                  { key: "email_marketing", label: "Marketing Emails", desc: "Product updates and astrology tips" },
                ].map((item) => (
                  <label key={item.key} className="flex items-center justify-between p-3 rounded-lg hover:bg-muted/50 cursor-pointer">
                    <div className="flex items-center gap-3">
                      <input
                        type="checkbox"
                        checked={notifications[item.key as keyof NotificationSettings] as boolean}
                        onChange={(e) => setNotifications(prev => prev ? { ...prev, [item.key]: e.target.checked } : null)}
                        className="rounded border-gray-300 text-brand-600 focus:ring-brand-500"
                      />
                      <div>
                        <p className="font-medium">{item.label}</p>
                        <p className="text-xs text-muted-foreground">{item.desc}</p>
                      </div>
                    </div>
                  </label>
                ))}
              </div>

              <h3 className="font-medium text-sm text-muted-foreground uppercase tracking-wider mb-3 mt-6">Push Notifications</h3>
              <div className="space-y-3">
                {[
                  { key: "push_chart_ready", label: "Chart Ready", desc: "Push notification when chart is ready" },
                  { key: "push_prediction_ready", label: "Prediction Ready", desc: "Push notification for predictions" },
                ].map((item) => (
                  <label key={item.key} className="flex items-center justify-between p-3 rounded-lg hover:bg-muted/50 cursor-pointer">
                    <div className="flex items-center gap-3">
                      <input
                        type="checkbox"
                        checked={notifications[item.key as keyof NotificationSettings] as boolean}
                        onChange={(e) => setNotifications(prev => prev ? { ...prev, [item.key]: e.target.checked } : null)}
                        className="rounded border-gray-300 text-brand-600 focus:ring-brand-500"
                      />
                      <div>
                        <p className="font-medium">{item.label}</p>
                        <p className="text-xs text-muted-foreground">{item.desc}</p>
                      </div>
                    </div>
                  </label>
                ))}
              </div>

              <button
                onClick={handleNotificationUpdate}
                disabled={saving === "notifications"}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-brand-600 text-white font-medium hover:bg-brand-700 disabled:opacity-50 mt-4"
              >
                {saving === "notifications" ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Save className="w-4 h-4" />
                )}
                Save Preferences
              </button>
            </>
          )}
        </div>
      </section>

      {/* Security Section */}
      <section className="rounded-xl border bg-card">
        <div className="p-6 border-b border-border">
          <h2 className="text-xl font-semibold flex items-center gap-2">
            <Lock className="w-5 h-5" />
            Security
          </h2>
        </div>
        <div className="p-6 space-y-6">
          {/* Change Password */}
          <div className="border rounded-lg p-6">
            <h3 className="font-semibold mb-4">Change Password</h3>
            {!showPassword ? (
              <button
                onClick={() => setShowPassword(true)}
                className="inline-flex items-center gap-2 px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium hover:bg-gray-50"
              >
                <Lock className="w-4 h-4" />
                Change Password
              </button>
            ) : (
              <form onSubmit={handlePasswordChange} className="space-y-4">
                <div>
                  <label className="block text-sm font-medium mb-1">Current Password</label>
                  <div className="relative">
                    <input
                      type={showPassword ? "password" : "password"}
                      value={passwordData.current_password}
                      onChange={(e) => setPasswordData({ ...passwordData, current_password: e.target.value })}
                      className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand-500 pr-10"
                      required
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground"
                    >
                      {showPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
                    </button>
                  </div>
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">New Password (min 12 characters)</label>
                  <input
                    type="password"
                    value={passwordData.new_password}
                    onChange={(e) => setPasswordData({ ...passwordData, new_password: e.target.value })}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand-500"
                    required
                    minLength={12}
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium mb-1">Confirm New Password</label>
                  <input
                    type="password"
                    value={passwordData.confirm_password}
                    onChange={(e) => setPasswordData({ ...passwordData, confirm_password: e.target.value })}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand-500"
                    required
                    minLength={12}
                  />
                </div>
                <div className="flex gap-3">
                  <button
                    type="submit"
                    disabled={saving === "password"}
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-brand-600 text-white font-medium hover:bg-brand-700 disabled:opacity-50"
                  >
                    {saving === "password" ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <Save className="w-4 h-4" />
                    )}
                    Update Password
                  </button>
                  <button
                    type="button"
                    onClick={() => { setShowPassword(false); setPasswordData({ current_password: "", new_password: "", confirm_password: "" }); }}
                    className="inline-flex items-center gap-2 px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50"
                  >
                    Cancel
                  </button>
                </div>
              </form>
            )}
          </div>

          {/* Two-Factor Authentication */}
          <div className="border rounded-lg p-6">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Shield className="w-5 h-5 text-muted-foreground" />
                <div>
                  <p className="font-semibold">Two-Factor Authentication (2FA)</p>
                  <p className="text-sm text-muted-foreground">Add an extra layer of security to your account</p>
                </div>
              </div>
              <button
                onClick={handle2FAToggle}
                disabled={saving === "2fa" || profile?.two_fa_enabled}
                className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg font-medium ${
                  profile?.two_fa_enabled
                    ? "bg-green-100 text-green-700 cursor-not-allowed"
                    : "bg-brand-600 text-white hover:bg-brand-700"
                } disabled:opacity-50`}
              >
                {profile?.two_fa_enabled ? (
                  <>
                    <CheckCircle className="w-4 h-4" />
                    Enabled
                  </>
                ) : (
                  <>
                    <Shield className="w-4 h-4" />
                    Enable 2FA
                  </>
                )}
              </button>
            </div>
          </div>

          {/* Sessions */}
          <div className="border rounded-lg p-6">
            <h3 className="font-semibold mb-4">Active Sessions</h3>
            <p className="text-sm text-muted-foreground mb-4">
              Manage your active login sessions. Coming soon.
            </p>
            <button className="text-sm text-brand-600 hover:underline">
              View All Sessions →
            </button>
          </div>
        </div>
      </section>

      {/* Danger Zone */}
      <section className="rounded-xl border bg-red-50 border-red-200">
        <div className="p-6 border-b border-red-200">
          <h2 className="text-xl font-semibold flex items-center gap-2 text-red-700">
            <AlertCircle className="w-5 h-5" />
            Danger Zone
          </h2>
        </div>
        <div className="p-6 space-y-6">
          <div className="border rounded-lg p-6 border-red-200 bg-white">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="font-semibold text-red-700">Delete Account</p>
                <p className="text-sm text-muted-foreground mt-1">
                  Permanently delete your account and all associated data including birth charts,
                  predictions, reports, and chat history. This action cannot be undone.
                </p>
              </div>
              <button
                onClick={() => setShowDeleteConfirm(true)}
                className="px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 whitespace-nowrap"
              >
                Delete Account
              </button>
            </div>
          </div>

          <div className="border rounded-lg p-6 border-red-200 bg-white">
            <div className="flex items-start justify-between gap-4">
              <div>
                <p className="font-semibold text-red-700">Export Data (GDPR)</p>
                <p className="text-sm text-muted-foreground mt-1">
                  Download a complete copy of all your personal data in JSON format.
                </p>
              </div>
              <button
                onClick={async () => {
                  try {
                    const response = await api.post("/auth/export", {}, { headers: getAuthHeaders() });
                    const blob = new Blob([JSON.stringify(response.data, null, 2)], { type: "application/json" });
                    const url = URL.createObjectURL(blob);
                    const a = document.createElement("a");
                    a.href = url;
                    a.download = `luck-data-export-${new Date().toISOString().split("T")[0]}.json`;
                    a.click();
                    URL.revokeObjectURL(url);
                    setSuccess("Data export downloaded");
                  } catch (err) {
                    setError("Failed to export data");
                  }
                }}
                className="px-4 py-2 border border-red-300 text-red-700 rounded-lg hover:bg-red-50"
              >
                Export Data
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Delete Account Modal */}
      {showDeleteConfirm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-background rounded-xl p-6 w-full max-w-md">
            <div className="flex items-center gap-3 mb-4 text-red-600">
              <AlertCircle className="w-6 h-6" />
              <h3 className="text-lg font-semibold">Delete Account</h3>
            </div>
            <p className="text-sm text-muted-foreground mb-6">
              This will permanently delete your account and all data. This cannot be undone.
              Please enter your password to confirm.
            </p>
            <input
              type="password"
              value={deletePassword}
              onChange={(e) => setDeletePassword(e.target.value)}
              placeholder="Enter your password"
              className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-red-500 mb-4"
              autoFocus
            />
            <div className="flex gap-3 justify-end">
              <button
                onClick={() => { setShowDeleteConfirm(false); setDeletePassword(""); }}
                className="flex-1 px-4 py-2 border border-gray-300 rounded-lg hover:bg-accent"
              >
                Cancel
              </button>
              <button
                onClick={handleDeleteAccount}
                disabled={saving === "delete" || !deletePassword}
                className="flex-1 px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 disabled:opacity-50"
              >
                {saving === "delete" ? (
                  <span className="flex items-center justify-center gap-2">
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Deleting...
                  </span>
                ) : (
                  "Delete Permanently"
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}