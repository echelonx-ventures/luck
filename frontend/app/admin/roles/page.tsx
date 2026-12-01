"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Loader2, Plus, Trash2, Edit3 } from "lucide-react";
import Link from "next/link";

interface Permission {
  id: number;
  codename: string;
  name: string;
}

interface Role {
  id: number;
  name: string;
  description: string;
  is_system: boolean;
  permissions: Permission[];
}

export default function AdminRolesPage() {
  const [roles, setRoles] = useState<Role[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");

  const loadRoles = () => {
    setLoading(true);
    api
      .get("/rbac/roles")
      .then((r) => setRoles(r.data))
      .catch((e) =>
        setError(e.response?.data?.detail || "Failed to load roles")
      )
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadRoles();
  }, []);

  const createRole = async () => {
    if (!newName.trim()) return;
    try {
      await api.post("/rbac/roles", {
        name: newName.trim(),
        description: newDesc.trim(),
        permissions: [],
      });
      setNewName("");
      setNewDesc("");
      setShowCreate(false);
      loadRoles();
    } catch (e: any) {
      alert(e.response?.data?.detail || "Failed to create role");
    }
  };

  const deleteRole = async (roleId: number) => {
    if (!confirm("Delete this role? This cannot be undone.")) return;
    try {
      await api.delete(`/rbac/roles/${roleId}`);
      loadRoles();
    } catch (e: any) {
      alert(e.response?.data?.detail || "Failed to delete role");
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <Loader2 className="w-6 h-6 animate-spin" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border p-6">
        <p className="text-red-600">{error}</p>
      </div>
    );
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold">Role Management</h1>
        <button
          onClick={() => setShowCreate(true)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90"
        >
          <Plus className="w-4 h-4" /> New Role
        </button>
      </div>

      {showCreate && (
        <div className="rounded-xl border p-4 mb-6">
          <h3 className="font-semibold mb-3">Create New Role</h3>
          <div className="space-y-3">
            <input
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Role name"
              className="w-full px-3 py-2 rounded-lg border text-sm"
            />
            <input
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
              placeholder="Description (optional)"
              className="w-full px-3 py-2 rounded-lg border text-sm"
            />
            <div className="flex gap-2">
              <button
                onClick={createRole}
                className="px-4 py-2 rounded-lg bg-primary text-primary-foreground text-sm font-medium"
              >
                Create
              </button>
              <button
                onClick={() => setShowCreate(false)}
                className="px-4 py-2 rounded-lg border text-sm"
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}

      <div className="space-y-3">
        {roles.map((role) => (
          <div key={role.id} className="rounded-xl border p-4">
            <div className="flex items-center justify-between mb-2">
              <div>
                <h3 className="font-semibold">{role.name}</h3>
                {role.description && (
                  <p className="text-sm text-muted-foreground">
                    {role.description}
                  </p>
                )}
              </div>
              <div className="flex items-center gap-2">
                {role.is_system && (
                  <span className="px-2 py-0.5 rounded-full bg-blue-100 text-blue-700 text-xs font-medium">
                    System
                  </span>
                )}
                {!role.is_system && (
                  <button
                    onClick={() => deleteRole(role.id)}
                    className="p-1.5 rounded hover:bg-red-50 text-red-600"
                    title="Delete role"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                )}
              </div>
            </div>
            {role.permissions.length > 0 && (
              <div className="flex flex-wrap gap-1.5 mt-2">
                {role.permissions.map((perm) => (
                  <span
                    key={perm.id}
                    className="px-2 py-0.5 rounded-full bg-muted text-xs"
                  >
                    {perm.codename}
                  </span>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}