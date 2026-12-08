"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { isAuthenticated, getAuthHeaders } from "@/lib/auth";
import { Loader2, Plus, Search, Edit, Trash2, Shield, Building2, Mail, Users, MoreVertical, X, Save, ChevronLeft, ChevronRight } from "lucide-react";
import { useTranslations } from "next-intl";

interface Tenant {
  id: string;
  name: string;
  slug: string;
  domain: string | null;
  contact_email: string;
  is_active: boolean;
  plan_id: number | null;
  plan_name: string | null;
  settings: Record<string, any>;
  created_at: string;
  updated_at: string;
}

interface TenantListResponse {
  items: Tenant[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

interface BillingPlan {
  id: number;
  name: string;
  amount: number;
  currency: string;
  interval: string;
}

export default function AdminTenantsPage() {
  const t = useTranslations("admin.tenants");
  const tCommon = useTranslations("common");

  if (typeof window !== "undefined" && !isAuthenticated()) {
    window.location.href = `/${window.location.pathname.split("/")[1] || "en"}/auth/login`;
    return null;
  }

  const [tenants, setTenants] = useState<Tenant[]>([]);
  const [plans, setPlans] = useState<BillingPlan[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [currentPage, setCurrentPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [totalItems, setTotalItems] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [editingTenant, setEditingTenant] = useState<Tenant | null>(null);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [deletingTenantId, setDeletingTenantId] = useState<string | null>(null);
  const [formData, setFormData] = useState({
    name: "",
    slug: "",
    domain: "",
    contact_email: "",
    is_active: true,
    plan_id: "",
  });

  useEffect(() => {
    loadTenants();
    loadPlans();
  }, [currentPage]);

  const loadTenants = async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await api.get<TenantListResponse>("/admin/tenants", {
        headers: getAuthHeaders(),
        params: { page: currentPage, page_size: 20, search: searchQuery },
      });
      setTenants(response.data.items);
      setTotalPages(response.data.total_pages);
      setTotalItems(response.data.total);
    } catch (err: any) {
      setError(err.response?.data?.detail || t("loadFailed"));
    } finally {
      setLoading(false);
    }
  };

  const loadPlans = async () => {
    try {
      const response = await api.get("/billing/plans", {
        headers: getAuthHeaders(),
        params: { active_only: true, public_only: false },
      });
      setPlans(response.data.plans || []);
    } catch (err) {
      console.error("Failed to load plans:", err);
    }
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setCurrentPage(1);
    loadTenants();
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const payload = {
        name: formData.name,
        slug: formData.slug,
        domain: formData.domain || null,
        contact_email: formData.contact_email,
        is_active: formData.is_active,
        plan_id: formData.plan_id ? Number(formData.plan_id) : null,
      };
      await api.post("/admin/tenants", payload, { headers: getAuthHeaders() });
      setSuccess(t("created"));
      setShowCreateModal(false);
      resetForm();
      loadTenants();
    } catch (err: any) {
      setError(err.response?.data?.detail || t("createFailed"));
    }
  };

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingTenant) return;
    setError(null);
    try {
      const payload = {
        name: formData.name,
        domain: formData.domain || null,
        contact_email: formData.contact_email,
        is_active: formData.is_active,
        plan_id: formData.plan_id ? Number(formData.plan_id) : null,
      };
      await api.patch(`/admin/tenants/${editingTenant.slug}`, payload, { headers: getAuthHeaders() });
      setSuccess(t("updated"));
      setEditingTenant(null);
      resetForm();
      loadTenants();
    } catch (err: any) {
      setError(err.response?.data?.detail || t("updateFailed"));
    }
  };

  const handleDelete = async () => {
    if (!deletingTenantId) return;
    setError(null);
    try {
      const tenant = tenants.find(t => t.id === deletingTenantId);
      if (tenant) {
        await api.delete(`/admin/tenants/${tenant.slug}`, { headers: getAuthHeaders() });
        setSuccess(t("deleted"));
        loadTenants();
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || t("deleteFailed"));
    } finally {
      setDeletingTenantId(null);
    }
  };

  const openEditModal = (tenant: Tenant) => {
    setEditingTenant(tenant);
    setFormData({
      name: tenant.name,
      slug: tenant.slug,
      domain: tenant.domain || "",
      contact_email: tenant.contact_email,
      is_active: tenant.is_active,
      plan_id: tenant.plan_id?.toString() || "",
    });
  };

  const openCreateModal = () => {
    resetForm();
    setEditingTenant(null);
    setShowCreateModal(true);
  };

  const openDeleteModal = (tenantId: string) => {
    setDeletingTenantId(tenantId);
  };

  const resetForm = () => {
    setFormData({
      name: "",
      slug: "",
      domain: "",
      contact_email: "",
      is_active: true,
      plan_id: "",
    });
  };

  const formatDate = (dateStr: string) => {
    return new Date(dateStr).toLocaleDateString("en-US", {
      year: "numeric",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  };

  const getPlanName = (planId: number | null) => {
    if (!planId) return t("freePlan");
    const plan = plans.find(p => p.id === planId);
    return plan?.name || t("unknown");
  };

  const filteredTenants = tenants;

  if (loading && tenants.length === 0) {
    return (
      <div className="flex items-center justify-center py-20">
        <Loader2 className="w-8 h-8 animate-spin" />
      </div>
    );
  }

  return (
    <div className="max-w-7xl mx-auto px-4 py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold">{t("title")}</h1>
          <p className="text-muted-foreground mt-1">
            {t("subtitle")}
          </p>
        </div>
        <button
          onClick={openCreateModal}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-brand-600 text-white font-medium hover:bg-brand-700 transition-colors"
        >
          <Plus className="w-4 h-4" />
          {t("addTenant")}
        </button>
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

      {/* Search & Filter */}
      <div className="rounded-xl border bg-card p-4">
        <form onSubmit={handleSearch} className="flex flex-col sm:flex-row gap-4">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder={t("searchPlaceholder")}
              className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand-500"
            />
          </div>
        </form>
      </div>

      {/* Tenants Table */}
      <div className="rounded-xl border bg-card overflow-hidden">
        {filteredTenants.length === 0 ? (
          <div className="p-12 text-center text-muted-foreground">
            <Building2 className="w-12 h-12 mx-auto mb-4 opacity-30" />
            <h3 className="text-lg font-semibold mb-2">{t("noTenants")}</h3>
            <p className="text-sm mb-4">{searchQuery ? t("adjustSearch") : t("createFirstTenant")}</p>
            {!searchQuery && (
              <button
                onClick={openCreateModal}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-brand-600 text-white font-medium hover:bg-brand-700"
              >
                <Plus className="w-4 h-4" />
                {t("createTenant")}
              </button>
            )}
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b bg-muted/50">
                    <th className="text-left p-4 font-medium text-sm uppercase tracking-wider text-muted-foreground">{t("tenant")}</th>
                    <th className="text-left p-4 font-medium text-sm uppercase tracking-wider text-muted-foreground">{t("contact")}</th>
                    <th className="text-left p-4 font-medium text-sm uppercase tracking-wider text-muted-foreground">{t("plan")}</th>
                    <th className="text-center p-4 font-medium text-sm uppercase tracking-wider text-muted-foreground">{t("status")}</th>
                    <th className="text-left p-4 font-medium text-sm uppercase tracking-wider text-muted-foreground">{t("created")}</th>
                    <th className="text-right p-4 font-medium text-sm uppercase tracking-wider text-muted-foreground">{t("actions")}</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredTenants.map((tenant) => (
                    <tr key={tenant.id} className="border-b hover:bg-muted/30">
                      <td className="p-4">
                        <div className="flex items-center gap-3">
                          <div className="w-10 h-10 rounded-lg bg-brand-100 flex items-center justify-center">
                            <Building2 className="w-5 h-5 text-brand-600" />
                          </div>
                          <div>
                            <p className="font-medium">{tenant.name}</p>
                            <p className="text-sm text-muted-foreground font-mono">{tenant.slug}</p>
                            {tenant.domain && (
                              <p className="text-xs text-muted-foreground">{tenant.domain}</p>
                            )}
                          </div>
                        </div>
                      </td>
                      <td className="p-4">
                        <div>
                          <p className="font-medium">{tenant.contact_email}</p>
                          <p className="text-sm text-muted-foreground">ID: {tenant.id.slice(0, 8)}...</p>
                        </div>
                      </td>
                      <td className="p-4">
                        <span className="inline-flex items-center gap-1 px-2 py-1 rounded-full text-xs font-medium bg-blue-50 text-blue-700">
                          <Shield className="w-3 h-3" />
                          {getPlanName(tenant.plan_id)}
                        </span>
                      </td>
                      <td className="p-4 text-center">
                        <span className={`inline-flex items-center gap-1 px-2 py-1 rounded-full text-xs font-medium ${
                          tenant.is_active
                            ? "bg-green-100 text-green-700"
                            : "bg-red-100 text-red-700"
                        }`}>
                          {tenant.is_active ? t("active") : t("inactive")}
                        </span>
                      </td>
                      <td className="p-4 text-sm text-muted-foreground">
                        {formatDate(tenant.created_at)}
                      </td>
                      <td className="p-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          <button
                            onClick={() => openEditModal(tenant)}
                            className="p-2 rounded-lg hover:bg-accent text-muted-foreground transition-colors"
                            title={t("edit")}
                          >
                            <Edit className="w-4 h-4" />
                          </button>
                          <button
                            onClick={() => openDeleteModal(tenant.id)}
                            className="p-2 rounded-lg hover:bg-red-50 text-red-600 transition-colors"
                            title={t("delete")}
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Pagination */}
            {totalPages > 1 && (
              <div className="flex items-center justify-between p-4 border-t border-border">
                <p className="text-sm text-muted-foreground">
                  {t("showing", { start: ((currentPage - 1) * 20) + 1, end: Math.min(currentPage * 20, totalItems), total: totalItems })}
                </p>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                    disabled={currentPage === 1}
                    className="p-2 rounded-lg border border-gray-300 disabled:opacity-50 hover:bg-accent"
                  >
                    <ChevronLeft className="w-4 h-4" />
                  </button>
                  <span className="px-3 text-sm font-medium">
                    {t("page", { current: currentPage, total: totalPages })}
                  </span>
                  <button
                    onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                    disabled={currentPage === totalPages}
                    className="p-2 rounded-lg border border-gray-300 disabled:opacity-50 hover:bg-accent"
                  >
                    <ChevronRight className="w-4 h-4" />
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>

      {/* Create/Edit Modal */}
      {(editingTenant || showCreateModal) && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-background rounded-xl p-6 w-full max-w-md max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold">
                {editingTenant ? t("editTenant") : t("createTenant")}
              </h3>
              <button
                onClick={() => { setEditingTenant(null); setShowCreateModal(false); resetForm(); }}
                className="p-2 hover:bg-accent rounded-lg"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <form onSubmit={editingTenant ? handleUpdate : handleCreate} className="space-y-4">
              <div>
                <label className="block text-sm font-medium mb-1">{t("name")} *</label>
                <input
                  type="text"
                  value={formData.name}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand-500"
                  required
                  disabled={!!editingTenant}
                />
              </div>

              {!editingTenant && (
                <div>
                  <label className="block text-sm font-medium mb-1">{t("slug")} *</label>
                  <input
                    type="text"
                    value={formData.slug}
                    onChange={(e) => setFormData({ ...formData, slug: e.target.value.toLowerCase().replace(/\s+/g, '-') })}
                    className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand-500"
                    required
                    placeholder={t("slugPlaceholder")}
                  />
                </div>
              )}

              <div>
                <label className="block text-sm font-medium mb-1">{t("domain")} ({t("optional")})</label>
                <input
                  type="text"
                  value={formData.domain}
                  onChange={(e) => setFormData({ ...formData, domain: e.target.value })}
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand-500"
                  placeholder="example.com"
                />
              </div>

              <div>
                <label className="block text-sm font-medium mb-1">{t("contactEmail")} *</label>
                <input
                  type="email"
                  value={formData.contact_email}
                  onChange={(e) => setFormData({ ...formData, contact_email: e.target.value })}
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand-500"
                  required
                />
              </div>

              <div>
                <label className="block text-sm font-medium mb-1">{t("plan")}</label>
                <select
                  value={formData.plan_id}
                  onChange={(e) => setFormData({ ...formData, plan_id: e.target.value })}
                  className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-brand-500"
                >
                  <option value="">{t("freePlan")} (Default)</option>
                  {plans.map((plan) => (
                    <option key={plan.id} value={plan.id.toString()}>
                      {plan.name} - ${plan.amount / 100}/{plan.interval}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex items-center gap-2">
                <input
                  type="checkbox"
                  id="is_active"
                  checked={formData.is_active}
                  onChange={(e) => setFormData({ ...formData, is_active: e.target.checked })}
                  className="rounded border-gray-300 text-brand-600 focus:ring-brand-500"
                />
                <label htmlFor="is_active" className="text-sm">
                  {t("active")}
                </label>
              </div>

              <div className="flex gap-3 pt-4">
                <button
                  type="button"
                  onClick={() => { setEditingTenant(null); setShowCreateModal(false); resetForm(); }}
                  className="flex-1 px-4 py-2 border border-gray-300 rounded-lg hover:bg-accent"
                >
                  {tCommon("cancel")}
                </button>
                <button
                  type="submit"
                  className="flex-1 px-4 py-2 bg-brand-600 text-white rounded-lg hover:bg-brand-700"
                >
                  {editingTenant ? t("saveChanges") : t("createTenant")}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deletingTenantId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-background rounded-xl p-6 w-full max-w-md">
            <h3 className="text-lg font-semibold mb-2">{t("deleteTenant")}</h3>
            <p className="text-muted-foreground mb-6">
              {t("deleteConfirm")}
            </p>
            <div className="flex gap-3 justify-end">
              <button
                onClick={() => setDeletingTenantId(null)}
                className="px-4 py-2 border border-gray-300 rounded-lg hover:bg-accent"
              >
                {tCommon("cancel")}
              </button>
              <button
                onClick={handleDelete}
                className="px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700"
              >
                {t("deleteTenant")}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}