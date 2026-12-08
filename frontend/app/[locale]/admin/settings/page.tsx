'use client';

import { useEffect, useState, useCallback } from 'react';
import { api } from '@/lib/api';
import { isAuthenticated, getAuthHeaders } from '@/lib/auth';
import { Pencil, RotateCcw, Save, X, ShieldAlert } from 'lucide-react';
import { useTranslations } from 'next-intl';

/* ------------------------------------------------------------------ */
/*  Types                                                              */
/* ------------------------------------------------------------------ */

interface Setting {
  id: number;
  key: string;
  value: string | null;
  category: string;
  is_secret: boolean;
  description: string | null;
  updated_at: string;
  created_at: string;
}

interface SettingListResponse {
  items: Setting[];
  total: number;
}

/* ------------------------------------------------------------------ */
/*  Helpers                                                            */
/* ------------------------------------------------------------------ */

const categoryColours: Record<string, string> = {
  system: 'bg-gray-100 text-gray-700',
  api: 'bg-blue-100 text-blue-700',
  auth: 'bg-purple-100 text-purple-700',
  smtp: 'bg-amber-100 text-amber-700',
  astrology: 'bg-indigo-100 text-indigo-700',
  encryption: 'bg-red-100 text-red-700',
  payment: 'bg-green-100 text-green-700',
  rate_limit: 'bg-orange-100 text-orange-700',
  i18n: 'bg-teal-100 text-teal-700',
  // fallback
  other: 'bg-slate-100 text-slate-700',
};

function badgeClass(cat: string): string {
  return categoryColours[cat] ?? categoryColours.other;
}

function encryptAware(value: string | null, isSecret: boolean): string {
  if (isSecret) return 'Encrypted 🔒';
  return value ?? '—';
}

/** Group settings by their category, preserving insertion order. */
function groupByCategory(items: Setting[]): [string, Setting[]][] {
  const map = new Map<string, Setting[]>();
  for (const s of items) {
    const arr = map.get(s.category);
    if (arr) arr.push(s);
    else map.set(s.category, [s]);
  }
  return Array.from(map.entries());
}

/* ------------------------------------------------------------------ */
/*  Inline edit row                                                    */
/* ------------------------------------------------------------------ */

function EditForm({
  setting,
  onSave,
  onCancel,
}: {
  setting: Setting;
  onSave: (key: string, value: string) => Promise<void>;
  onCancel: () => void;
}) {
  const [val, setVal] = useState(setting.value ?? '');
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await onSave(setting.key, val);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="flex flex-wrap items-center gap-3 pt-2"
    >
      <input
        type={setting.is_secret ? 'password' : 'text'}
        value={val}
        onChange={(e) => setVal(e.target.value)}
        className="flex-1 min-w-[200px] rounded-md border border-input bg-background px-3 py-1.5 text-sm shadow-sm focus:outline-none focus:ring-2 focus:ring-ring"
        placeholder="New value"
        autoFocus
      />
      <div className="flex gap-1.5">
        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-1 rounded-md bg-primary px-3 py-1.5 text-xs font-medium text-primary-foreground shadow hover:bg-primary/90 disabled:opacity-50"
        >
          <Save className="h-3.5 w-3.5" />
          {saving ? 'Saving…' : 'Save'}
        </button>
        <button
          type="button"
          onClick={onCancel}
          disabled={saving}
          className="inline-flex items-center gap-1 rounded-md border border-border bg-background px-3 py-1.5 text-xs font-medium text-muted-foreground hover:bg-accent hover:text-accent-foreground"
        >
          <X className="h-3.5 w-3.5" />
          Cancel
        </button>
      </div>
    </form>
  );
}

/* ------------------------------------------------------------------ */
/*  Main page                                                          */
/* ------------------------------------------------------------------ */

export default function AdminSettingsPage() {
  const t = useTranslations("admin.settings");
  const tCommon = useTranslations("common");

  if (typeof window !== "undefined" && !isAuthenticated()) {
    window.location.href = `/${window.location.pathname.split("/")[1] || "en"}/auth/login`;
    return null;
  }

  const [settings, setSettings] = useState<Setting[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editingKey, setEditingKey] = useState<string | null>(null);
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(
    null
  );

  /* ── fetch helpers ─────────────────────────────────────────────── */

  const loadSettings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.get<SettingListResponse>('/admin/settings', { headers: getAuthHeaders() });
      setSettings(res.data.items);
    } catch (err: unknown) {
      if (err instanceof Error) setError(err.message);
      else setError(t("loadFailed"));
    } finally {
      setLoading(false);
    }
  }, []);

  const showMessage = (type: 'success' | 'error', text: string) => {
    setMessage({ type, text });
    setTimeout(() => setMessage(null), 4000);
  };

  useEffect(() => {
    loadSettings();
  }, [loadSettings]);

  /* ── mutations ────────────────────────────────────────────────── */

  const handleSaveValue = async (key: string, value: string) => {
    try {
      const res = await api.post<Setting>(`/admin/settings/${encodeURIComponent(key)}/value`, null, {
        params: { value },
        headers: getAuthHeaders(),
      });
      setSettings((prev) =>
        prev.map((s) => (s.key === key ? { ...s, value: res.data.value, updated_at: res.data.updated_at } : s))
      );
      setEditingKey(null);
      showMessage('success', `"${key}" ${t("updated")}`);
    } catch (err: unknown) {
      const detail = err instanceof Error ? err.message : t("saveFailed");
      showMessage('error', detail);
    }
  };

  const handleReset = async (key: string) => {
    try {
      const res = await api.get<Setting>(`/admin/settings/${encodeURIComponent(key)}`, { headers: getAuthHeaders() });
      const curVal = res.data.value ?? '';
      const saveRes = await api.post<Setting>(
        `/admin/settings/${encodeURIComponent(key)}/value`,
        null,
        { params: { value: curVal }, headers: getAuthHeaders() }
      );
      setSettings((prev) =>
        prev.map((s) => (s.key === key ? { ...s, value: saveRes.data.value, updated_at: saveRes.data.updated_at } : s))
      );
      showMessage('success', `"${key}" ${t("reset")}`);
    } catch (err: unknown) {
      const detail = err instanceof Error ? err.message : t("resetFailed");
      showMessage('error', detail);
    }
  };

  /* ── render ───────────────────────────────────────────────────── */

  if (loading) {
    return <div className="text-center py-20 text-muted-foreground">{t("loading")}…</div>;
  }

  if (error) {
    return (
      <div className="text-center py-20">
        <p className="text-destructive font-medium">{t("loadFailed")}</p>
        <p className="mt-1 text-sm text-muted-foreground">{error}</p>
        <button
          onClick={loadSettings}
          className="mt-4 rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90"
        >
          {tCommon("retry")}
        </button>
      </div>
    );
  }

  const grouped = groupByCategory(settings);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">{t("title")}</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {t("subtitle")}
          </p>
        </div>
        <button
          onClick={loadSettings}
          className="rounded-md border border-border bg-background px-3 py-1.5 text-sm font-medium text-muted-foreground hover:bg-accent hover:text-accent-foreground"
        >
          {t("refresh")}
        </button>
      </div>

      {/* Flash message */}
      {message && (
        <div
          className={`rounded-md border px-4 py-3 text-sm ${
            message.type === 'success'
              ? 'border-green-200 bg-green-50 text-green-800'
              : 'border-red-200 bg-red-50 text-red-800'
          }`}
        >
          {message.text}
        </div>
      )}

      {/* No settings */}
      {grouped.length === 0 && (
        <div className="rounded-lg border border-dashed border-border p-12 text-center text-muted-foreground">
          {t("noSettings")}
        </div>
      )}

      {/* Groups */}
      {grouped.map(([category, items]) => (
        <section key={category} className="rounded-lg border border-border bg-card shadow-sm">
          {/* Group header */}
          <div className="border-b border-border px-5 py-3">
            <span
              className={`inline-block rounded-full px-3 py-0.5 text-xs font-semibold uppercase tracking-wider ${badgeClass(
                category
              )}`}
            >
              {category}
            </span>
          </div>

          {/* Table */}
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border bg-muted/50 text-left text-xs font-medium uppercase text-muted-foreground">
                  <th className="px-5 py-3">{t("key")}</th>
                  <th className="px-5 py-3">{t("value")}</th>
                  <th className="hidden px-5 py-3 md:table-cell">{t("description")}</th>
                  <th className="px-5 py-3 text-right">{t("actions")}</th>
                </tr>
              </thead>
              <tbody>
                {items.map((setting) => {
                  const isEditing = editingKey === setting.key;
                  return (
                    <tr
                      key={setting.key}
                      className="border-b border-border last:border-b-0 hover:bg-muted/30 transition-colors"
                    >
                      {/* Key */}
                      <td className="px-5 py-3 font-mono text-xs font-medium text-foreground">
                        {setting.is_secret && (
                          <ShieldAlert className="mr-1 inline h-3 w-3 text-amber-500" />
                        )}
                        {setting.key}
                      </td>

                      {/* Value */}
                      <td className="px-5 py-3">
                        {isEditing ? (
                          <EditForm
                            setting={setting}
                            onSave={handleSaveValue}
                            onCancel={() => setEditingKey(null)}
                          />
                        ) : (
                          <span className="text-sm text-foreground">
                            {encryptAware(setting.value, setting.is_secret)}
                          </span>
                        )}
                      </td>

                      {/* Description */}
                      <td className="hidden px-5 py-3 text-sm text-muted-foreground md:table-cell">
                        {setting.description ?? '—'}
                      </td>

                      {/* Actions */}
                      <td className="px-5 py-3 text-right">
                        <div className="flex items-center justify-end gap-1">
                          <button
                            onClick={() => setEditingKey(isEditing ? null : setting.key)}
                            className="rounded-md p-1.5 text-muted-foreground hover:bg-accent hover:text-accent-foreground"
                            title={t("edit")}
                          >
                            <Pencil className="h-4 w-4" />
                          </button>
                          <button
                            onClick={() => handleReset(setting.key)}
                            className="rounded-md p-1.5 text-muted-foreground hover:bg-accent hover:text-accent-foreground"
                            title={t("reset")}
                          >
                            <RotateCcw className="h-4 w-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      ))}
    </div>
  );
}