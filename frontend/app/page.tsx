"use client";

import Link from "next/link";
import { useAuth } from "@/components/auth-provider";
import { useState } from "react";

const features = [
  {
    icon: "🪐",
    title: "Vedic Birth Charts",
    description: "Generate detailed birth charts using Lahiri ayanamsa with multiple house systems — Placidus, Whole Sign, Koch, Equal and more.",
  },
  {
    icon: "⏳",
    title: "Dasha Periods",
    description: "Calculate Vimshottari and Yogini dasha periods from birth chart data to understand the timing of life events.",
  },
  {
    icon: "🔄",
    title: "Transit Predictions",
    description: "Analyse current planetary transits against your natal chart to identify favourable and challenging periods.",
  },
  {
    icon: "✨",
    title: "Yoga Detection",
    description: "Detect auspicious planetary combinations — Dhana Yogas, Raja Yogas, and other significant configurations.",
  },
  {
    icon: "📊",
    title: "Aspect Analysis",
    description: "Full aspect analysis between planets, including conjunction, opposition, trine and sextile aspects.",
  },
  {
    icon: "👥",
    title: "Multi-Tenant SaaS",
    description: "Secure multi-tenant platform with role-based access control, audit logging and platform-wide settings management.",
  },
];

export default function Home() {
  const { user } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="min-h-screen">
      {/* Hero Section */}
      <section className="relative overflow-hidden bg-gradient-to-b from-brand-600 to-brand-800 text-white">
        <div className="absolute inset-0 opacity-10 bg-[radial-gradient(ellipse_at_top_right,_var(--tw-gradient-stops))] from-white via-transparent to-transparent" />
        <div className="mx-auto max-w-6xl px-4 py-24 sm:py-32">
          <div className="text-center">
            <h1 className="text-4xl font-extrabold tracking-tight sm:text-5xl lg:text-6xl">
              Vedic Astrology,
              <br />
              <span className="text-brand-200">Powered by AI</span>
            </h1>
            <p className="mx-auto mt-6 max-w-2xl text-lg text-brand-100 sm:text-xl">
              Luck is an AI-powered Jyotish platform that calculates birth charts, dashas,
              transits and yogas — with modern API architecture and a clean web interface.
            </p>
            <div className="mt-10 flex items-center justify-center gap-4">
              {user ? (
                <Link
                  href="/dashboard"
                  className="rounded-xl bg-white px-8 py-3 text-sm font-semibold text-brand-700 shadow-sm hover:bg-brand-50 transition-colors"
                >
                  Go to Dashboard
                </Link>
              ) : (
                <>
                  <Link
                    href="/auth/register"
                    className="rounded-xl bg-white px-8 py-3 text-sm font-semibold text-brand-700 shadow-sm hover:bg-brand-50 transition-colors"
                  >
                    Get Started Free
                  </Link>
                  <Link
                    href="/auth/login"
                    className="rounded-xl border border-white/30 px-8 py-3 text-sm font-semibold text-white hover:bg-white/10 transition-colors"
                  >
                    Sign In
                  </Link>
                </>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section className="bg-gray-50 py-20">
        <div className="mx-auto max-w-6xl px-4">
          <div className="text-center mb-16">
            <h2 className="text-3xl font-bold text-gray-900 sm:text-4xl">
              Everything You Need for Vedic Astrology
            </h2>
            <p className="mt-4 text-lg text-gray-600">
              Built for astrologers, researchers, and developers who work with Jyotish.
            </p>
          </div>
          <div className="grid gap-8 sm:grid-cols-2 lg:grid-cols-3">
            {features.map((feature) => (
              <div
                key={feature.title}
                className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm hover:shadow-md transition-shadow"
              >
                <div className="mb-4 text-3xl">{feature.icon}</div>
                <h3 className="text-lg font-semibold text-gray-900 mb-2">
                  {feature.title}
                </h3>
                <p className="text-sm text-gray-600 leading-relaxed">
                  {feature.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Technology Section */}
      <section className="bg-white py-20">
        <div className="mx-auto max-w-6xl px-4">
          <div className="text-center mb-16">
            <h2 className="text-3xl font-bold text-gray-900 sm:text-4xl">
              Modern Tech Stack
            </h2>
            <p className="mt-4 text-lg text-gray-600">
              Production-ready SaaS architecture from day one.
            </p>
          </div>
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: "Backend", value: "FastAPI + Python 3.12" },
              { label: "Frontend", value: "Next.js 14 + Tailwind CSS" },
              { label: "Database", value: "PostgreSQL + SQLAlchemy" },
              { label: "Auth", value: "JWT + RBAC + Refresh" },
            ].map((tech) => (
              <div
                key={tech.label}
                className="rounded-lg border border-gray-100 bg-gray-50 p-4 text-center"
              >
                <p className="text-xs uppercase tracking-wider text-gray-500 mb-1">
                  {tech.label}
                </p>
                <p className="text-sm font-semibold text-gray-900">{tech.value}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="bg-brand-700 py-20">
        <div className="mx-auto max-w-4xl px-4 text-center">
          <h2 className="text-3xl font-bold text-white sm:text-4xl">
            Ready to explore the stars?
          </h2>
          <p className="mt-4 text-lg text-brand-100">
            Create your first birth chart in seconds. No credit card required.
          </p>
          <div className="mt-8">
            {user ? (
              <Link
                href="/charts/new"
                className="inline-flex items-center rounded-xl bg-white px-8 py-3 text-sm font-semibold text-brand-700 shadow-sm hover:bg-brand-50 transition-colors"
              >
                Create a Birth Chart
              </Link>
            ) : (
              <Link
                href="/auth/register"
                className="inline-flex items-center rounded-xl bg-white px-8 py-3 text-sm font-semibold text-brand-700 shadow-sm hover:bg-brand-50 transition-colors"
              >
                Get Started Free
              </Link>
            )}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-gray-200 bg-white py-8">
        <div className="mx-auto max-w-6xl px-4 text-center text-sm text-gray-500">
          <p>&copy; {new Date().getFullYear()} Luck Jyotish Platform. All rights reserved.</p>
        </div>
      </footer>
    </div>
  );
}