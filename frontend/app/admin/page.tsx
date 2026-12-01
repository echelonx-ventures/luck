"use client";

import { useEffect, useState } from "react";
import { Users, Settings, BarChart3, Shield } from "lucide-react";
import { api } from "@/lib/api";
import Link from "next/link";

interface DashboardStats {
  total_users: number;
  total_charts: number;
  active_tenants: number;
  system_roles: number;
}

export default function AdminDashboard() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .get("/admin/stats")
      .then((r) => setStats(r.data))
      .catch(() => {
        // fallback if endpoint doesn't exist yet
        setStats({
          total_users: 0,
          total_charts: 0,
          active_tenants: 0,
          system_roles: 0,
        });
      })
      .finally(() => setLoading(false));
  }, []);

  const cards = [
    {
      title: "Users",
      value: stats?.total_users ?? 0,
      icon: Users,
      href: "/admin/users",
      color: "text-blue-600",
      bg: "bg-blue-50",
    },
    {
      title: "Charts",
      value: stats?.total_charts ?? 0,
      icon: BarChart3,
      href: "/charts",
      color: "text-green-600",
      bg: "bg-green-50",
    },
    {
      title: "Tenants",
      value: stats?.active_tenants ?? 0,
      icon: Shield,
      href: "/admin/settings",
      color: "text-purple-600",
      bg: "bg-purple-50",
    },
    {
      title: "Roles",
      value: stats?.system_roles ?? 0,
      icon: Settings,
      href: "/admin/roles",
      color: "text-amber-600",
      bg: "bg-amber-50",
    },
  ];

  return (
    <div>
      <h1 className="text-2xl font-bold mb-6">Admin Dashboard</h1>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        {cards.map((card) => (
          <Link
            key={card.title}
            href={card.href}
            className="block rounded-xl border p-5 hover:shadow-md transition-shadow"
          >
            <div className="flex items-center justify-between mb-3">
              <div className={`p-2 rounded-lg ${card.bg}`}>
                <card.icon className={`w-5 h-5 ${card.color}`} />
              </div>
            </div>
            <p className="text-sm text-muted-foreground">{card.title}</p>
            <p className="text-2xl font-bold">
              {loading ? "..." : card.value}
            </p>
          </Link>
        ))}
      </div>

      <div className="rounded-xl border p-6">
        <h2 className="text-lg font-semibold mb-2">Quick Actions</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <Link
            href="/admin/users"
            className="flex items-center gap-2 p-3 rounded-lg border hover:bg-accent"
          >
            <Users className="w-4 h-4" />
            Manage Users
          </Link>
          <Link
            href="/admin/roles"
            className="flex items-center gap-2 p-3 rounded-lg border hover:bg-accent"
          >
            <Shield className="w-4 h-4" />
            Manage Roles
          </Link>
          <Link
            href="/admin/settings"
            className="flex items-center gap-2 p-3 rounded-lg border hover:bg-accent"
          >
            <Settings className="w-4 h-4" />
            Platform Settings
          </Link>
          <Link
            href="/charts"
            className="flex items-center gap-2 p-3 rounded-lg border hover:bg-accent"
          >
            <BarChart3 className="w-4 h-4" />
            View Charts
          </Link>
        </div>
      </div>
    </div>
  );
}