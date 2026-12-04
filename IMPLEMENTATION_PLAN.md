# Implementation Plan — Luck Vedic Astrology SaaS (Launch-Ready)

**Target:** Make the platform fully live for all user types
**Date:** 2026-12-03
**Branch:** main
**Strategy:** Fix → Feature → Polish — no feature work until tests green and P0 security done

---

## User Types & What Each Needs

| User Type | Must Have to Go Live |
|-----------|----------------------|
| **End User (free)** | Register/login, create birth chart, view planetary positions, dasha, transits, yogas, matchmaking, dashboard |
| **End User (paid)** | All free features + PDF reports, unlimited charts, priority matchmaking |
| **Admin** | User management, tenant management, role/permission control, platform settings, billing oversight, audit logs |
| **Astrologer** (Phase 2) | Profile, booking calendar, chat, payment split, rating |

---

## Phase 0: Fix What's Broken (Week 1)

**Goal:** Tests green, no regressions, CI passes cleanly.

| # | Task | Files | Done When |
|---|------|-------|-----------|
| F1 | Fix test fixture password length | `backend/tests/conftest.py` | All tests pass with 12+ char password |
| F2 | Fix CI `continue-on-error` on frontend lint/test | `.github/workflows/ci.yml` | CI fails on lint/test failures |
| F3 | Wire email service into forgot-password flow | `backend/apps/auth/router.py`, `backend/api/app.py` | Password reset token sent via email, not returned in API |
| F4 | Add email router to FastAPI app | `backend/api/app.py` | `POST /api/email/test` sends a test email |

---

## Phase 1: Security Hardening (Weeks 1-2)

**Goal:** Pass a basic security review. No feature work until this phase is done.

| # | Task | Priority | Files | Done When |
|---|------|----------|-------|-----------|
| S1 | Enforce strong password policy on register/reset | P0 | `backend/apps/auth/schemas.py`, `backend/core/password_strength.py` | Register rejects `< 12 chars`, breached passwords blocked |
| S2 | Add CSP, X-Frame-Options, Referrer-Policy headers | P0 | `backend/core/middleware.py` or new `security_headers.py` | All responses carry security headers |
| S3 | Move refresh tokens to DB (server-side) | P0 | `backend/apps/auth/`, new migration | Refresh tokens in DB table, client stores only opaque ID |
| S4 | Fix docker-compose dev JWT secret | P0 | `docker-compose.yml`, `backend/Dockerfile` | Secret from env, not hardcoded |
| S5 | Add XSS sanitization on user-facing text fields | P0 | `backend/apps/chart/schemas.py`, `backend/apps/auth/schemas.py` | `<script>` in chart name gets stripped |
| S6 | Add Next.js middleware for route protection | P0 | `frontend/middleware.ts` | Unauthenticated users redirected from `/dashboard`, `/charts`, `/admin` |
| S7 | Add role-gated admin pages on frontend | P1 | `frontend/app/admin/layout.tsx`, `frontend/lib/auth.ts` | Non-admin users redirected away from `/admin/*` |
| S8 | Add GDPR data export + delete endpoints | P1 | `backend/apps/auth/router.py`, new `gdpr_router.py` | `GET /api/gdpr/export` returns JSON, `DELETE /api/gdpr/me` hard-deletes |
| S9 | Add data retention policy config | P1 | `backend/core/seeder.py`, `backend/apps/settings/` | Settings row for `retention_days`, periodic purge documented |
| S10 | Wire Sentry SDK | P1 | `backend/api/app.py` | Errors sent to Sentry in non-dev envs |
| S11 | Add audit log hash chain (tamper-proof) | P2 | `backend/apps/auth/models.py`, new migration | Each audit entry hashes previous entry's ID+hash |

---

## Phase 2: Billing & Payments (Weeks 3-4)

**Goal:** Users can upgrade, be charged, and have feature gates enforced.

| # | Task | Files | Done When |
|---|------|-------|-----------|
| B1 | Create billing models (Subscription, Invoice, PaymentIntent) | `backend/apps/billing/models.py`, new migration | Tables exist with tenant_id FK |
| B2 | Stripe Customer + Subscription creation | `backend/apps/billing/service.py`, `backend/apps/billing/router.py` | `POST /api/billing/subscribe` returns checkout URL |
| B3 | Stripe webhook handler (checkout, invoice, cancel) | `backend/apps/billing/webhooks.py`, `backend/api/app.py` | Webhook updates DB on payment.success |
| B4 | Plan-gated feature enforcement (middleware) | `backend/apps/billing/dependencies.py` | Free users get 403 on report generation if limit exceeded |
| B5 | Usage metering (chart count, API calls) | `backend/apps/billing/metering.py` | Counter increments on chart create, checks against plan limit |
| B6 | Billing frontend page (plan selector, upgrade, cancel) | `frontend/app/billing/page.tsx` | User sees current plan, can upgrade or cancel |
| B7 | Invoice PDF generation | `backend/apps/billing/invoices.py` | `GET /api/billing/invoices/{id}/pdf` returns PDF |
| B8 | Dunning & grace period handling | `backend/apps/billing/service.py` | Failed payment → grace period → suspended → cancelled |

---

## Phase 3: Astrology Engine Validation (Week 4-5)

**Goal:** Every calculation verified against known reference values.

| # | Task | Files | Done When |
|---|------|-------|-----------|
| A1 | Swiss Ephemeris reference test suite | `backend/tests/test_ephemeris.py` | 20+ known planet positions match within 0.01° |
| A2 | Ayanamsa validation (Lahiri, Raman, KP) | `backend/tests/test_ayanamsa.py` | Each system matches published values |
| A3 | House system validation (Placidus, Whole-Sign, Equal) | `backend/tests/test_houses.py` | House cusps match known values |
| A4 | Dasha calculation validation | `backend/tests/test_dasha.py` | Vimshottari start periods match published data |
| A5 | Transit orb configuration | `backend/apps/astrology/transits.py` | Orb varies by aspect type (conjunction 10°, opposition 8°, etc.) |
| A6 | Yoga detection validation (12+ yogas) | `backend/tests/test_yoga.py` | Each yoga detection matches published rule |
| A7 | Ephemeris position caching (Redis) | `backend/core/cache.py`, `backend/apps/ephemeris/` | Cached positions serve within 24h without recalc |

---

## Phase 4: Reports & PDF (Week 5)

**Goal:** Users can download professional-quality reports.

| # | Task | Files | Done When |
|---|------|-------|-----------|
| R1 | Birth chart PDF report (polish existing) | `backend/apps/reports/service.py` | 5+ page PDF with chart, planets, houses, aspects |
| R2 | Kundali matching PDF report | `backend/apps/reports/service.py` | Ashtakoot score, guna matching, dasha compatibility |
| R3 | Yearly prediction PDF report | `backend/apps/reports/service.py` | Transit-based yearly forecast with monthly breakdown |
| R4 | White-label branding on reports | `backend/apps/reports/templates.py` | Tenant logo, colors, custom header on PDF |
| R5 | Multi-language report generation | `backend/apps/reports/service.py` | Report text in selected locale (EN, HI, SA, TE, TA, KN, ML) |
| R6 | Report download + history in frontend | `frontend/app/reports/page.tsx` | User sees past reports, can regenerate and download |

---

## Phase 5: Notifications & Email (Week 5-6)

**Goal:** Users get notified of important events.

| # | Task | Files | Done When |
|---|------|-------|-----------|
| N1 | Wire email service into all flows | `backend/apps/auth/router.py`, `backend/apps/email/service.py` | Welcome email, password reset, chart ready emails all sent |
| N2 | Email templates (i18n) | `backend/apps/email/templates/` | Each template in 7 languages |
| N3 | In-app notification center (frontend) | `frontend/app/notifications/page.tsx`, `frontend/components/` | Badge counter, notification list, mark-as-read |
| N4 | Async report generation with notification | `backend/apps/reports/service.py`, new `backend/apps/jobs/` | Long reports generate in background, user gets notification when ready |

---

## Phase 6: Frontend Completeness (Weeks 6-7)

**Goal:** Every page from PLAN.md exists and works.

| # | Task | Files | Done When |
|---|------|-------|-----------|
| F6-1 | Chart detail page with visualization | `frontend/app/charts/[id]/page.tsx` | Planetary positions displayed with chart diagram |
| F6-2 | Predictions page with transit timeline | `frontend/app/predictions/page.tsx` | Current transits with aspect interpretation |
| F6-3 | Kundali matching page | `frontend/app/matching/page.tsx` | Two birth charts → compatibility score with breakdown |
| F6-4 | User settings page | `frontend/app/settings/page.tsx` | Profile edit, language, password change, 2FA toggle |
| F6-5 | Admin tenants page | `frontend/app/admin/tenants/page.tsx` | Tenant CRUD, plan assignment, branding editor |
| F6-6 | shadcn/ui components installed | `frontend/components/ui/` | Button, Input, Card, Table, Dialog, Select, Toast |
| F6-7 | Proper loading/error states on all pages | All pages | Skeleton loading, retry on error, toast on success |

---

## Phase 7: Observability & Ops (Week 7-8)

**Goal:** You can see what's happening in production and catch problems fast.

| # | Task | Files | Done When |
|---|------|-------|-----------|
| O1 | Structured JSON logging with tenant/user context | `backend/core/logging.py`, all routers | Each log line has `{"tenant": "...", "user": "...", "level": "..."}` |
| O2 | Prometheus metrics endpoint | `backend/api/app.py`, new `metrics_router.py` | `/metrics` exposes request latency, error rate, cache hit rate |
| O3 | Health check with DB/Redis connectivity | `backend/api/app.py` | `/health` returns DB/Redis status |
| O4 | Request tracing (OpenTelemetry) | `backend/api/app.py` | Trace ID propagated through request lifecycle |
| O5 | Connection pooling monitoring | `backend/core/database.py` | Log pool size and active connections periodically |
| O6 | Migration rollback testing in CI | `.github/workflows/ci.yml` | CI runs `alembic downgrade -1` then `alembic upgrade head` |
| O7 | Production seed data | `backend/core/seeder.py` | Default tenant, roles, permissions, system settings seeded on first run |

---

## Phase 8: i18n & Localization (Week 8)

**Goal:** Platform works in 7 languages.

| # | Task | Files | Done When |
|---|------|-------|-----------|
| I1 | Backend translation files (JSON) | `backend/apps/i18n/locales/` | All user-facing strings in EN, HI, SA, TE, TA, KN, ML |
| I2 | Frontend i18n (next-intl) | `frontend/i18n/`, `frontend/app/` | All UI text switches with locale |
| I3 | RTL support (Urdu, Arabic) | `frontend/tailwind.config.ts`, CSS | Layout mirrors for RTL languages |
| I4 | Astrology term glossary per language | `backend/apps/i18n/glossary.py` | Planet names, house names, yoga names in each language |

---

## Phase 9: AI & Chat (Weeks 9-10)

**Goal:** Users can get AI-powered predictions via chat.

| # | Task | Files | Done When |
|---|------|-------|-----------|
| AI1 | LLM integration (OpenAI API or local model) | `backend/apps/ai/service.py` | Service can generate text from chart data |
| AI2 | Prompt engineering for predictions | `backend/apps/ai/prompts.py` | Prompts for daily prediction, yearly forecast, career, marriage, health |
| AI3 | WebSocket chat handler | `backend/apps/chat/websocket.py` | Real-time bidirectional chat |
| AI4 | Tier-gated chat limits | `backend/apps/chat/dependencies.py` | Free: 5 messages/day, Pro: unlimited |
| AI5 | Chat frontend | `frontend/app/chat/page.tsx` | Chat UI with message history, typing indicator |
| AI6 | RAG over classical texts | `backend/apps/ai/rag.py`, pgvector extension | AI can cite Brihat Parashara, Jaimini, etc. |

---

## Phase 10: Astrologer Marketplace (Weeks 10-11)

**Goal:** Human astrologers can offer consultations.

| # | Task | Files | Done When |
|---|------|-------|-----------|
| M1 | Astrologer profile models | `backend/apps/marketplace/models.py`, migration | Profile, specialization, rating, availability |
| M2 | Booking calendar system | `backend/apps/marketplace/booking.py` | Time slot management, timezone handling |
| M3 | Payment split (platform commission) | `backend/apps/billing/service.py` | Payment split on checkout |
| M4 | Astrologer frontend | `frontend/app/marketplace/page.tsx`, `frontend/app/astrologer/` | Astrologer cards, booking flow, profile page |
| M5 | Rating & review system | `backend/apps/marketplace/reviews.py` | 5-star rating, written review, admin moderation |

---

## Phase 11: Deployment & Launch (Weeks 11-12)

**Goal:** Deploy to production and let real users in.

| # | Task | Files | Done When |
|---|------|-------|-----------|
| D1 | Production Dockerfiles (multi-stage, optimized) | `backend/Dockerfile`, `frontend/Dockerfile` | Images < 500MB, non-root user, healthcheck |
| D2 | Production docker-compose (nginx reverse proxy + TLS) | `docker-compose.prod.yml` | nginx terminates TLS, proxies to backend:8000 and frontend:3000 |
| D3 | Let's Encrypt certificate automation | `docker-compose.prod.yml`, `nginx/` | Certbot container renews certs automatically |
| D4 | CI/CD pipeline (auto-deploy on merge to main) | `.github/workflows/deploy.yml` | Push to prod registry + SSH deploy on merge |
| D5 | Staging environment | `docker-compose.staging.yml` | Separate staging env for pre-launch testing |
| D6 | Backup strategy (pg_dump cron) | `scripts/backup.sh`, cron or GitHub Actions | Daily encrypted backups to S3, 30-day retention |
| D7 | Load testing (1000 concurrent users) | `scripts/load-test.sh` or k6 script | All endpoints stay under 2s p95 |
| D8 | Security audit (OWASP top 10) | Manual + automated scan | No critical or high findings |
| D9 | Documentation (API docs, tenant setup, architecture) | `docs/`, `README.md` | OpenAPI spec, architecture diagram, deployment guide |

---

## Phase 12: Test Coverage (Throughout — Catch-Up Sprint)

**Goal:** High coverage on critical paths.

| # | Task | Files | Done When |
|---|------|-------|-----------|
| T1 | Auth tests → 90%+ | `backend/tests/test_auth.py` | Cover register, login, refresh, logout, MFA, forgot/reset |
| T2 | RBAC tests → 90%+ | `backend/tests/test_rbac.py` | Cover role CRUD, permission check, role-assignment |
| T3 | Astrology engine tests → 80%+ | `backend/tests/test_*.py` | Ephemeris, houses, dasha, yoga, matchmaking |
| T4 | Multi-tenant isolation tests → 100% | `backend/tests/test_tenant.py` | Cross-tenant data never leaks |
| T5 | API integration tests → 80%+ | `backend/tests/test_api_endpoints.py` | Full request-response cycles for all routes |
| T6 | Frontend component tests → 70%+ | `frontend/__tests__/` | Auth forms, chart form, dashboard |
| T7 | E2E user journeys (5 critical paths) | `e2e/` with Playwright | Register → create chart → view chart → generate report → download |

---

## Execution Order & Dependencies

```
Phase 0 (Fix)     → Week 1
     ↓
Phase 1 (Security) → Weeks 1-2  (can overlap F1-F4 in Week 1)
     ↓
Phase 2 (Billing)  → Weeks 3-4
     ↓
Phase 3 (Engine)   → Weeks 4-5  (can overlap B6-B8)
     ↓
Phase 4 (Reports)  → Week 5     (depends on A1-A7 for data accuracy)
     ↓
Phase 5 (Email)    → Weeks 5-6  (can overlap Phase 4)
     ↓
Phase 6 (Frontend) → Weeks 6-7  (depends on B6, R1-R6)
     ↓
Phase 7 (Ops)      → Weeks 7-8  (can overlap Phase 6)
     ↓
Phase 8 (i18n)     → Week 8
     ↓
Phase 9 (AI)       → Weeks 9-10 (NICE-TO-HAVE for launch)
     ↓
Phase 10 (Market)  → Weeks 10-11 (NICE-TO-HAVE for launch)
     ↓
Phase 11 (Deploy)  → Weeks 11-12
     ↓
Phase 12 (Tests)   → Throughout (catch up before each phase)
```

### Minimum Viable Launch (Weeks 1-8)
To get the platform live for **free + paid users + admin**:
- **Phase 0 + 1 + 2 + 3 + 4 + 5 + 6 + 7 + 8** = ~8 weeks
- Phase 9 (AI) and Phase 10 (Marketplace) are post-launch features
- Phase 11 (Deploy) starts in parallel with Phase 7

### What Can Launch Immediately (Week 1)
If you want to get something live NOW:
- Phase 0 fixes (1-2 days)
- Phase 1 tasks S1-S6 (2-3 days)
- A minimal `docker-compose.prod.yml` with nginx + TLS
- **Result:** Users can register, create charts, view readings — no billing yet

---

## Per-Task Template

Every task follows this workflow:
1. **Write test** — fails against current code
2. **Implement** — smallest change that makes the test pass
3. **Verify** — full test suite passes, no regressions
4. **Commit** — conventional commit message
5. **Update tracker** — mark ✅ with commit hash

**Commit format:**
```
<type>(<scope>): <subject>

<body with context>

Co-Authored-By: Euron Code <noreply@euron.ai>
```

Types: `feat`, `fix`, `security`, `refactor`, `test`, `chore`, `docs`, `ci`
Scopes: `auth`, `tenant`, `rbac`, `ephemeris`, `chart`, `billing`, `email`, `frontend`, `ci`, `security`, `db`, `reports`, `ai`, `marketplace`

---

## Current Status (2026-12-03)

| Phase | Status | Tasks Done | Tasks Total |
|-------|--------|------------|-------------|
| Phase 0: Fix | ❌ 0/4 | 0 | 4 |
| Phase 1: Security | ⚠️ Partial (S1-S5, S8-S10 done from previous work) | ~5/11 | 11 |
| Phase 2: Billing | ❌ 0/8 | 0 | 8 |
| Phase 3: Engine | ❌ 0/7 | 0 | 7 |
| Phase 4: Reports | ⚠️ Partial (basic PDF exists) | 0.5/6 | 6 |
| Phase 5: Notifications | ⚠️ Partial (models exist, email not wired) | 0/4 | 4 |
| Phase 6: Frontend | ⚠️ Partial (auth + charts + admin exist) | 3/7 | 7 |
| Phase 7: Ops | ⚠️ Partial (basic logging exists) | 0/7 | 7 |
| Phase 8: i18n | ❌ 0/4 | 0 | 4 |
| Phase 9: AI | ❌ 0/6 | 0 | 6 |
| Phase 10: Marketplace | ❌ 0/5 | 0 | 5 |
| Phase 11: Deploy | ❌ 0/9 | 0 | 9 |
| Phase 12: Tests | ⚠️ Partial (basic tests exist) | 0/7 | 7 |
| **Total** | | **~9.5/74** | **74** |

**Overall completion: ~13%**

---

*Last Updated: 2026-12-03*
