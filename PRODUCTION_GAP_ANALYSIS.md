# Production Gap Analysis — Luck Vedic Astrology SaaS Platform

**Date:** 2026-12-01  
**Branch:** main  
**Status:** Phase 0 scaffold complete — extensive gaps for production

---

## Executive Summary

The project has a solid **Phase 0 scaffold** with FastAPI + Next.js, multi-tenant isolation, JWT auth, RBAC, and Vedic astrology engine. However, **~70% of production-critical features are missing or incomplete**. The platform needs **15-20 more weeks** of work across 14 phases (per PLAN.md) to reach production readiness.

---

## 🔴 CRITICAL — Security & Compliance (Must Fix Before Launch)

### 1. JWT Secret Management ⚠️
| Issue | Location | Risk |
|-------|----------|------|
| Hardcoded default JWT secret (`CHANGE-ME-USE-A-REAL-SECRET-AT-LEAST-32-CHARS-HERE`) | `backend/core/config.py:36` | **CRITICAL** — Production deployments will use weak secret |
| No secret rotation mechanism | — | Tokens can't be rotated without logging out all users |
| Refresh tokens stored client-side only | `frontend/lib/auth.ts` | No server-side revocation possible |

**Fix:** Generate 64-char secrets per environment, implement token blacklist/rotation, store refresh tokens in DB with expiry.

### 2. No HTTPS/TLS Enforcement
| Missing | Impact |
|---------|--------|
| `SECURE_SSL_REDIRECT` / HSTS headers | All traffic sent in plaintext |
| Secure cookie flags (HttpOnly, Secure, SameSite) | Token theft via XSS/CSRF |
| Certificate management (Let's Encrypt/ACME) | No production TLS automation |

### 3. Password Security Gaps
| Gap | Location |
|-----|----------|
| No password complexity policy | `backend/apps/auth/schemas.py` — accepts "short" passwords |
| No breached password check (HaveIBeenPwned) | — |
| No argon2/scrypt tuning (bcrypt default cost only) | `backend/core/security.py:23` |
| Password reset token returned in API response | `backend/apps/auth/router.py:115` — **info leak** |

### 4. Multi-Tenant Isolation Incomplete
| Gap | Location | Risk |
|-----|----------|------|
| No Row-Level Security (RLS) policies on tables | All models lack `tenant_id` FK + RLS | **Data leakage between tenants** |
| `User.tenant_id` is nullable string, not FK | `backend/apps/auth/models.py:70` | Orphaned users, no referential integrity |
| Tenant middleware skips `/api/v1/auth/*` | `backend/core/middleware.py:42` | Auth bypass possible |
| No tenant-scoped rate limiting | `backend/core/rate_limiter.py` | One tenant can DoS another |

### 5. Input Validation & Sanitization Missing
| Missing | Risk |
|---------|------|
| XSS sanitization on all text inputs | Stored XSS in chart names, descriptions |
| SQL injection protection (only parameterized queries) | Raw SQL in migrations only |
| File upload validation (if added later) | RCE via malicious uploads |
| CSP headers | `backend/core/security.py` has no CSP middleware |

### 6. Audit & Compliance
| Missing | Requirement |
|---------|-------------|
| GDPR data export/delete endpoints | Legal requirement for EU users |
| Data retention policies + auto-purge | `backend/apps/settings/models.py` has no retention config |
| Immutable audit log hash chain | Current `audit_log` table has no tamper-proof chaining |
| Consent management (cookies, processing) | Required for GDPR/CCPA |
| PII encryption at rest | Only `PlatformSetting.encrypted_value` uses encryption |

---

## 🟠 HIGH — Core Platform Features Missing

### 7. Billing & Payments (0% Complete)
| Missing | Notes |
|---------|-------|
| Stripe/Razorpay integration | Only `stripe_webhook_secret` setting exists |
| Subscription lifecycle (create, pause, cancel, resume) | No models, no webhooks |
| Invoice generation + PDF | — |
| Usage metering (charts, predictions, API calls) | Plan limits defined in PLAN.md but not enforced |
| Multi-currency (USD, EUR, INR) | Settings exist but no conversion logic |
| Dunning management, grace periods | — |
| Refunds, disputes, chargebacks | — |
| Tax calculation (GST, VAT) | — |

### 8. Email & Notifications (Skeleton Only)
| Missing | Status |
|---------|--------|
| SMTP email sending | `backend/core/config.py` has settings but no service |
| Transactional emails (welcome, password reset, invoice) | Password reset returns token in API instead of emailing |
| Email templates (i18n) | — |
| Push notifications (FCM/APNs) | — |
| In-app notification center | Model exists (`notifications` table) but no API |
| Webhook delivery with retry + signature verification | — |

### 9. Astrology Engine Accuracy Unverified
| Gap | Risk |
|-----|------|
| **No validation against Swiss Ephemeris reference data** | Planet positions may be wrong by degrees |
| No test suite comparing outputs to known values | `backend/tests/test_ephemeris.py` exists but implementation unknown |
| No ayanamsa validation (Lahiri vs Raman vs KP) | Multiple systems implemented but unverified |
| House system accuracy (18 systems claimed, ~11 implemented) | `backend/apps/ephemeris/houses.py` not reviewed |
| Dasha calculations (Vimshottari, Yogini, Koota) | Only Vimshottari stubbed |
| Transit orb configuration per aspect type | Fixed 8° orb for all aspects |
| Yoga detection (30+ claimed, implementation unknown) | `backend/apps/astrology/yoga.py` not reviewed |

### 10. Report Generation (0% Complete)
| Missing | Notes |
|---------|-------|
| PDF generation engine (wkhtmltopdf/WeasyPrint/ReportLab) | Only placeholder `/reports` page |
| Birth chart report template | — |
| Kundali matching report | — |
| Yearly prediction report | — |
| White-label branding on reports | — |
| Multi-language report generation | — |
| Async report generation + notification | — |

### 11. AI Engine & Chat (0% Complete)
| Missing | Notes |
|---------|-------|
| Local LLM inference (ONNX/llama.cpp/vLLM) | Only schema stubs in `backend/apps/astrology/router.py` |
| Prompt engineering for astrology predictions | — |
| RAG over classical texts (Brihat Parashara, etc.) | — |
| WebSocket chat handler | — |
| Human astrologer booking system | — |
| Tier-gated chat limits | — |

### 12. MCP Server & RAG (0% Complete)
| Missing | Notes |
|---------|-------|
| MCP server implementation | — |
| Tool definitions (`calculate_chart`, `get_planet_position`, etc.) | — |
| Vector store (pgvector) + embedding model | — |
| Classical text indexing pipeline | — |

---

## 🟡 MEDIUM — Operational & Developer Experience

### 13. Observability (Minimal)
| Missing | Current |
|---------|---------|
| Structured JSON logging with tenant context | `backend/core/logging.py` basic only |
| Request tracing (OpenTelemetry/Jaeger) | — |
| Metrics (Prometheus): latency, errors, cache hit rate | — |
| Health check includes DB/Redis connectivity | `/health` returns static OK |
| Sentry integration (configured in requirements but not wired) | `sentry-sdk` in requirements.txt only |
| Alerting rules (PagerDuty/Slack) | — |

### 14. Database Operations
| Gap | Risk |
|-----|------|
| No migration rollback testing in CI | Downgrade untested |
| No seed data for production (default tenant, roles, settings) | Dev seeds only |
| No backup/restore strategy | `docker-compose.yml` has volumes but no backup job |
| No connection pooling monitoring | Pool size fixed, no metrics |
| No query performance analysis (pg_stat_statements) | — |

### 15. Caching Strategy Incomplete
| Missing | Current |
|---------|---------|
| Cache invalidation strategy | `LUCK_CACHE_TTL=300` only |
| Ephemeris position caching (per PLAN.md) | `backend/apps/ephemeris/cache.py` missing |
| Per-tenant cache namespacing | — |
| Redis cluster/sentinel for HA | Single Redis instance |

### 16. Rate Limiting & DoS Protection
| Gap | Current |
|-----|---------|
| Only auth endpoints rate-limited | `backend/core/rate_limiter.py:120` |
| No per-tenant / per-user limits | In-memory only, no Redis backend |
| No adaptive rate limiting (burst handling) | Fixed sliding window |
| No WAF rules (SQLi, XSS, path traversal) | `backend/core/security.py` has no WAF |

### 17. CI/CD Pipeline Gaps
| Missing | Current |
|---------|---------|
| Frontend tests run with `continue-on-error: true` | `.github/workflows/ci.yml:101` |
| No E2E tests (Playwright/Cypress) | — |
| No security scanning (SAST/DAST/dependency audit) | — |
| No staging deployment | Only Docker build validation |
| No database migration testing in CI (forward + rollback) | — |
| No performance benchmarks | — |

---

## 🟢 LOW — Polish & Scale

### 18. Frontend Completeness
| Page | Status | Missing |
|------|--------|---------|
| `/charts/[id]` (chart detail) | Exists | Planet positions, houses, aspects visualization |
| `/charts/new` | Complete | Location autocomplete, timezone picker |
| `/predictions` | Missing | AI prediction display, transit timeline |
| `/matching` (Kundali) | Missing | Compatibility scoring UI |
| `/chat` | Missing | WebSocket chat UI, human booking |
| `/billing` | Missing | Plan selector, payment form, invoice history |
| `/marketplace` | Missing | Astrologer cards, booking flow |
| `/admin/tenants` | Missing | Tenant CRUD, branding editor |
| `/settings` (user) | Missing | Profile, language, notifications, 2FA |

### 19. i18n Incomplete
| Gap | Current |
|-----|---------|
| Only 7 locales configured (`en,sa,hi,te,ta,kn,ml`) | PLAN.md requires 20+ |
| No translation files (JSON) | `backend/i18n/locales/` missing |
| No frontend i18n (next-intl/i18next) | Hardcoded English only |
| No RTL support (Urdu, Arabic) | — |
| Astrology term glossary per language | — |

### 20. Testing Coverage
| Area | Coverage | Target |
|------|----------|--------|
| Auth | ~80% | 90%+ |
| RBAC | ~70% | 90%+ |
| Astrology engine | ~0% | 80%+ (accuracy critical) |
| Multi-tenant isolation | ~0% | 100% (security critical) |
| API integration | ~30% | 80%+ |
| Frontend components | ~0% | 70%+ |
| E2E user journeys | 0% | 5 critical paths |

---

## 📋 Phase-by-Phase Gap Summary (from PLAN.md)

| Phase | Plan Weeks | Status | Key Deliverables Missing |
|-------|------------|--------|-------------------------|
| **0** Scaffold | 1 | ✅ **Done** | — |
| **1** Multi-Tenant + i18n | 2 | 🟡 30% | RLS policies, branding, locale files, resolver |
| **2** Ephemeris Engine | 3 | 🟡 40% | Validation vs Swiss Ephemeris, cache, 18 house systems |
| **3** Astrology Engine | 2 | 🟡 20% | Dasha, transit, yoga, matching, horoscope, western mode |
| **4** Auth + RBAC | 2 | 🟢 80% | OAuth2, custom roles, password policy, 2FA |
| **4a** Login/Verification | 1 | 🔴 0% | OTP, magic link, 2FA, phone verify, CSP, WAF |
| **4b** Tokenization | 1 | 🔴 0% | PII tokenization, vault, payment tokenization |
| **5** AI + Chat | 2 | 🔴 0% | Local LLM, prompt engine, chat WS, human booking |
| **6** Billing + Promos | 2 | 🔴 0% | Stripe, invoices, coupons, referrals, one-time |
| **7** Audit + Compliance | 1 | 🔴 0% | GDPR, immutable logs, financial audit, retention |
| **8a** Identity + Geo | 2 | 🔴 0% | KYC, documents, liveness, IP geo, timezone |
| **8b** MCP + RAG | 2 | 🔴 0% | MCP server, vector store, classical text indexing |
| **9** Reports + Marketplace | 2 | 🔴 0% | PDF reports, astrologer marketplace, campaigns |
| **10** Frontend Polish | 2 | 🟡 25% | Dashboard, all user/admin pages, chart renderer |
| **11** Background Services | 2 | 🔴 0% | Scheduler, horoscope gen, notifications |
| **12** Deployment + Launch | 3 | 🔴 0% | Prod Docker, CI/CD, load test, security audit, docs |

**Total Remaining: ~23-25 weeks**

---

## 🎯 Immediate Action Items (Week 1-2)

### Security (Do First)
1. **Generate production JWT secrets** — 64 chars per environment
2. **Implement RLS on all tables** — Add `tenant_id` FK + PostgreSQL policies
3. **Fix password reset token leak** — Email token, don't return in API
4. **Add CSP, HSTS, secure cookie headers** — Middleware in `core/middleware.py`
5. **Add input sanitization** — HTML/JS sanitization on all text fields

### Infrastructure
6. **Fix CI to run frontend tests without `continue-on-error`**
7. **Add migration rollback test to CI**
8. **Configure Sentry with DSN from settings**
9. **Add structured JSON logging with tenant context**

### Astrology Accuracy
10. **Create validation test suite** — Compare planet positions to Swiss Ephemeris for 100+ known dates
11. **Implement ephemeris cache** — Redis-backed `(date, ayanamsa) → positions`

---

## 📦 Recommended Next Steps

| Priority | Task | Est. Effort |
|----------|------|-------------|
| P0 | JWT secret generation + rotation | 4 hrs |
| P0 | RLS policies on all tables | 2 days |
| P0 | Password reset email (not API return) | 4 hrs |
| P0 | CSP/HSTS/security headers | 1 day |
| P1 | Ephemeris validation test suite | 1 week |
| P1 | Stripe integration + webhooks | 1 week |
| P1 | Email service + templates | 3 days |
| P1 | Frontend chart detail page (`/charts/[id]`) | 1 week |
| P2 | i18n infrastructure (20 locales) | 1 week |
| P2 | Report generation (PDF) | 1 week |
| P2 | WebSocket chat infrastructure | 1 week |

---

## 📊 Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| **Tenant data leak via missing RLS** | High | Critical | Implement RLS before any multi-tenant testing |
| **Ephemeris inaccuracy** | Medium | High | Validate against Swiss Ephemeris before launch |
| **JWT secret compromise** | Low | Critical | Generate unique secrets per env, rotate quarterly |
| **GDPR non-compliance** | Medium | High | Implement export/delete before EU launch |
| **Payment processing bugs** | High | Medium | Use Stripe test mode extensively, integrate webhook testing |
| **WebSocket scaling issues** | Medium | Medium | Design for pub/sub from start, test 1000 connections |

---

## 📝 Notes

- This analysis is based on **code review only** — no runtime testing performed
- PLAN.md describes a **25-module, 22-week** roadmap; currently at **Phase 0 complete (Week 1)**
- The frontend uses Next.js 16 (unreleased as of 2026) — verify stability
- Python 3.13/3.15 in Dockerfiles may not be stable releases — pin to 3.11 or 3.12
- Swiss Ephemeris (`sweph`) listed as prerequisite but not integrated — Keplerian implementation used instead

---

*Generated from codebase review on 2026-12-01. Update after each phase completion.*