"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Loader2, Shield, ShieldOff, Trash2 } from "lucide-react";

interface User {
  id: number;
  email: string;
  username: string;
  is_active: boolean;
  is_admin: boolean;
  created_at: string;
}

export default function AdminUsersPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get("/users")
      .then((r) => setUsers(r.data))
      .catch((e) => setError(e.response?.data?.detail || "Failed to load users"))
      .finally(() => setLoading(false));
  }, []);

  const toggleAdmin = async (userId: number, current: boolean) => {
    try {
      await api.patch(`/users/${userId}/admin`, { is_admin: !current });
      setUsers((prev) =>
        prev.map((u) => (u.id === userId ? { ...u, is_admin: !current } : u))
      );
    } catch (e: any) {
      alert(e.response?.data?.detail || "Failed to update user");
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
      <h1 className="text-2xl font-bold mb-6">User Management</h1>

      <div className="rounded-xl border overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="bg-muted/50">
              <th className="text-left p-3 font-medium text-sm">ID</th>
              <th className="text-left p-3 font-medium text-sm">Username</th>
              <th className="text-left p-3 font-medium text-sm">Email</th>
              <th className="text-left p-3 font-medium text-sm">Status</th>
              <th className="text-left p-3 font-medium text-sm">Role</th>
              <th className="text-left p-3 font-medium text-sm">Actions</th>
            </tr>
          </thead>
          <tbody>
            {users.map((user) => (
              <tr key={user.id} className="border-t hover:bg-muted/30">
                <td className="p-3 text-sm">{user.id}</td>
                <td className="p-3 text-sm font-medium">{user.username}</td>
                <td className="p-3 text-sm text-muted-foreground">
                  {user.email}
                </td>
                <td className="p-3 text-sm">
                  <span
                    className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${
                      user.is_active
                        ? "bg-green-100 text-green-700"
                        : "bg-red-100 text-red-700"
                    }`}
                  >
                    {user.is_active ? "Active" : "Inactive"}
                  </span>
                </td>
                <td className="p-3 text-sm">
                  {user.is_admin ? "Admin" : "User"}
                </td>
                <td className="p-3 text-sm">
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => toggleAdmin(user.id, user.is_admin)}
                      className="inline-flex items-center gap-1 px-2 py-1 rounded border text-xs hover:bg-accent"
                      title={user.is_admin ? "Remove admin" : "Make admin"}
                    >
                      {user.is_admin ? (
                        <>
                          <ShieldOff className="w-3 h-3" /> Demote
                        </>
                      ) : (
                        <>
                          <Shield className="w-3 h-3" /> Promote
                        </>
                      )}
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}