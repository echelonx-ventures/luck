# ASTRO PLATFORM — MASTER BUILD PLAN

> A complete, multi-tenant, white-labeled, multi-lingual, multi-currency astrology SaaS platform.
> Zero external dependencies. Everything built from scratch.
> Updated: 2026-11-22 — expanded to 25 modules (from 10).
> Technology-Agnostic — all language, framework and infrastructure choices are swappable (see Design Principles §6).
> Created: 2026-11-22

---

## VISION

A single codebase that serves:
- **B2B / White-label clients** — each with their own branding, language, currency, subscription tier
- **End users** — birth chart, predictions, horoscope, Kundali matching, transit analysis, yoga/dasha
- **AI Engine** — predictive analytics on top of Vedic + Western astrology
- **AI Chat Consultancy** — real-time AI chat + human astrologer booking, tier-gated
- **Data Platform** — ephemeris engine, planet positions, house systems, all computed server-side
- **Compliance** — GDPR, immutable audit logs, data retention, financial audit trail
- **Extensibility** — MCP server for tool-use protocol, RAG over classical texts

---

## TECH STACK

| Layer | Technology | Why |
|---|---|---|
| **Backend** | Language-agnostic (server-side) | Math-heavy (ephemeris, trigonometry); choose any language suited for numerical work (Python, Go, Rust, Java, etc.) |
| **Web API** | REST + WebSocket framework | Async, OpenAPI/Swagger auto-docs, lightweight; pick any framework (FastAPI, Express, Actix, Spring, Gin, etc.) |
| **Frontend** | Modern SPA/SSR framework | SSG + SSR, chart rendering, i18n; pick any framework (Next.js, Nuxt, Remix, SvelteKit, Angular, Vue, etc.) |
| **Database** | Relational DB (PostgreSQL, MySQL, SQLite, CockroachDB, etc.) | Multi-tenant row-level security, JSON/JSONB for flexible tenant configs; any RDBMS with RLS or equivalent tenant isolation |
| **Cache** | In-memory key-value store | Session store, planet position cache, rate limiting, pub/sub; alternatives: Redis, Memcached, HashiCorp Consul KV |
| **Queue** | Async task queue | Background jobs: daily horoscope generation, batch predictions; alternatives: Celery, BullMQ, RabbitMQ, Kafka, Sidekiq |
| **Chart Rendering** | Client-side graphics API | Zero or minimal dependencies, draw birth chart wheels client-side; alternatives: HTML5 Canvas, SVG, WebGL, Chart.js, D3 |
| **Auth** | Token-based + standard protocol | Multi-tenant scoped tokens, full RBAC; alternatives: JWT, Paseto, OAuth2, OIDC (self-hosted or managed) |
| **i18n** | Custom translation engine + message catalogs | No external library, supports 20+ languages |
| **Payments** | Self-hosted billing engine | Stripe/PayPal adapters later, core is internal |
| **AI Engine** | Local LLM inference (any runtime) | Predictions, chart interpretation — runs on-server, no cloud API; alternatives: ONNX Runtime, llama.cpp, vLLM, Ollama, any local model |
| **Embeddings** | Local embedding model (any runtime) | RAG vector embeddings, no external API; alternatives: ONNX sentence-transformer, any local embedding model |
| **WebSocket** | WS framework + pub/sub | Real-time AI chat, live notifications; any WebSocket library + pub/sub backend |

---

## ARCHITECTURE — DIRECTORY TREE

```
luck/
├── backend/
│   ├── core/                   # SHARED FOUNDATION
│   │   ├── config.py           #   Settings, env, tenant loader
│   │   ├── database.py         #   Connection pool, RLS policies
│   │   ├── middleware.py       #   Auth, tenant resolution, i18n
│   │   └── utils.py            #   Common helpers
│   ├── ephemeris/              # PLANET POSITION ENGINE
│   │   ├── planets.py          #   Swiss Ephemeris math (reimplemented)
│   │   ├── houses.py           #   18 house systems (Placidus, Whole Sign, etc.)
│   │   ├── aspects.py          #   Conjunction, sextile, square, trine, opposition
│   │   ├── ayanamsa.py         #   Lahiri, Raman, Krishnamurti, etc.
│   │   └── cache.py            #   Position cache (cache store)
│   ├── astrology/              # VEDIC + WESTERN ASTROLOGY
│   │   ├── birth_chart.py      #   Natal chart calculator
│   │   ├── dasha.py            #   Vimshottari, Yogattari, Koota Dasha
│   │   ├── transit.py          #   Gochar / transit analysis
│   │   ├── yoga.py             #   Raja Yoga, Dhana Yoga, Chandra-Mangal Yoga
│   │   ├── matching.py         #   Kundali matching, Ashtakoot, Nadi, etc.
│   │   ├── horoscope.py        #   Daily/weekly/monthly horoscope generator
│   │   ├── predictions.py      #   Event-level predictions
│   │   └── western.py          #   Western/Sidereal toggle, Tropical zodiac
│   ├── ai/                     # AI ENGINE
│   │   ├── inference.py        #   Local model runner (any runtime: ONNX, llama.cpp, vLLM, etc.)
│   │   ├── prompt_engine.py    #   Dynamic prompt builder from chart data
│   │   ├── predictor.py        #   Combines astro data + AI output
│   │   ├── training.py         #   Fine-tuning pipeline (offline)
│   │   ├── chat.py             #   WebSocket AI chat handler
│   │   └── rag.py              #   RAG retrieval + embeddings
│   ├── tenants/                # MULTI-TENANT / WHITE-LABEL
│   │   ├── models.py           #   Tenant, Branding, Plan, Feature flags
│   │   ├── resolver.py         #   Domain/subdomain → tenant lookup
│   │   ├── branding.py         #   Logo, colors, custom domain support
│   │   └── feature_flags.py    #   Per-tenant feature gating
│   ├── i18n/                   # INTERNATIONALIZATION
│   │   ├── translator.py       #   Message catalog loader
│   │   ├── locales/            #   20+ language files (en, hi, ta, bn, mr, te, kn, ml, gu, pa...)
│   │   └── formatter.py        #   Date/number/decimal formatting per locale
│   ├── billing/                # SUBSCRIPTION, CURRENCY + PROMOTIONS
│   │   ├── plans.py            #   Free, Pro, Business, Enterprise tiers
│   │   ├── invoices.py         #   Invoice generator
│   │   ├── payments.py         #   Payment processor adapter interface
│   │   ├── currency.py         #   Exchange rate manager (self-updated)
│   │   ├── usage.py            #   Per-tenant usage metering
│   │   ├── offers.py           #   Promo codes, discounts, BOGO, bundles
│   │   ├── coupons.py          #   Coupon creation, validation, redemption
│   │   ├── referrals.py        #   Referral tracking, rewards
│   │   └── one_time.py         #   One-time purchases (pay-per-use)
│   ├── auth/                   # AUTHENTICATION & RBAC
│   │   ├── jwt.py              #   JWT token create/verify with tenant scope
│   │   ├── users.py            #   User model, profiles
│   │   ├── oauth.py            #   Self-hosted OAuth2 provider
│   │   ├── rbac.py             #   Role-based access control engine
│   │   ├── roles.py            #   Role definitions, hierarchy
│   │   ├── permissions.py      #   Granular permission matrix
│   │   └── policies.py         #   Permission policies, custom roles
│   ├── login/                  # LOGIN / VERIFICATION
│   │   ├── otp.py              #   Email & SMS OTP generation/verification
│   │   ├── magic_link.py       #   Magic link login flow
│   │   ├── twofa.py            #   2FA / TOTP setup & verification
│   │   ├── phone_verify.py     #   Phone number verification
│   │   └── login_flow.py       #   Unified login orchestration
│   ├── identity/               # IDENTITY & KYC
│   │   ├── kyc.py              #   KYC verification workflow
│   │   ├── profile_verify.py   #   Profile identity verification
│   │   ├── documents.py        #   Document upload, validation, storage
│   │   └── liveness.py         #   Liveness detection (selfie verification)
│   ├── geo/                    # GEOLOCATION & TIMEZONE
│   │   ├── location.py         #   IP-based geolocation lookup
│   │   ├── timezone.py         #   Timezone detection from coordinates
│   │   ├── coords.py           #   Lat/lon → city/country reverse geocode
│   │   └── services.py         #   Location-based service routing
│   ├── security/               # SECURITY HARDENING
│   │   ├── csp.py              #   Content Security Policy headers
│   │   ├── rate_limit.py       #   Per-tenant / per-user rate limiting
│   │   ├── sanitize.py         #   Input sanitization (XSS, injection)
│   │   ├── headers.py          #   Security headers (HSTS, X-Frame, etc.)
│   │   ├── brute_force.py      #   Brute-force detection & lockout
│   │   └── waf.py              #   Lightweight Web Application Firewall rules
│   ├── tokenization/           # DATA TOKENIZATION
│   │   ├── tokenizer.py        #   PII tokenization engine
│   │   ├── vault.py            #   Secure token-vault mapping (encrypted)
│   │   ├── payment_token.py    #   Payment card tokenization
│   │   └── detokenize.py       #   Controlled detokenization with audit
│   ├── chat/                   # AI CHAT CONSULTANCY
│   │   ├── ws_handler.py       #   WebSocket connection manager
│   │   ├── ai_chat.py          #   AI chat session, context window
│   │   ├── human_booking.py    #   Book a human astrologer
│   │   ├── tier_gate.py        #   Tier-gated features (free vs paid)
│   │   ├── conversation.py     #   Conversation history, storage
│   │   └── transcript.py       #   Transcript export (PDF)
│   ├── audit/                  # AUDIT & COMPLIANCE
│   │   ├── logger.py           #   Immutable audit log writer
│   │   ├── gdpr.py             #   GDPR: data export, right to be forgotten
│   │   ├── retention.py        #   Data retention policies, auto-delete
│   │   ├── financial.py        #   Financial audit trail (immutable)
│   │   ├── session_replay.py   #   Session recording & replay
│   │   └── compliance_report.py # Compliance report generator
│   ├── mcp/                    # MCP SERVER (Model Context Protocol)
│   │   ├── server.py           #   MCP server entry point
│   │   ├── tools.py            #   Astrology tools exposed via MCP
│   │   ├── resources.py        #   Resources (ephemeris data, chart data)
│   │   └── prompts.py          #   Pre-built prompts exposed via MCP
│   ├── rag/                    # RAG KNOWLEDGE BASE
│   │   ├── embeddings.py       #   Local embedding model (any runtime)
│   │   ├── vector_store.py     #   DB-native/framework vector similarity search
│   │   ├── indexer.py          #   Index classical texts (Brihat Parashara, etc.)
│   │   ├── retriever.py        #   Semantic retrieval + reranking
│   │   └── corpus/             #   Classical astrology texts (raw)
│   ├── reports/                # REPORT GENERATION
│   │   ├── generator.py        #   PDF report builder (Canvas → PDF)
│   │   ├── birth_report.py     #   Full birth chart report
│   │   ├── matching_report.py  #   Kundali matching report
│   │   └── yearly_report.py    #   Yearly prediction report
│   ├── campaigns/              # CAMPAIGN ENGINE
│   │   ├── engine.py           #   Campaign lifecycle manager
│   │   ├── rules.py            #   Targeting rules (segment, tier, region)
│   │   ├── channels.py         #   Email, push, in-app notification channels
│   │   ├── analytics.py        #   Open rate, CTR, conversion tracking
│   │   └── templates.py        #   Campaign message templates (i18n-aware)
│   ├── marketplace/            # HUMAN ASTROLOGER MARKETPLACE
│   │   ├── astrologer.py       #   Astrologer profiles, verification
│   │   ├── booking.py          #   Appointment scheduling
│   │   ├── review.py           #   Reviews, ratings
│   │   ├── payout.py           #   Payout calculation, commission
│   │   └── availability.py     #   Availability calendar
│   ├── api/                    # REST / GraphQL / gRPC API
│   │   ├── app.py              #   Framework app entry point
│   │   ├── routes/             #   One module per domain
│   │   │   ├── charts.py
│   │   │   ├── predictions.py
│   │   │   ├── tenants.py
│   │   │   ├── billing.py
│   │   │   ├── auth.py
│   │   │   ├── chat.py
│   │   │   ├── audit.py
│   │   │   ├── mcp.py
│   │   │   ├── reports.py
│   │   │   ├── campaigns.py
│   │   │   └── marketplace.py
│   │   ├── schemas.py          #   Validation & request/response models (any framework)
│   │   └── middleware.py       #   CORS, rate-limit, tenant injection
│   └── services/               # BACKGROUND SERVICES
│       ├── scheduler.py        #   Cron-like task runner
│       ├── horoscope_gen.py    #   Daily batch horoscope generation
│       └── notifications.py    #   Email, push notification dispatcher
│
├── frontend/
│   ├── public/                 # Static assets, logos, fonts
│   ├── src/
│   │   ├── app/                # App Router pages (SPA/SSR framework)
│   │   │   ├── (user)/         # User-facing routes
│   │   │   │   ├── page.tsx    # Landing page (white-labeled)
│   │   │   │   ├── chart/page.tsx
│   │   │   │   ├── predictions/page.tsx
│   │   │   │   ├── dashboard/page.tsx
│   │   │   │   ├── chat/page.tsx
│   │   │   │   ├── billing/page.tsx
│   │   │   │   └── marketplace/page.tsx
│   │   │   ├── (admin)/        # Tenant admin panel
│   │   │   │   ├── page.tsx
│   │   │   │   ├── tenants/page.tsx
│   │   │   │   ├── billing/page.tsx
│   │   │   │   ├── audit/page.tsx
│   │   │   │   ├── campaigns/page.tsx
│   │   │   │   └── rbac/page.tsx
│   │   │   ├── api/            # API routes (proxy + SSR)
│   │   │   ├── layout.tsx      # Root layout with i18n provider
│   │   │   └── not-found.tsx
│   │   ├── components/         # React components
│   │   │   ├── chart/          # Birth chart wheel renderer (Canvas)
│   │   │   ├── ui/             # Reusable UI primitives
│   │   │   ├── horoscope/      # Horoscope card, timeline
│   │   │   ├── matching/       # Compatibility score display
│   │   │   ├── billing/        # Plan selector, payment form
│   │   │   ├── chat/           # Chat UI, message bubbles, typing indicator
│   │   │   └── marketplace/    # Astrologer cards, booking form
│   │   ├── lib/                # Shared utilities
│   │   │   ├── api.ts          # API client
│   │   │   ├── i18n.ts         # Client-side translation
│   │   │   ├── chart.ts        # Chart math helpers
│   │   │   └── ws.ts           # WebSocket client
│   │   ├── hooks/              # React hooks
│   │   ├── styles/             # Global CSS, theme variables
│   │   ├── i18n/               # Client-side locale files
│   │   └── types/              # TypeScript types
│   ├── next.config.js
│   └── tailwind.config.js
│
├── database/
│   ├── migrations/             # Alembic migration files
│   ├── seeds/                  # Initial data: default tenant, locale files
│   └── schema.sql              # Reference schema (review only)
│
├── tests/                      # Test suite (test framework + e2e tool)
│   ├── test_ephemeris/
│   ├── test_astrology/
│   ├── test_tenant/
│   ├── test_i18n/
│   ├── test_billing/
│   ├── test_auth/
│   ├── test_login/
│   ├── test_identity/
│   ├── test_geo/
│   ├── test_security/
│   ├── test_tokenization/
│   ├── test_chat/
│   ├── test_audit/
│   ├── test_mcp/
│   ├── test_rag/
│   └── test_chart_rendering/
│
├── docs/                       # Documentation
│   ├── architecture.md
│   ├── api.md
│   ├── astrology-reference.md
│   └── tenant-setup.md
│
├── scripts/
│   ├── setup.sh                # One-command local setup
│   ├── seed_locales.py         # Generate translation files
│   └── generate_eclipses.py    # Pre-compute eclipse data
│
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── package.json
└── README.md
```

---
## MODULES (25 Total)

### 1. CORE FOUNDATION

- Settings from env/config with per-tenant overrides
- **Data access:** connection pool, Row-Level Security (or equivalent tenant isolation for your DB engine)
- Tenant resolution middleware: subdomain or header → tenant context
- i18n context injection: every request knows the language
- Health check, version endpoint, OpenAPI docs auto-generation

### 2. EPHEMERIS ENGINE

- Reimplement Swiss Ephemeris math from scratch (Keplerian elements)
- 10 planets + lunar nodes, accurate to arc-second
- 18 house systems: Placidus, Whole Sign, Regiomontanus, Koch, etc.
- Ayanamsa systems: Lahiri (default), Raman, Krishnamurti, Fagan-Bradley
- Ephemeris cache: cache store key = (date, ayanamsa) → cached positions
- Ephemeris data file: SEPLHS or custom format covering 1000 BCE to 3000 CE

### 3. VEDIC + WESTERN ASTROLOGY

- **Birth Chart:** compute planets in signs/houses, retrograde flags
- **Dasha:** Vimshottari, Yogattari, Koota — remaining balance calculator
- **Transit (Gochar):** current transits against natal chart, aspect analysis
- **Yoga Detection:** 30+ Raja Yoga, Dhana Yoga, Chandra-Mangal Yoga
- **Kundali Matching:** 36-point Ashtakoot, Nadi, Mahendraguna, Varna
- **Horoscope Engine:** daily/weekly/monthly horoscope text generation
- **Western Mode:** Tropical zodiac, 12-house Placidus, aspect orbs
- **Predictions:** event-level predictions with timing windows

### 4. AI ENGINE

- Local model runner for inference (any runtime: ONNX, llama.cpp, vLLM, Ollama, etc.; no cloud API calls)
- Dynamic prompt builder: converts chart data into structured prompts
- Prediction engine: combines astro data + LLM output
- Training pipeline: fine-tune on historical events (offline job)
- Multi-language output: AI generates predictions in 20+ languages

### 5. MULTI-TENANT / WHITE-LABEL

- Tenant model: subdomain, custom domain, branding config
- Branding: logo URL, color palette, favicon, custom CSS injection
- Plan-based feature gating: free → pro → business → enterprise
- Per-tenant API keys, usage limits, rate limits
- Admin panel: tenant creation, branding editor, feature toggle

### 6. i18n (20+ LANGUAGES)

- Translator engine: message catalog loader (JSON), fallback chain
- Locales: English, Hindi, Tamil, Bengali, Marathi, Telugu, Kannada, Malayalam, Gujarati, Punjabi, Urdu, Sanskrit, Nepali, Sinhala, Thai, Burmese, Japanese, Korean, Mandarin, Spanish
- Formatter: date/number/currency formatting per locale
- Astrology terminology glossary per language (Sanskrit terms preserved)
- Frontend: internationalized routing with language detection (any framework)

### 7. BILLING & CURRENCY

- Tiered subscription plans: Free, Pro, Business, Enterprise
- Invoice generation with per-tenant branding
- Payment processor adapters: Stripe, PayPal (pluggable interface)
- Multi-currency: USD, EUR, GBP, INR — auto exchange rate updates
- Per-tenant usage metering: API calls, chart generations, predictions
- Grace periods, dunning management, auto-pause on failure

### 8. PROMOTIONS (OFFERS, DISCOUNTS, COUPONS, BOGO, BUNDLES, REFERRALS, ONE-TIME)

- **Offers:** percentage discount, fixed amount, BOGO (buy-one-get-one)
- **Coupons:** create, validate, redeem, expiry, usage limit, per-tenant
- **Referrals:** unique referral codes, reward on successful signup/payment
- **Bundles:** combine multiple services at a discount (chart + prediction)
- **One-time Purchases:** pay-per-use services (single chart, single reading)
- **Discount Engine:** stackable/exclusive rules, priority ordering
- **Promo Campaigns:** time-limited offers, seasonal discounts
- **API:** `/offers`, `/coupons`, `/referrals`, `/one-time` endpoints

### 9. AUTHENTICATION & RBAC

- JWT tokens with tenant scope, refresh tokens
- Self-hosted OAuth2 provider for third-party integrations
- **Full RBAC Engine:**
  - Granular permissions: `chart:create`, `chart:read`, `chart:delete`, `billing:manage`, etc.
  - Role definitions: super_admin, tenant_admin, astrologer, user, viewer
  - Custom roles: tenants can create their own role hierarchies
  - Permission inheritance: child roles inherit parent permissions
  - Permission matrix: resource × action grid
  - Role policies: conditional permissions (e.g., only own tenant's data)
- Password hashing: Argon2, brute-force protection

### 10. AI CHAT CONSULTANCY

- **WebSocket Handler:** persistent connections, reconnection logic
- **AI Chat Session:** multi-turn conversations with chart context
- **Context Window:** maintains last N messages + chart data in context
- **Tier Gating:** free users get limited messages, paid users get unlimited
- **Human Astrologer Booking:** book a live session with a verified astrologer
- **Conversation Storage:** full history per user, searchable
- **Transcript Export:** download chat transcript as PDF
- **Queue System:** when no astrologer available, queue with ETA
- **Rating System:** rate each session after completion

### 11. AUDIT & COMPLIANCE

- **Immutable Audit Logger:** append-only log table with hash chain (tamper-proof)
- **GDPR Compliance:**
  - Data export: user can download all their data as JSON
  - Right to be forgotten: anonymize user data, delete PII
  - Consent tracking: granular consent records with timestamps
- **Data Retention Policies:** configurable retention periods per data type
- **Financial Audit Trail:** immutable log of all payments, refunds, adjustments
- **Session Replay:** record user actions for debugging (opt-in, GDPR-compliant)
- **Compliance Reports:** generate PDF reports for audits (GDPR, SOC2-style)
- **PII Detection:** mark sensitive fields, restrict access via RBAC

### 12. MCP SERVER (Model Context Protocol)

- **MCP Server:** expose astrology tools via Model Context Protocol
- **Tools:** `calculate_chart`, `get_planet_position`, `check_compatibility`, `get_horoscope`, `calculate_dasha`
- **Resources:** read-only access to ephemeris data, user charts (with permission)
- **Prompts:** pre-built prompt templates for common astrology tasks
- **Transport:** HTTP/SSE or WebSocket, configurable per tenant
- **Authentication:** API key scoped to tenant + resource permissions

### 13. RAG KNOWLEDGE BASE

- **Embeddings:** local embedding model (any runtime: ONNX sentence-transformer, llama.cpp, etc.)
- **Vector Store:** DB-native vector similarity search (pgvector, pgvector-compatible, or flat file)
- **Classical Text Indexing:** index Brihat Parashara Hora Shastra, Jaimini Sutras, etc.
- **Semantic Retrieval:** find relevant classical text passages for a query
- **Reranking:** re-rank retrieved passages by relevance
- **Integration:** AI chat can cite classical texts as sources
- **Multi-language:** embeddings work across languages (multilingual model)

### 14. REPORT GENERATION

- **PDF Report Builder:** generate professional astrology reports
- **Birth Chart Report:** full chart, planet positions, dasha timeline, predictions
- **Kundali Matching Report:** compatibility score, ashtakoot breakdown, suggestions
- **Yearly Prediction Report:** monthly predictions for the next year
- **White-label:** per-tenant branding, logo, colors on every report
- **Multi-language:** generate reports in any supported language
- **Canvas to PDF:** client-side chart rendered to PDF via jsPDF or server-side

### 15. CAMPAIGN ENGINE

- **Campaign Lifecycle:** create → schedule → active → paused → completed
- **Targeting Rules:** segment by user tier, region, language, behavior
- **Channels:** email, push notification, in-app notification
- **Analytics:** open rate, click-through rate, conversion tracking
- **Templates:** i18n-aware message templates with personalization tokens
- **A/B Testing:** test multiple message variants, auto-pick winner
- **Compliance:** unsubscribe handling, GDPR consent check before sending

### 16. HUMAN ASTROLOGER MARKETPLACE

- **Astrologer Profiles:** bio, specialization, languages, experience, rating
- **Verification:** admin-verified astrologers (document upload, interview)
- **Booking System:** schedule appointments, time-zone aware
- **Availability Calendar:** astrologer sets available slots
- **Reviews & Ratings:** post-session ratings, written reviews
- **Payout System:** platform commission, astrologer earnings, payout schedule
- **In-app Chat/Voice:** text or voice consultation (WebSocket-based)
- **Tier Integration:** marketplace access gated by subscription tier

### 17. FRONTEND (NEXT.JS 14)

- App Router: user pages (chart, prediction, dashboard, chat, billing, marketplace)
- Admin pages: tenant management, billing, audit logs, campaigns, RBAC
- Birth chart renderer: HTML5 Canvas component, interactive planet positions
- i18n routing: `/en/chart`, `/hi/chart`, `/ta/chart`
- White-label: tenant branding applied via CSS custom properties
- WebSocket client: real-time chat, live notifications
- Responsive design: mobile-first, accessible (WCAG 2.1)

### 18. DATABASE SCHEMA

- **Tenants:** id, subdomain, custom_domain, branding JSONB, plan, created_at
- **Users:** id, tenant_id, email, password_hash, role, language, timezone
- **Birth Charts:** id, user_id, dob, tod, pob, latitude, longitude, ayanamsa
- **Predictions:** id, user_id, chart_id, prediction_text, language, ai_score
- **Billing:** plans, invoices, payments, subscriptions, coupons, offers, referrals
- **Chat:** conversations, messages, sessions, human bookings
- **Audit Logs:** id, timestamp, user_id, tenant_id, action, resource, hash_chain
- **Campaigns:** campaigns, messages, analytics, unsubscribes
- **Marketplace:** astrologers, bookings, reviews, payouts
- **RAG:** indexed_texts, embeddings (vector), retrieval_cache
- **RBAC:** roles, permissions, role_permissions, custom_roles
- Row-Level Security on every table: users only see their tenant's data

### 19. TESTING STRATEGY

- Unit tests: your test framework for backend, frontend test library
- Integration tests: API endpoints with test tenant context
- Ephemeris validation: compare against Swiss Ephemeris reference data
- Chart rendering tests: screenshot comparison for visual regression
- i18n tests: verify all 20+ languages have translations for all keys
- Chat tests: WebSocket connection, message ordering, tier gating
- Audit tests: verify immutability, GDPR flows
- RBAC tests: permission matrix verification
- Performance tests: ephemeris cache hit rate, chart generation time < 2s

### 20. DEPLOYMENT & DEVOPS

- Docker Compose: local development with DB engine + cache store
- Dockerfile: multi-stage build for production
- CI/CD: your CI platform — lint, test, build on every PR
- Health checks: liveness + readiness probes
- Logging: structured JSON logs with tenant context
- Monitoring: error rates, API latency, cache hit rate
- Backup: automated database backups with point-in-time recovery

### 21. LOGIN / VERIFICATION

- **OTP (Email & SMS):** time-limited 6-digit codes, configurable expiry, max attempts per window
- **Magic Link:** signed short-lived URLs sent via email, single-use, tenant-scoped
- **2FA / TOTP:** RFC 6238 TOTP, QR-code enrollment, backup codes, per-user enable/disable
- **Phone Verification:** E.164 normalization, carrier lookup, OTP via SMS gateway (Twilio/Vonage)
- **Unified Login Flow:** orchespassword + OTP + magic link + 2FA into a single state machine
- **Brute-force Protection:** per-IP and per-user attempt tracking with exponential backoff
- **Login / Verification section below** — file extensions (.py, .tsx) are illustrative
- **Session Management:** token refresh rotation, device fingerprinting, concurrent session limits

| File | Purpose |
|---|---|
| `backend/login/otp.py` | OTP generate/verify with rate-limit |
| `backend/login/magic_link.py` | Magic link create/verify/revoke |
| `backend/login/twofa.py` | TOTP setup, verify, backup codes |
| `backend/login/phone_verify.py` | Phone number verification flow |
| `backend/login/login_flow.py` | State-machine login orchestrator |
| `frontend/src/app/auth/login/page.tsx` | Unified login UI |
| `frontend/src/app/auth/verify-otp/page.tsx` | OTP verification UI |
| `frontend/src/app/auth/setup-2fa/page.tsx` | 2FA enrollment UI |

### 22. IDENTITY & KYC

- **KYC Workflow:** ID document upload → OCR extraction → liveness check → manual review queue → approve/reject
- **Profile Verification:** government ID number + selfie match, selfie liveness detection
- **Document Upload:** PDF/JPEG/PNG, virus scan, size limits, encrypted at rest
- **Liveness Detection:** selfie + blink/turn challenge, client-side capture with anti-spoofing
- **Audit Trail:** immutable log of each KYC step, reviewer notes, final decision
- **Tiered Trust Levels:** unverified → basic → verified → premium (affects feature access)

| File | Purpose |
|---|---|
| `backend/identity/kyc.py` | KYC workflow state machine |
| `backend/identity/profile_verify.py` | ID + selfie verification |
| `backend/identity/documents.py` | Document upload, scan, storage |
| `backend/identity/liveness.py` | Liveness challenge orchestration |
| `backend/api/routes/identity.py` | KYC API endpoints |
| `frontend/src/app/settings/identity/page.tsx` | Identity management UI |
| `database/migrations/016_identity.sql` | Identity & KYC tables |

### 23. GEOLOCATION & TIMEZONE

- **IP Geolocation:** IP → country/region/city/timezone via MaxMind GeoLite2 (self-hosted DB)
- **Timezone Detection:** IANA timezone from lat/lon coordinates, DST-aware
- **Reverse Geocoding:** lat/lon → city, state, country, postal code
- **Birth Location Autocomplete:** city search → lat/lon/timezone for chart calculation
- **Location-based Routing:** serve nearest edge/CDN, locale selection, legal region checks
- **Cached Lookups:** cache store for repeated IP geolocation with TTL

| File | Purpose |
|---|---|
| `backend/geo/location.py` | IP → geolocation lookup |
| `backend/geo/timezone.py` | Coordinate → IANA timezone |
| `backend/geo/coords.py` | Reverse geocoding (lat/lon → place) |
| `backend/geo/services.py` | Location-based service routing |
| `backend/api/routes/geo.py` | Geolocation API endpoints |
| `database/migrations/017_geo_cache.sql` | Geolocation cache table |

### 24. SECURITY HARDENING

- **Content Security Policy (CSP):** per-tenant configurable CSP headers (script-src, style-src, img-src)
- **Rate Limiting:** per-tenant, per-user, per-IP with sliding window (cache-backed), configurable limits per plan
- **Input Sanitization:** HTML/JSX sanitization (XSS), SQL injection prevention, path traversal block
- **Security Headers:** HSTS, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, Permissions-Policy
- **Brute-force Detection:** failed login tracking, progressive lockout, IP reputation scoring
- **Lightweight WAF:** request signature validation, suspicious payload detection, bot detection
- **Audit Integration:** all security events logged to audit module with severity levels

| File | Purpose |
|---|---|
| `backend/security/csp.py` | CSP header generation & middleware |
| `backend/security/rate_limit.py` | cache-backed rate limiter |
| `backend/security/sanitize.py` | Input sanitization middleware |
| `backend/security/headers.py` | Security header middleware |
| `backend/security/brute_force.py` | Brute-force detection & lockout |
| `backend/security/waf.py` | Lightweight WAF rules |
| `backend/core/middleware.py` | Register all security middleware |

### 25. DATA TOKENIZATION

- **PII Tokenization:** replace PII (name, email, phone, ID number) with irreversible tokens
- **Secure Vault:** encrypted token-vault mapping (AES-256-GCM), HSM-ready key storage
- **Payment Card Tokenization:** PCI-DSS compliant card tokenization (never store raw PAN)
- **Controlled Detokenization:** role-based detokenize with audit trail, time-limited access
- **Token Format:** deterministic vs random tokens, format-preserving tokenization (FPT)
- **Key Rotation:** automated key rotation with re-tokenization of affected records

| File | Purpose |
|---|---|
| `backend/tokenization/tokenizer.py` | Tokenization engine (deterministic + random) |
| `backend/tokenization/vault.py` | Encrypted token-vault storage |
| `backend/tokenization/payment_token.py` | Payment card tokenization |
| `backend/tokenization/detokenize.py` | Controlled detokenization with audit |
| `database/migrations/018_tokenization.sql` | Token vault tables |

---

## ADMIN PORTAL: UNIVERSAL DYNAMIC CONFIGURATION

**Goal:** Zero hard-coded configuration anywhere. **Everything** that can vary between tenants, environments, or business decisions is driven by live configuration managed through the Admin Portal — schemas, tables, columns, wiring, features, business rules, UI, AI models, security policies, payment plans, notification templates, localization, scheduling, and more. The portal is the single source of truth; no code deployment is needed to change how the system behaves.

The Admin Portal manages these configuration domains:

```
Admin Portal (Dynamic Configuration)
├── 1. Schema & Data Model         # tables, columns, indexes, FKs, views
├── 2. API & Route Wiring          # endpoints, middleware, auth, permissions
├── 3. Feature Flags               # per-tenant / per-module toggles
├── 4. Business Rules              # validation rules, workflows, triggers
├── 5. UI / Frontend Configuration # pages, forms, widgets, layouts, menus
├── 6. AI / Model Configuration    # model selection, prompts, parameters
├── 7. Security & Access Policies  # RBAC, rate limits, CSP, WAF rules
├── 8. Payment & Billing Plans     # plans, pricing, tax, currency
├── 9. Notification Templates      # email, SMS, push templates & channels
├── 10. Localization (i18n)        # languages, translations, locale rules
├── 11. Scheduling & Jobs          # cron jobs, queues, retry policies
├── 12. Third-Party Integrations   # API keys, webhooks, provider settings
└── 13. System Settings            # cache, timeouts, timeouts, misc globals
```

### 1. Schema & Data Model

All database tables, columns, indexes, foreign keys, views and constraints are defined through the Admin Portal. Configuration entities:

```
SchemaConfig
├── id, tenant_id, version, created_at, updated_at

SchemaTable
├── id, schema_config_id, name, description, options (JSON: RLS, extra flags)

SchemaColumn
├── id, table_id, name, data_type, nullable, default_value, max_length
├── description, order, ui_widget (text_input, date_picker, dropdown, etc.)

SchemaIndex
├── id, table_id, columns (JSON), unique, type, condition

SchemaForeignKey
├── id, source_table_id, source_column, target_table_id, target_column
├── on_delete, on_update
```

**Auto-Wiring on Apply:** DDL statements are generated and executed; ORM models, CRUD routes, and frontend forms are regenerated diff-based. Each apply increments `version` for rollback.

**CRUD APIs:** `/admin/schema/tables`, `/admin/schema/tables/:id/columns`, `/admin/schema/tables/:id/indexes`, `/admin/schema/apply`, `/admin/schema/rollback/:version`, `/admin/schema/export`, `/admin/schema/import`.

---

### 2. API & Route Wiring

Every endpoint, middleware chain, authentication requirement, permission rule and rate-limit is defined in the portal:

```
ApiRoute
├── id, module, path, method, handler_ref (pointer to code/generator)
├── auth_required (bool), auth_methods (JSON: ["jwt","session","api_key"])
├── role_required (JSON: list of role slugs)
├── rate_limit (JSON: {per_second, per_minute, per_day})
├── middleware_chain (JSON: ordered list of middleware ids)
├── request_schema (JSON: input validation rules)
├── response_schema (JSON: output format rules)
├── enabled (bool)

ApiMiddleware
├── id, name, type (auth, cors, rate_limit, logging, transform)
├── config (JSON: parameters for this middleware)
├── order (int)
```

**Runtime Effect:** On save, the router is rebuilt in-memory; no restart required. Per-tenant route overrides are supported.

---

### 3. Feature Flags

Toggle any module, page, capability or experiment on/off per tenant, per role, or globally:

```
FeatureFlag
├── id, key (string slug), description
├── default_value (bool)
├── scope (global | tenant | role | user)
├── config (JSON: rollout percentage, targeting rules)
├── environments (JSON: which envs this flag applies to)
├── enabled (bool)

FeatureFlagAssignment
├── id, flag_id, scope_type (tenant/role/user), scope_id
├── override_value (bool|null)  # null = inherit default
```

**Runtime Effect:** Flags are cached in-memory with stale-while-revalidate. A change in the portal propagates within seconds.

---

### 4. Business Rules

Validation rules, workflow transitions, triggers and computed-field logic — all editable:

```
BusinessRule
├── id, name, description, category (validation | workflow | trigger | computed)
├── target (JSON: table, column, or event this rule applies to)
├── condition (JSON: expression tree or rule-engine DSL)
├── action (JSON: what happens when condition is met)
├── priority (int), enabled (bool)
├── created_by, tenant_id

WorkflowStep
├── id, workflow_id, name, order
├── entry_condition (JSON), exit_action (JSON)
├── assigned_to (JSON: role/slug or automation)
├── ui_config (JSON: form/widget shown at this step)
```

**Runtime Effect:** Rules are compiled to an in-memory engine on save. Dry-run mode evaluates rules against sample data before activating.

---

### 5. UI / Frontend Configuration

Pages, forms, widgets, menus, layouts and navigation are assembled from config, not hard-coded:

```
UiPage
├── id, slug, title, module, layout_template (string)
├── menu_order (int), visible (bool), role_required (JSON)
├── sections (JSON: ordered list of section blocks)

UiWidget
├── id, type (table, form, chart, map, rich_text, media_player, etc.)
├── config (JSON: data source, fields, filters, chart type, map centre)
├── layout (JSON: row, col, width, height, responsive breakpoints)

UiMenu
├── id, name, items (JSON: [{page_id, label, icon, children[]}])
├── position (top | side | bottom), theme_variant (string)
```

**Runtime Effect:** Frontend reads page/widget config from the API on mount. A cache-bust token invalidates the client cache on config change.

---

### 6. AI / Model Configuration

Model selection, prompts, parameters, embedding settings and guardrails — all configurable:

```
AiModelConfig
├── id, name, provider (string: any external or local provider)
├── model_id (string: provider-specific model identifier)
├── parameters (JSON: temperature, max_tokens, top_p, stop_sequences)
├── endpoint_url (string), auth_ref (FK → secret)
├── fallback_model_id (FK → another AiModelConfig)

AiPrompt
├── id, name, template (text: with {variable} placeholders)
├── model_id (FK → AiModelConfig)
├── input_schema (JSON: expected variables)
├── output_schema (JSON: expected response shape)
├── category (chat, summarization, translation, moderation, etc.)
├── version (int), enabled (bool)

AiGuardrail
├── id, name, type (input_filter | output_filter | toxicity_check | pii_redact)
├── config (JSON: thresholds, patterns, blocklist)
├── applied_to (JSON: list of prompt IDs or "all")
```

**Runtime Effect:** Model/prompt changes take effect on the next request. Guardrails are applied in the middleware chain before/after the model call.

---

### 7. Security & Access Policies

RBAC, rate-limits, CSP headers, WAF rules, session settings, brute-force protection — all from the portal:

```
Role
├── id, slug, name, description
├── permissions (JSON: [{resource, action}])
├── inherits_from (JSON: list of parent role slugs)

SecurityPolicy
├── id, name, category (csp | cors | rate_limit | brute_force | session)
├── config (JSON: directives, thresholds, allowed origins, TTL)
├── scope (global | tenant | module)

AccessPolicy
├── id, resource (string), allowed_roles (JSON), allowed_tenants (JSON)
├── conditions (JSON: time-of-day, IP range, geo-restriction)
├── action (allow | deny | require_2fa)
```

**Runtime Effect:** Policy changes are hot-reloaded in the middleware layer. Session TTL changes apply to new sessions immediately.

---

### 8. Payment & Billing

Subscription plans, pricing tiers, coupons, tax rules, payment gateway integrations, payment methods, refunds, payouts and multi-currency/multi-region routing — all configurable from the portal.

#### 8.1 Billing Plans & Pricing

```
BillingPlan
├── id, name, slug, description
├── price (decimal), currency (string), interval (day/week/month/year)
├── trial_days (int), usage_limits (JSON: {feature: limit})
├── features (JSON: list of feature slugs included)
├── enabled (bool), visibility (public | private | invite)
├── metered_billing (JSON: {unit: price} for usage-based plans)
├── proration_rule (JSON: how mid-cycle changes are handled)
├── max_seats (int), per_seat_price (decimal)

Coupon
├── id, code, type (percent | fixed | free_trial)
├── value (decimal), valid_from, valid_until
├── usage_limit, usage_count, applicable_plans (JSON)
├── stackable (bool), min_purchase (decimal), customer_restrictions (JSON)

TaxRule
├── id, name, rate (decimal), type (vat | gst | sales_tax | other)
├── region (JSON: countries/states/provinces this tax applies to)
├── tax_code (string: external compliance code)
├── exempt_products (JSON), enabled (bool)
```

#### 8.2 Payment Gateways — All Categories

Every major payment gateway category is supported through a unified provider model. The portal covers all of them:

| Category | Examples | Key Config |
|---|---|---|
| **Credit / Debit Card** | Stripe, Braintree, Square, Authorize.Net, Adyen | card networks, 3DS version, tokenization, card-on-file rules |
| **Digital Wallets** | PayPal, Apple Pay, Google Pay, Amazon Pay, Venmo | merchant IDs, return URLs, supported countries |
| **Bank Transfer / ACH / SEPA** | Plaid, GoCardless, Wise, Payoneer, manual bank transfer | IBAN/ACH routing fields, mandate templates, settlement timeframe |
| **Mobile Money** | M-Pesa, bKash, GCash, Airtel Money, MTN Mobile Money | country code, shortcode, callback URL, currencies |
| **Regional Gateways** | Razorpay, Paytm (India), Alipay, WeChat Pay (China), KakaoPay (Korea), FPX (Malaysia), OXXO (Mexico) | locale-specific fields, settlement currency, local compliance |
| **Instant Payment Schemes** | UPI (India), Pix (Brazil), PromptPay (Thailand), iDEAL (Netherlands), Bancontact (Belgium) | QR/virtual account generation, expiry window, return URL |
| **Cryptocurrency** | Coinbase Commerce, BitPay, NOWPayments, CoinGate | accepted coins, payment expiry, webhook secret |
| **Buy Now Pay Later (BNPL)** | Klarna, Afterpay, Affirm, ZestMoney | merchant contract ID, regions, min/max amount, installment plans |
| **Prepaid / Voucher** | Gift cards, voucher codes, store credit | code pattern, denomination, expiry, redeemable products |
| **Cash / Offline** | Cash-on-delivery, bank deposit, wire transfer | instructions template, confirmation workflow, grace period |

```
PaymentGateway
├── id, name, provider_type (category from table above)
├── provider_name (string: e.g. "Stripe", "PayPal", "Razorpay")
├── api_config (JSON: endpoint URLs, API version — secrets are vault refs)
├── secrets_ref (JSON: {api_key, secret_key, webhook_secret} → vault entries)
├── currencies (JSON: list of supported ISO 4217 codes)
├── regions (JSON: list of country codes where this gateway is active)
├── payment_methods (JSON: which methods this gateway instance supports)
├── modes (JSON: {sandbox: bool, live: bool})
├── priority (int: order when multiple gateways are available)
├── failover_group (string: gateways in same group substitute each other)
├── health_check_url (string), last_health_check, health_status
├── enabled (bool)

PaymentMethod
├── id, name, type (card | wallet | bank_transfer | mobile_money | crypto | bnpl | voucher | cash)
├── gateway_id (FK → PaymentGateway)
├── display_config (JSON: icon, label, description shown to customer)
├── requirements (JSON: fields collected: card number, phone, IBAN, etc.)
├── constraints (JSON: min/max amount, allowed currencies, allowed regions)
├── tokenization (bool: can store for future payments)
├── recurring (bool: can be used for subscriptions)
├── 3ds_required (bool), 3ds_version (string)
├── enabled (bool)
```

#### 8.3 Transactions & Settlement

```
PaymentTransaction
├── id, tenant_id, customer_id, plan_id (FK, nullable)
├── amount (decimal), currency, status (pending | completed | failed | refunded | disputed)
├── gateway_id (FK), method_id (FK → PaymentMethod)
├── gateway_transaction_id (string: external reference)
├── customer_reference (JSON: invoice number / customer reference)
├── metadata (JSON: custom merchant key-value)
├── error_code, error_message, retry_count
├── idempotency_key (string: prevents duplicate charges)
├── created_at, completed_at, refunded_at

Refund
├── id, transaction_id (FK), amount (decimal), reason
├── gateway_refund_id (string), status (pending | completed | failed)
├── created_by, created_at

Payout
├── id, gateway_id (FK), destination (JSON: bank/wallet/crypto address)
├── amount (decimal), currency, status, schedule
├── gateway_payout_id (string), settled_at

Subscription
├── id, customer_id, plan_id, status (active | paused | cancelled | past_due)
├── current_period_start, current_period_end
├── billing_cycle_anchor, collection_method (charge_automatically | send_invoice)
├── payment_method_id (FK), dunning_policy_id (FK)
├── quantity, coupon_id (FK), discount_amount
├── next_billing_date, cancel_at_period_end (bool)
├── auto_renew (bool), failed_payment_count
```

#### 8.4 Routing, Failover & Multi-Region

```
PaymentRouter
├── id, name, description
├── rules (JSON: [{condition: {region, currency, amount_range, method},
│                   gateway_id, priority}])
├── failover_strategy (round_robin | weighted | priority_chain)
├── health_based_routing (bool: skip unhealthy gateways)
├── enabled (bool)

DunningPolicy
├── id, name, description
├── attempts (int: retries before cancelling)
├── schedule (JSON: [retry_after_hours: 1, 24, 72, 120])
├── notification_template_ids (JSON: per-retry notification)
├── action_on_exhaustion (cancel | pause | downgrade)
```

#### 8.5 Compliance & Security

- **PCI-DSS scope reduction:** Card data never touches your servers — hosted fields / tokenization SDK only. Config stores token references.
- **3D Secure / SCA:** Per-method config for 3DS version, exemption types (low value, risk analysis, transaction risk), challenge flow.
- **PSD2 / Strong Customer Authentication:** Configurable per region; enforcement toggle per payment method.
- **GDPR / Data retention:** Payment data retention period, auto-deletion schedule, customer data export.
- **Fraud detection:** Velocity rules (max transactions per time window per customer), IP/blacklist integration, amount thresholds, geo-velocity checks.
- **Webhook security:** Signature verification (HMAC), idempotency handling, retry-backoff config, secret rotation without downtime.

#### 8.6 Testing & Sandbox

Every gateway config includes sandbox/live mode toggles. The portal supports:

- **Sandbox credentials:** Separate vault refs for test API keys
- **Test card / token presets:** Per-gateway test data (cards simulating success, decline, 3DS challenge, timeout)
- **Webhook simulation:** Internal tool to replay sandbox webhooks for handler testing
- **Parallel run:** Route a % of live traffic through a new gateway in "shadow mode" before fully switching

#### 8.7 Analytics & Reconciliation

```
PaymentSettlement
├── id, gateway_id, period_start, period_end
├── gross_amount (decimal), net_amount (decimal), fees (decimal)
├── currency, status (pending | settled | failed)
├── reconciliation_file (JSON: reference to uploaded statement)
├── matched_transactions (int), unmatched_transactions (int)
├── discrepancies (JSON: list of amount mismatches)

PaymentAnalytics
├── id, period_start, period_end, granularity (daily | weekly | monthly)
├── metrics (JSON: {total_revenue, mrr, arr, churn_rate,
│                   average_order_value, refund_rate,
│                   successful_transactions, failed_transactions,
│                   dispute_rate, net_revenue})
```

**Runtime Effect:** Gateway/provider changes hot-reload into the payment router. Adding a new payment method makes it available at checkout immediately (frontend reads method list from API). Failover between gateways is automatic based on health status and routing rules. Webhook config (endpoint, secret, subscribed events) is editable per-gateway instance; a unified webhook handler validates signatures per-gateway, maps to internal events, and dispatches through the event bus.

---

### 9. Notification Templates

Email, SMS, push and in-app notification templates with variables, channels and delivery rules:

```
NotificationTemplate
├── id, name, channel (email | sms | push | in_app | webhook)
├── subject_template (string), body_template (string: with {variables})
├── variables_schema (JSON: expected variable names and types)
├── locale (string), fallback_template_id (FK)
├── sender_ref (JSON: from address / phone number)
├── enabled (bool)

NotificationChannel
├── id, type (email | sms | push), provider (string: service identifier)
├── config (JSON: API key ref, sender ID, webhook URL)
├── priority (int), enabled (bool)
```

**Runtime Effect:** New templates are available immediately. Template changes do not affect already-queued notifications.

---

### 10. Localization (i18n)

Languages, translations, locale-specific rules (date/number format, plural rules, RTL/LTR):

```
Locale
├── id, code (string: e.g. "en", "es", "hi"), name, direction (ltr | rtl)
├── date_format, number_format, currency_code
├── default (bool), enabled (bool)

Translation
├── id, locale_id, key (string: translation key)
├── value (string), context (string: notes for translators)
├── module (string), approved (bool)
├── translator_id (FK), translated_at

LocaleRule
├── id, locale_id, rule_type (plural | gender | collation)
├── rule (JSON: CLDR-compatible rule definition)
```

**Runtime Effect:** New translations are picked up on the next page load; a cache-bust forces immediate reload.

---

### 11. Scheduling & Jobs

Cron expressions, queue workers, retry policies, job priorities and dead-letter handling:

```
ScheduledJob
├── id, name, handler_ref (pointer to the job code)
├── schedule (string: cron expression or interval)
├── config (JSON: job-specific parameters)
├── retry_policy (JSON: {max_retries, backoff_strategy, backoff_factor})
├── timeout (int: seconds), enabled (bool)
├── last_run_at, next_run_at, status

QueueConfig
├── id, name, max_concurrency (int), priority (int)
├── dead_letter_queue (bool), visibility_timeout (int)
├── worker_config (JSON: memory, CPU limits)
```

**Runtime Effect:** Schedule changes update the job scheduler immediately. Worker concurrency changes apply on the next task dispatch.

---

### 12. Third-Party Integrations

API keys (referenced, never stored in plain text), webhooks, provider settings and health checks:

```
Integration
├── id, name, provider (string: provider identifier)
├── status (active | inactive | degraded)
├── config (JSON: endpoint URLs, version, auth_method)
├── secrets_ref (JSON: keys pointing to vault entries, not raw values)
├── webhook_url (string), webhook_secret_ref (FK → vault)
├── health_check_url (string), health_check_interval (int)
├── last_health_check_at, health_status

IntegrationEvent
├── id, integration_id, event_type, payload (JSON)
├── processed (bool), processed_at, error (string)
```

**Runtime Effect:** Config changes are hot-reloaded. Health checks update the status every interval. Secrets are rotated through the vault without touching code.

---

### 13. System Settings

Global knobs: cache TTL, timeouts, batch sizes, feature defaults, maintenance mode, environment labels:

```
SystemSetting
├── id, key (string slug), value (JSON: any type)
├── category (cache | timeout | batch | feature | maintenance | env)
├── description, scope (global | environment | tenant)
├── editable (bool: some are read-only after initial setup)
├── last_changed_by, last_changed_at
```

**Examples of settings managed here:**
- `cache.default_ttl` — default cache time-to-live in seconds
- `api.request_timeout` — HTTP request timeout
- `batch.default_chunk_size` — batch processing chunk size
- `maintenance.mode_enabled` — toggle maintenance page
- `system.max_upload_size_mb` — maximum file upload size
- `system.allowed_file_types` — whitelist of accepted MIME types

---

### Common Mechanics Across All 13 Domains

1. **CRUD APIs:** Every domain has `GET /list`, `GET /:id`, `POST /create`, `PATCH /:id`, `DELETE /:id` under `/admin/{domain}/`.
2. **Per-Tenant Isolation:** Every config entity carries a `tenant_id` (or is explicitly global). Multi-tenant queries filter automatically.
3. **Versioning:** Each domain supports versioned changes. A version is a snapshot; any prior version can be rolled back to.
4. **Dry-Run / Preview:** Before applying, the portal shows the diff and predicted effect. No change is applied until the admin confirms.
5. **Hot-Reload:** Changes propagate to the live system within seconds without restart. Cached values use stale-while-revalidate.
6. **Audit Trail:** Every config change is logged: who, when, what changed (before/after diff). Immutable audit entries.
7. **Bulk Import / Export:** Every domain supports exporting its config as JSON and importing it back (for backup, migration, replication).
8. **Secrets Never Inline:** API keys, tokens and passwords are stored in a vault; config entities hold only references.

### Implementation Notes

- The config entities are the **source of truth** — no hand-written configuration files, no hard-coded values, no code deployment needed for behavioural changes.
- The auto-wiring layer runs on every `apply` and regenerates only what changed (diff-based).
- For performance, config is cached in-memory with a short TTL; a cache-bust token on change forces invalidation.
- The admin portal itself (the management UI and its own schema) is a fixed module; everything it manages is dynamic.
- Default seed data for all 13 domains ships with the initial deploy; a fresh install is immediately usable.

---

## BUILD PHASES (25 Modules Across 15 Phases)

### Phase 0 — Project Scaffold (Week 1)
**Goal:** Working project structure, CI pipeline, local dev environment.

| File | Purpose |
|---|---|
| `pyproject.toml` | Python project metadata, dependencies |
| `package.json` | Node.js dependencies |
| `Dockerfile` | Multi-stage production build |
| `docker-compose.yml` | Local dev: DB engine + cache store + reverse proxy |
| `.github/workflows/ci.yml` | CI: lint, test, build |
| `.gitignore` | Secrets, build artifacts, cache |
| `backend/core/__init__.py` | Package init |
| `backend/core/config.py` | Settings from env vars |
| `backend/core/database.py` | Async DB connection pool (any relational DB) |
| `backend/api/app.py` | App factory (your chosen framework) |
| `README.md` | Project README with setup instructions |
| `docker-compose.yml` | Include DB admin UI service for local dev |

### Phase 1 — Multi-Tenant + i18n Foundation (Week 2)
**Goal:** Tenant resolution, white-label branding, language switching.

| File | Purpose |
|---|---|
| `backend/tenants/models.py` | Tenant model, branding config |
| `backend/tenants/resolver.py` | Subdomain → tenant lookup |
| `backend/tenants/branding.py` | Custom CSS/logo per tenant |
| `backend/tenants/feature_flags.py` | Plan-based feature gating |
| `backend/core/middleware.py` | Tenant injection middleware |
| `backend/i18n/translator.py` | Message catalog loader |
| `backend/i18n/formatter.py` | Locale-aware formatting |
| `backend/i18n/locales/en.json` | English translations |
| `backend/i18n/locales/hi.json` | Hindi translations |
| `frontend/src/app/layout.tsx` | Root layout with i18n provider |
| `frontend/src/lib/i18n.ts` | Client-side translation helper |
| `database/migrations/001_tenants.sql` | Tenant table with RLS |
| `tests/test_tenant/test_resolver.py` | Tenant resolution tests |
| `tests/test_i18n/test_translator.py` | i18n fallback chain tests |

### Phase 2 — Ephemeris Engine (Week 3)
**Goal:** Accurate planet positions for any date/time/location.

| File | Purpose |
|---|---|
| `backend/ephemeris/planets.py` | Keplerian element calculator |
| `backend/ephemeris/houses.py` | 18 house systems |
| `backend/ephemeris/aspects.py` | Aspect calculator with orbs |
| `backend/ephemeris/ayanamsa.py` | Multiple ayanamsa systems |
| `backend/ephemeris/cache.py` | cache-based position cache |
| `backend/api/routes/ephemeris.py` | Planet position API endpoint |
| `database/migrations/002_ephemeris_cache.sql` | Ephemeris cache table |
| `tests/test_ephemeris/test_planets.py` | Validate against reference data |
| `tests/test_ephemeris/test_houses.py` | House cusp accuracy tests |

### Phase 3 — Vedic + Western Astrology Engine (Week 4-5)
**Goal:** Full birth chart, dasha, transit, yoga, matching, horoscope.

| File | Purpose |
|---|---|
| `backend/astrology/birth_chart.py` | Natal chart calculator |
| `backend/astrology/dasha.py` | Vimshottari, Yogattari, Koota |
| `backend/astrology/transit.py` | Transit analysis engine |
| `backend/astrology/yoga.py` | 30+ yoga detection |
| `backend/astrology/matching.py` | Kundali matching engine |
| `backend/astrology/horoscope.py` | Horoscope text generator |
| `backend/astrology/predictions.py` | Event-level prediction engine |
| `backend/astrology/western.py` | Western astrology mode |
| `backend/api/routes/charts.py` | Chart generation API |
| `backend/api/routes/predictions.py` | Prediction API |
| `frontend/src/components/chart/chart.tsx` | Canvas-based chart renderer |
| `frontend/src/app/chart/page.tsx` | Birth chart page |
| `frontend/src/app/predictions/page.tsx` | Predictions page |
| `frontend/src/app/matching/page.tsx` | Kundali matching page |
| `database/migrations/003_charts.sql` | Birth chart table |
| `tests/test_astrology/test_birth_chart.py` | Chart calculation tests |
| `tests/test_astrology/test_matching.py` | Compatibility scoring tests |

### Phase 4 — Auth + Full RBAC (Week 6)
**Goal:** Authentication, self-hosted OAuth2, granular role-based access control.

| File | Purpose |
|---|---|
| `backend/auth/jwt.py` | JWT create/verify with tenant scope |
| `backend/auth/users.py` | User model, profiles |
| `backend/auth/oauth.py` | Self-hosted OAuth2 provider |
| `backend/auth/rbac.py` | RBAC engine: check permission |
| `backend/auth/roles.py` | Built-in roles: super_admin, admin, astrologer, user, viewer |
| `backend/auth/permissions.py` | Permission definitions: resource × action |
| `backend/auth/policies.py` | Custom role creation, permission policies |
| `backend/api/routes/auth.py` | Login, register, token refresh |
| `frontend/src/app/login/page.tsx` | Login page |
| `frontend/src/app/register/page.tsx` | Registration page |
| `database/migrations/004_auth.sql` | Users, roles, permissions tables + RLS |
| `tests/test_auth/test_jwt.py` | Token scope tests |
| `tests/test_auth/test_rbac.py` | Permission matrix tests |

### Phase 4a — Login / Verification + Security (Week 6)
**Goal:** Login flows (OTP, magic link, 2FA, phone) + security hardening (CSP, rate-limit, WAF, input sanitization).

| File | Purpose |
|---|---|
| `backend/login/otp.py` | OTP generate/verify with rate-limit |
| `backend/login/magic_link.py` | Magic link create/verify/revoke |
| `backend/login/twofa.py` | TOTP setup, verify, backup codes |
| `backend/login/phone_verify.py` | Phone number verification flow |
| `backend/login/login_flow.py` | State-machine login orchestrator |
| `backend/security/csp.py` | CSP header generation & middleware |
| `backend/security/rate_limit.py` | Cache-backed sliding-window rate limiter |
| `backend/security/sanitize.py` | Input sanitization middleware |
| `backend/security/headers.py` | Security headers (HSTS, X-Frame, etc.) |
| `backend/security/brute_force.py` | Brute-force detection & lockout |
| `backend/security/waf.py` | Lightweight WAF rules |
| `backend/core/middleware.py` | Register all security middleware |
| `backend/api/routes/login.py` | Login/verification API endpoints |
| `frontend/src/app/auth/login/page.tsx` | Unified login UI |
| `frontend/src/app/auth/verify-otp/page.tsx` | OTP verification UI |
| `frontend/src/app/auth/setup-2fa/page.tsx` | 2FA enrollment UI |
| `database/migrations/005_login_security.sql` | Login attempts, OTP sessions, 2FA keys, rate-limit counters |
| `tests/test_login/test_otp.py` | OTP flow tests |
| `tests/test_login/test_magic_link.py` | Magic link tests |
| `tests/test_login/test_twofa.py` | 2FA enrollment & verify tests |
| `tests/test_security/test_rate_limit.py` | Rate limiter tests |
| `tests/test_security/test_sanitize.py` | XSS/injection sanitization tests |
| `tests/test_security/test_brute_force.py` | Brute-force lockout tests |

### Phase 4b — Data Tokenization (Week 6-7)
**Goal:** Secure PII and payment tokenization with encrypted vault.

| File | Purpose |
|---|---|
| `backend/tokenization/tokenizer.py` | Tokenization engine (deterministic + random + format-preserving) |
| `backend/tokenization/vault.py` | Encrypted token-vault mapping (AES-256-GCM) |
| `backend/tokenization/payment_token.py` | Payment card tokenization (PCI-DSS compliant) |
| `backend/tokenization/detokenize.py` | Controlled detokenization with audit trail |
| `backend/api/routes/tokenization.py` | Tokenization API endpoints |
| `database/migrations/006_tokenization.sql` | Token vault, token keys, detokenization audit |
| `tests/test_tokenization/test_tokenizer.py` | Tokenize/detokenize round-trip tests |
| `tests/test_tokenization/test_vault.py` | Vault encryption tests |
| `tests/test_tokenization/test_payment_token.py` | Card tokenization tests |

### Phase 5 — AI Engine + Chat Consultancy (Week 7-8)
**Goal:** Local AI inference, real-time chat, human astrologer booking.

| File | Purpose |
|---|---|
| `backend/ai/inference.py` | Local model runner (any runtime) |
| `backend/ai/prompt_engine.py` | Dynamic prompt builder |
| `backend/ai/predictor.py` | Astro data + AI prediction fusion |
| `backend/ai/training.py` | Offline fine-tuning pipeline |
| `backend/ai/chat.py` | AI chat message handler |
| `backend/chat/ws_handler.py` | WebSocket connection manager |
| `backend/chat/ai_chat.py` | Multi-turn chat session |
| `backend/chat/human_booking.py` | Book human astrologer |
| `backend/chat/tier_gate.py` | Tier-based chat limits |
| `backend/chat/conversation.py` | Conversation history storage |
| `backend/chat/transcript.py` | PDF transcript export |
| `backend/api/routes/chat.py` | Chat REST + WebSocket endpoints |
| `frontend/src/app/chat/page.tsx` | Chat UI with real-time messages |
| `frontend/src/components/chat/message-bubble.tsx` | Chat message component |
| `frontend/src/lib/ws.ts` | WebSocket client |
| `database/migrations/005_chat.sql` | Conversations, messages, bookings tables |
| `tests/test_chat/test_ws_handler.py` | WebSocket connection tests |
| `tests/test_chat/test_tier_gate.py` | Tier gating tests |

### Phase 6 — Billing, Offers, Coupons, Referrals, One-Time (Week 9)
**Goal:** Full billing engine with all promotion types.

| File | Purpose |
|---|---|
| `backend/billing/plans.py` | Subscription tier definitions |
| `backend/billing/invoices.py` | Invoice generation |
| `backend/billing/payments.py` | Payment processor adapter interface |
| `backend/billing/currency.py` | Exchange rate manager |
| `backend/billing/usage.py` | Per-tenant usage metering |
| `backend/billing/offers.py` | Promo codes, discounts, BOGO |
| `backend/billing/coupons.py` | Coupon lifecycle management |
| `backend/billing/referrals.py` | Referral codes, rewards |
| `backend/billing/one_time.py` | One-time purchases |
| `backend/api/routes/billing.py` | Billing API endpoints |
| `frontend/src/app/billing/page.tsx` | Billing page with plan selector |
| `frontend/src/components/billing/plan-selector.tsx` | Plan comparison component |
| `database/migrations/006_billing.sql` | Plans, invoices, payments, coupons tables |
| `tests/test_billing/test_coupons.py` | Coupon validation tests |
| `tests/test_billing/test_offers.py` | BOGO / bundle tests |
| `tests/test_billing/test_one_time.py` | One-time purchase tests |

### Phase 7 — Audit & Compliance (Week 10)
**Goal:** GDPR compliance, immutable logs, financial audit trail.

| File | Purpose |
|---|---|
| `backend/audit/logger.py` | Immutable audit log with hash chain |
| `backend/audit/gdpr.py` | Data export, right to be forgotten |
| `backend/audit/retention.py` | Data retention policies |
| `backend/audit/financial.py` | Financial audit trail |
| `backend/audit/session_replay.py` | Session recording (opt-in) |
| `backend/audit/compliance_report.py` | PDF compliance report generator |
| `backend/api/routes/audit.py` | Audit log API (admin only) |
| `frontend/src/app/admin/audit/page.tsx` | Audit log viewer |
| `database/migrations/007_audit.sql` | Audit log table with hash chain column |
| `tests/test_audit/test_logger.py` | Immutability tests |
| `tests/test_audit/test_gdpr.py` | Data export/deletion tests |

### Phase 8a — Identity & KYC + Geo (Week 11-12)
**Goal:** Identity verification (KYC, documents, liveness) + geolocation/timezone services.

| File | Purpose |
|---|---|
| `backend/identity/kyc.py` | KYC workflow state machine |
| `backend/identity/profile_verify.py` | ID + selfie verification |
| `backend/identity/documents.py` | Document upload, scan, encrypted storage |
| `backend/identity/liveness.py` | Liveness challenge orchestration |
| `backend/geo/location.py` | IP → geolocation lookup (MaxMind GeoLite2) |
| `backend/geo/timezone.py` | Coordinate → IANA timezone |
| `backend/geo/coords.py` | Reverse geocoding (lat/lon → place) |
| `backend/geo/services.py` | Location-based service routing |
| `backend/api/routes/identity.py` | Identity/KYC API endpoints |
| `backend/api/routes/geo.py` | Geolocation API endpoints |
| `frontend/src/app/settings/identity/page.tsx` | Identity management UI |
| `frontend/src/components/geo/location-picker.tsx` | Birth location autocomplete |
| `database/migrations/010_identity_geo.sql` | KYC records, documents, geolocation cache |
| `tests/test_identity/test_kyc.py` | KYC workflow tests |
| `tests/test_geo/test_location.py` | IP geolocation tests |
| `tests/test_geo/test_timezone.py` | Timezone detection tests |

### Phase 8b — MCP Server + RAG (Week 12-13)
**Goal:** MCP server for external AI tools, RAG over classical texts.

| File | Purpose |
|---|---|
| `backend/mcp/server.py` | MCP server entry point |
| `backend/mcp/tools.py` | Astrology tools via MCP |
| `backend/mcp/resources.py` | Ephemeris/chart data as MCP resources |
| `backend/mcp/prompts.py` | Pre-built prompts via MCP |
| `backend/rag/embeddings.py` | Local embedding model (any runtime) |
| `backend/rag/vector_store.py` | DB-native vector similarity search |
| `backend/rag/indexer.py` | Index classical texts |
| `backend/rag/retriever.py` | Semantic retrieval + reranking |
| `backend/api/routes/mcp.py` | MCP endpoint |
| `database/migrations/011_rag.sql` | Indexed texts + vector column |
| `tests/test_mcp/test_tools.py` | MCP tool invocation tests |
| `tests/test_rag/test_retriever.py` | Retrieval accuracy tests |

### Phase 12 — Reports + Marketplace + Campaigns (Week 15-16)
**Goal:** PDF reports, astrologer marketplace, marketing campaigns.

| File | Purpose |
|---|---|
| `backend/reports/generator.py` | PDF report builder |
| `backend/reports/birth_report.py` | Birth chart report |
| `backend/reports/matching_report.py` | Kundali matching report |
| `backend/reports/yearly_report.py` | Yearly prediction report |
| `backend/marketplace/astrologer.py` | Astrologer profiles |
| `backend/marketplace/booking.py` | Appointment scheduling |
| `backend/marketplace/review.py` | Reviews & ratings |
| `backend/marketplace/payout.py` | Payout calculation |
| `backend/marketplace/availability.py` | Availability calendar |
| `backend/campaigns/engine.py` | Campaign lifecycle manager |
| `backend/campaigns/rules.py` | Targeting rules |
| `backend/campaigns/channels.py` | Email/push/in-app channels |
| `backend/campaigns/analytics.py` | Campaign analytics |
| `backend/campaigns/templates.py` | i18n campaign templates |
| `backend/api/routes/reports.py` | Report generation API |
| `backend/api/routes/marketplace.py` | Marketplace API |
| `backend/api/routes/campaigns.py` | Campaign API |
| `frontend/src/app/marketplace/page.tsx` | Astrologer marketplace |
| `frontend/src/app/admin/campaigns/page.tsx` | Campaign management |
| `frontend/src/components/marketplace/booking-form.tsx` | Booking form component |
| `database/migrations/009_reports_marketplace_campaigns.sql` | Tables for all three |
| `tests/test_reports/test_generator.py` | Report generation tests |
| `tests/test_marketplace/test_booking.py` | Booking flow tests |

### Phase 13 — Frontend Polish + Dashboard (Week 16-17)
**Goal:** Complete user-facing UI, admin panel, responsive design.

| File | Purpose |
|---|---|
| `frontend/src/app/dashboard/page.tsx` | User dashboard |
| `frontend/src/app/admin/page.tsx` | Admin dashboard |
| `frontend/src/app/admin/tenants/page.tsx` | Tenant management |
| `frontend/src/app/admin/rbac/page.tsx` | Role & permission manager |
| `frontend/src/app/admin/billing/page.tsx` | Billing admin |
| `frontend/src/components/ui/*` | Reusable UI components |
| `frontend/src/styles/globals.css` | Theme variables, responsive CSS |
| `frontend/{framework_config}` | Framework configuration |
| `frontend/tailwind.config.js` | Tailwind setup |
| `frontend/src/hooks/useAuth.ts` | Auth hook |
| `frontend/src/hooks/useTenant.ts` | Tenant context hook |

### Phase 14 — Background Services + Polish (Week 17-19)
**Goal:** Horoscope generation, notifications, final integration.

| File | Purpose |
|---|---|
| `backend/services/scheduler.py` | Cron-like task runner |
| `backend/services/horoscope_gen.py` | Daily batch horoscope generation |
| `backend/services/notifications.py` | Email, push notification dispatcher |
| `scripts/setup.sh` | One-command local setup |
| `scripts/seed_locales.py` | Generate translation files |
| `scripts/generate_eclipses.py` | Pre-compute eclipse data |
| `database/seeds/001_default_tenant.sql` | Default tenant seed |
| `database/seeds/002_locales.sql` | Locale seed data |

### Phase 15 — Final Integration + Launch (Week 19-21)
**Goal:** End-to-end testing, performance tuning, production readiness.

- Full integration test suite: all API endpoints with real tenant context
- Performance benchmarks: chart generation < 2s, prediction < 5s
- Security audit: OWASP top 10, dependency scan, secrets check
- Load testing: 1000 concurrent users on chart generation
- Documentation: API docs, tenant setup guide, architecture docs
- Production Dockerfile optimization, health checks
- CI/CD pipeline: automated deploy on merge to main

---

## MILESTONES

| # | Milestone | Phase | What Ships |
|---|---|---|---|
| M0 | Project Scaffold | Phase 0 | `docker compose up` works, CI passes green |
| M1 | Multi-Tenant Working | Phase 1 | Two tenants can have different branding + language |
| M2 | Ephemeris Accurate | Phase 2 | Planet positions match Swiss Ephemeris reference |
| M3 | Charts & Predictions | Phase 3 | User can generate a birth chart + see predictions |
| M4 | Auth & RBAC | Phase 4 | Login, roles, permissions all enforced |
| M5 | AI Chat Works | Phase 5 | Real-time chat with AI + human booking |
| M6 | Billing + Promos | Phase 6 | Subscriptions, coupons, referrals, one-time all working |
| M7 | Compliance Ready | Phase 7 | GDPR export/delete, immutable logs verified |
| M8 | MCP + RAG Live | Phase 8 | External tools can call astrology via MCP |
| M9 | Full Platform | Phase 9-11 | Reports, marketplace, campaigns all integrated |
| M10 | Production Launch | Phase 12 | Load tested, documented, CI/CD green |

---

## KEY TECHNICAL DECISIONS

1. **No external astrology library** — all math (ephemeris, house systems, ayanamsa) implemented from first principles
2. **No cloud AI API** — all inference runs locally via any on-server model runtime (ONNX, llama.cpp, vLLM, Ollama, etc.)
3. **Row-Level Security** — every table enforces tenant isolation at the database level
4. **Immutable audit logs** — hash chain makes tampering detectable (each row hashes the previous)
5. **Zero CSS framework** — responsive CSS with custom properties for white-label theming
6. **Self-hosted OAuth2** — no external auth provider, full control over tokens and scopes
7. **In-DB vector storage for RAG** — embeddings stored directly in your relational DB with a vector extension (pgvector, mysql vectors, or equivalent), no separate vector DB needed
8. **WebSocket for chat** — real-time AI chat + human consultation in one connection
9. **Hash chain audit trail** — SHA-256 of previous row's hash appended to each new audit entry
10. **Canvas chart rendering** — birth chart drawn client-side with HTML5 Canvas, zero library

---

## RISK REGISTER

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Ephemeris math accuracy | Medium | High | Validate against Swiss Ephemeris reference data for 100+ test dates |
| AI model quality | High | High | Start with rule-based predictions, add AI gradually; human review pipeline |
| Multi-language coverage | Medium | Medium | Start with 5 core languages, add others incrementally; community contributions |
| Tenant isolation breach | Low | Critical | Database-level RLS as the first line; middleware as second; regular audits |
| Chart rendering performance | Medium | Medium | Canvas rendering is fast; lazy-load planets; cache chart data |
| WebSocket scale | Medium | Medium | event broker pub/sub for horizontal scaling; connection limits per tenant |
| GDPR compliance gaps | Medium | High | Legal review of GDPR flows; automated data export/deletion tests |
| RAG retrieval quality | Medium | Medium | Start with small corpus (2-3 texts), expand as quality improves |
| Payment processing complexity | High | Medium | Abstract payment adapters; start with test mode only |

---

## SPRINT PLANNING

Each phase = 1-2 week sprint.
Working sequentially: Phase 0 must complete before Phase 1, etc.
At the end of each phase:
- All tests for that module pass
- API endpoints documented in OpenAPI spec
- Frontend pages working for user-facing features
- Database migrations tested (forward + rollback)

---

## SUCCESS CRITERIA

- [ ] `docker compose up` starts all services in < 30s
- [ ] Planet positions accurate to < 1 arc-minute vs Swiss Ephemeris
- [ ] Birth chart generation < 2s for any date/location
- [ ] 20+ languages with complete translation coverage for UI
- [ ] Multi-tenant isolation verified: User A cannot see Tenant B's data
- [ ] RBAC: 5 built-in roles + unlimited custom roles, all enforced
- [ ] AI chat handles 100 concurrent WebSocket connections
- [ ] Immutable audit log: tamper detection works (modified row = hash mismatch)
- [ ] GDPR: data export completes in < 30s, deletion anonymizes in < 10s
- [ ] MCP server exposes all 5 core astrology tools
- [ ] RAG retrieves relevant classical text passages in < 500ms
- [ ] PDF reports generated with tenant branding in < 5s
- [ ] Coupons, referrals, BOGO all work with correct discount calculation
- [ ] One-time purchases work without subscription
- [ ] Campaign engine sends targeted messages with tracking
- [ ] Astrologer marketplace: book → session → review → payout flow works
- [ ] CI pipeline passes: lint + test + build in < 5 minutes

---

## APPENDIX: LANGUAGE LIST

1. English (en)
2. Hindi (hi)
3. Tamil (ta)
4. Bengali (bn)
5. Marathi (mr)
6. Telugu (te)
7. Kannada (kn)
8. Malayalam (ml)
9. Gujarati (gu)
10. Punjabi (pa)
11. Urdu (ur)
12. Sanskrit (sa)
13. Nepali (ne)
14. Sinhala (si)
15. Thai (th)
16. Burmese (my)
17. Japanese (ja)
18. Korean (ko)
19. Mandarin (zh)
20. Spanish (es)

## APPENDIX: SUBSCRIPTION TIERS

| Tier | Price (USD/mo) | Charts/mo | Predictions | AI Chat | Reports | Astrologer Access | White-label |
|---|---|---|---|---|---|---|---|
| Free | $0 | 5 | 5 | 0 msgs | 0 | No | No |
| Pro | $29 | 100 | 100 | 50 msgs | 5 | 2 sessions | No |
| Business | $99 | 1000 | 1000 | Unlimited | Unlimited | 10 sessions | Yes |
| Enterprise | Custom | Unlimited | Unlimited | Unlimited | Unlimited | Unlimited | Yes |

## APPENDIX: CURRENCY SUPPORT

- USD (primary), EUR, GBP, INR
- Exchange rates updated daily (self-managed, no external API)
- Invoice amounts stored in both original currency and USD equivalent
- Tenant selects their billing currency; auto-convert at rate on invoice date

---

*End of plan. Ready for Phase 0 when approved.*
## BUILD PHASES (22 Weeks)

### Phase 0 — Project Scaffolding (Week 1)
**Goal:** Empty folder → working backend + frontend with RLS, i18n foundation.

- Create directory structure (all 25 modules)
- [ ] Project manifests (setup files for chosen language/framework)
- [ ] `docker-compose.yml`: DB engine (any relational DB), cache store, reverse proxy
- [ ] DB migration framework (Alembic, Django ORM migrations, Knex.js, or equivalent)
- [ ] Row-level security policies for tenant isolation (your DB engine's RLS or equivalent)
- [ ] i18n: language code registry, base translation loader, frontend i18next setup
- [ ] Root config: env-based tenant resolution, logging
- [ ] Docker build & run verification
- **Deliverables:** `docker compose up` starts DB + cache + reverse proxy; services return 200
- **Milestone:** Project scaffolds run with zero errors

---

### Phase 1 — Tenant Engine (Week 2)
**Goal:** Multi-tenant CRUD, subdomain routing, tenant configs.

- [ ] Tenant models (id, name, subdomain, plan, config JSON, status)
- [ ] Tenant CRUD API (admin-only create, tenant self-edit config)
- [ ] Tenant middleware: subdomain → tenant context (async)
- [ ] White-label config: logo URL, primary color, fonts, domain override
- [ ] Frontend: `/tenants` admin page (list, create, edit, toggle active/inactive)
- [ ] RLS policies: every table has `tenant_id` column; queries auto-filtered
- **Deliverables:** 2 test tenants, subdomain routing works, white-label values load per tenant
- **Milestone:** Two isolated tenants can log in independently

---

### Phase 2 — Authentication & RBAC (Week 3)
**Goal:** Self-hosted auth (JWT/Paseto/OAuth2/OIDC) with full Role-Based Access Control.

- [ ] User model (id, email, password_hash, tenant_id, status)
- [ ] Token issuance, refresh, revocation (blacklist in cache/store)
- [ ] Self-hosted OAuth2 provider (authorization code flow for external app integration)
- [ ] Role model (id, name, tenant_id, permissions JSON array, hierarchy level)
- [ ] Permission model: granular actions (e.g., `user:create`, `billing:view`, `campaign:edit`)
- [ ] Custom roles: tenants create their own role+permission sets
- [ ] Role hierarchy: parent roles inherit child permissions
- [ ] Permission checks: middleware decorator `@require_perm("resource:action")`
- [ ] Frontend: login/register, role/permission manager at `/rbac`
- [ ] Admin users vs tenant users: different permission scopes
- **Deliverables:** Login, token-based sessions, role-based API gating, `/rbac` page
- **Milestone:** Different roles see different UI and API access

---

### Phase 3 — Billing Engine (Week 4)
**Goal:** Subscription plans, one-time purchases, currency conversion.

- [ ] Plan model (id, name, price_cents, interval, features JSON, currency)
- [ ] Subscription model (user_id, plan_id, status, next_billing_date, cancelled_at)
- [ ] One-time purchase model (id, user_id, item_id, amount, currency, purchased_at)
- [ ] Currency conversion service (daily rates loaded from a static JSON; update endpoint for admin)
- [ ] Payment simulation: webhook-based flow (Stripe-ready interface but simulated for now)
- [ ] Usage tracking: API call counts, report generation limits per plan
- [ ] Frontend: `/billing` page with plan display, upgrade/downgrade, one-time purchase buttons
- **Deliverables:** 3 sample plans, currency display, plan upgrade flow
- **Milestone:** Users can "purchase" plans and one-time items (simulated payments)

---

### Phase 4 — Offers, Discounts & Promotions (Week 5)
**Goal:** Full commercial engine: coupons, BOGO, bundles, referrals, tier-discounts.

- [ ] Campaign model (id, tenant_id, name, type, start_date, end_date, budget, status)
- [ ] Offer model (id, campaign_id, type[percent|fixed|bogo|bundle|tier], value, currency)
- [ ] Coupon code model (code, offer_id, usage_limit, used_count, expiry, min_purchase)
- [ ] Referral model (referral_code, referrer_id, referee_id, reward, status)
- [ ] BOGO engine: "buy X get Y free/ discounted" rules
- [ ] Bundle engine: group items/plans with combined discount
- [ ] Tier-discount: volume-based pricing (e.g., 10+ reports = 20% off)
- [ ] Application pipeline: coupon → referral → bundle → tier (order of operations)
- [ ] Frontend: `/campaigns` admin page (create/edit campaigns, view analytics)
- [ ] Cart/checkout integration: apply coupon codes, show referral rewards
- **Deliverables:** Full coupon flow, referral tracking, bundle creation, BOGO rules
- **Milestone:** A tenant can run a promo campaign with coupons and track redemptions

---

### Phase 5 — Ephemeris & Astrology Engine (Weeks 6-7)
**Goal:** Planetary positions + Vedic + Western chart computation from scratch.

- [ ] Swiss Ephemeris math re-implementation (planetary position from Julian date)
- [ ] Coordinate systems: geocentric, heliocentric, topocentric
- [ ] Tropical & Sidereal zodiac (Lahiri ayanamsa)
- [ ] House system support: Placidus, Koch, Whole Sign
- [ ] Birth chart model (user_id, date, time, location_lat, location_lon, chart_type)
- [ ] Chart computation pipeline: planets → houses → aspects → chart data
- [ ] Western chart: sun/moon/mercury/venus/mars/jupiter/saturn/uranus/neptune/pluto + lunar nodes
- [ ] Vedic chart: additional planets (Rahu/Ketu), Dashas, Navamsa
- [ ] Compatibility/matching engine: 36-point gun Milan (Vedic), synastry (Western)
- [ ] Frontend: `/chart` page with HTML5 Canvas birth chart rendering
- [ ] Chart export: PNG download
- **Deliverables:** Accurate planetary positions (validate against known ephemeris data), interactive chart UI
- **Milestone:** Enter birth details → see full Vedic or Western chart with accurate positions

---

### Phase 6 — Predictions & Reports (Weeks 8-9)
**Goal:** Transits, progressions, AI predictions, PDF reports.

- [ ] Transit engine: current planets vs natal chart aspects
- [ ] Progression engine: secondary progressions (day-for-year)
- [ ] Prediction model (user_id, birth_chart_id, type[transit|progression|dasa], json_result, generated_at)
- [ ] Report generation engine: template-based PDF (HTML → PDF via wkhtmltopdf or WeasyPrint)
- [ ] Report templates: birth chart report, yearly forecast, compatibility report, career guidance
- [ ] Report scheduling: generate & email reports on a schedule
- [ ] Frontend: `/predictions` page with forecast display, report builder
- [ ] Report download: multi-format (PDF, PNG)
- [ ] Report catalog: users see their past reports, admins see tenant-wide stats
- **Deliverables:** Transit predictions, 4 report templates, PDF export
- **Milestone:** Users receive generated astrology reports in PDF

---

### Phase 7 — i18n & Localization (Week 10)
**Goal:** 20+ languages across all modules.

- [ ] Translation registry: language codes (en, hi, ta, te, kn, ml, bn, mr, gu, pa, ur, zh, ja, ko, ar, es, fr, de, pt, ru, it)
- [ ] Backend translation loader: JSON translation files per language
- [ ] Translation API: `GET /api/translations/{lang}` returns all keys for frontend
- [ ] Frontend i18n: i18next with language switcher
- [ ] Astrology term glossary per language (planet names, house names, aspect names)
- [ ] Date/number/currency formatting per locale
- [ ] RTL support for Arabic/Urdu
- [ ] Translation management admin page at `/tenants` (upload/edit translations)
- [ ] Report rendering in selected language
- **Deliverables:** Language switcher, 20 language packs (base English + translations for key UI), glossary
- **Milestone:** UI switches language without reload; reports render in selected language

---

### Phase 8 — AI Predictions & Local Inference (Week 11)
**Goal:** Local AI model for astrology predictions.

- [ ] Model runtime integration: load model, run inference (any runtime: ONNX, llama.cpp, vLLM, etc.)
- [ ] Astrology prediction model: chart data → prediction text (training data: rule-based predictions first)
- [ ] Prediction caching: cache with TTL (same chart = cached result)
- [ ] Prediction API: `POST /api/predictions/generate` (birth chart + type → prediction)
- [ ] Prediction streaming: server-sent events for long-running predictions
- [ ] Frontend: integrated predictions in `/predictions` page
- **Deliverables:** Model loading, prediction API, cached results
- **Milestone:** AI predictions load in <2s (cached) or <10s (fresh)

---

### Phase 8a — Identity & KYC + Geolocation (Week 11-12)
**Goal:** Identity verification (KYC, documents, liveness) + geolocation/timezone services.

| File | Purpose |
|---|---|
| `backend/identity/kyc.py` | KYC workflow state machine |
| `backend/identity/profile_verify.py` | ID + selfie verification |
| `backend/identity/documents.py` | Document upload, scan, encrypted storage |
| `backend/identity/liveness.py` | Liveness challenge orchestration |
| `backend/geo/location.py` | IP → geolocation lookup (MaxMind GeoLite2) |
| `backend/geo/timezone.py` | Coordinate → IANA timezone |
| `backend/geo/coords.py` | Reverse geocoding (lat/lon → place) |
| `backend/geo/services.py` | Location-based service routing |
| `backend/api/routes/identity.py` | Identity/KYC API endpoints |
| `backend/api/routes/geo.py` | Geolocation API endpoints |
| `frontend/src/app/settings/identity/page.tsx` | Identity management UI |
| `frontend/src/components/geo/location-picker.tsx` | Birth location autocomplete |
| `database/migrations/010_identity_geo.sql` | KYC records, documents, geolocation cache |
| `tests/test_identity/test_kyc.py` | KYC workflow tests |
| `tests/test_geo/test_location.py` | IP geolocation tests |
| `tests/test_geo/test_timezone.py` | Timezone detection tests |

---

### Phase 10 — RAG Knowledge Base (Week 12-13)
**Goal:** Retrieve classical astrology texts for AI-augmented answers.

- [ ] Document ingestion: classical texts (Brihat Parashara Hora Shastra, Taittriya, etc.) → text chunks
- [ ] Embedding model: any local embedding model (sentence transformer, llama.cpp embeddings, or equivalent; no cloud API)
- [ ] Vector store: DB-native or flat file vector similarity search
- [ ] Chunking strategy: 512-token chunks with overlap
- [ ] Retrieval: similarity search (cosine), top-K results
- [ ] RAG pipeline: user question → embedding → retrieve chunks → LLM prompt → answer
- [ ] Source citation: each answer includes text source reference
- [ ] Frontend: integrated into chat and prediction pages
- **Deliverables:** Document ingestion API, vector search, RAG response pipeline
- **Milestone:** Ask a question about planetary Dasha → get cited answer from classical text

---

### Phase 11 — MCP Server (Week 13-14)
**Goal:** Model Context Protocol for external AI tool integration.

- [ ] MCP transport: stdio + HTTP SSE (Server-Sent Events)
- [ ] Tool definitions: birth_chart, predict, match, get_transit, lookup_planet
- [ ] Request/response schema: JSON-RPC 2.0 compliant
- [ ] Tool execution: call internal astrology engine from MCP
- [ ] Authentication: Bearer token in MCP transport headers
- [ ] Tenant isolation: MCP tools respect tenant context
- **Deliverables:** MCP server endpoint, 5+ tools, JSON-RPC compliance
- **Milestone:** External AI app can call astrology tools via MCP

---

### Phase 11 — AI Chat Consultancy (Week 14)
**Goal:** Real-time chat with AI and human astrologers.

- [ ] WebSocket server: WebSocket endpoints (any framework)
- [ ] Chat session model (id, user_id, type[ai|human], status, started_at, ended_at)
- [ ] Message model (session_id, role[user|assistant|system], content, timestamp)
- [ ] AI chat handler: stream predictions + RAG context via WebSocket
- [ ] Tier-gating: free tier gets limited AI messages, premium gets unlimited
- [ ] Human chat booking: calendar slots, astrologer selection, booking confirmation
- [ ] Chat history: paginated load, searchable
- [ ] Frontend: `/chat` page with real-time message stream, booking UI
- **Deliverables:** WebSocket chat, AI responses, human booking flow
- **Milestone:** Users chat with AI astrologer in real-time; book human sessions

---

### Phase 12 — Human Astrologer Marketplace (Week 15)
**Goal:** Astrologers sign up, get rated, handle bookings.

- [ ] Astrologer model (id, tenant_id, user_id, name, bio, languages, specialties, rating, status)
- [ ] Availability model (astrologer_id, day_of_week, start_time, end_time, timezone)
- [ ] Booking model (id, user_id, astrologer_id, slot_start, slot_end, status, payment_status)
- [ ] Review model (booking_id, rating 1-5, comment, language)
- [ ] Astrologer dashboard: bookings, earnings, reviews, availability editor
- [ ] Marketplace page: search/filter astrologers by language, specialty, rating, price
- [ ] Commission model: platform takes X% per booking
- [ ] Frontend: `/marketplace` browse page, astrologer profile pages, booking flow
- **Deliverables:** Astrologer onboarding, availability management, booking system, review system
- **Milestone:** Users browse astrologers, book sessions, leave reviews

---

### Phase 13 — Campaign Engine (Week 16)
**Goal:** Email/push notification campaigns with scheduling & analytics.

- [ ] Campaign model (id, tenant_id, name, type[email|push|in-app], audience, schedule, status)
- [ ] Audience segmentation: by plan, by language, by activity, by birth chart data
- [ ] Email template engine: HTML templates with personalization tokens
- [ ] Push notification service: Firebase Cloud Messaging (optional, local fallback)
- [ ] Campaign analytics: sent, opened, clicked, converted
- [ ] A/B testing: multiple variants, winner selection
- [ ] Frontend: `/campaigns` admin page with campaign builder & analytics dashboard
- **Deliverables:** Campaign creation, scheduling, audience targeting, analytics
- **Milestone:** Run a multi-audience email campaign with tracking

---

### Phase 14 — Audit & Compliance (Week 17)
**Goal:** GDPR compliance, immutable audit logs, financial audit, session replay.

- [ ] Audit log model (id, tenant_id, user_id, action, resource, old_value, new_value, ip, user_agent, timestamp)
- [ ] Immutable logging: write-only, SHA-256 chained hashes (tamper-proof)
- [ ] GDPR endpoints: data export (JSON), data deletion (anonymize), consent tracking
- [ ] Data retention policies: configurable TTL per data type
- [ ] Financial audit: transaction log with checksums, reconciliation reports
- [ ] Session replay: record user actions (mouse clicks, navigation) as event stream
- [ ] Consent management: cookie consent, processing consent per data type
- [ ] Frontend: `/audit` admin page with log viewer, GDPR controls
- **Deliverables:** Immutable log chain, data export/delete, consent UI
- **Milestone:** Pass a GDPR compliance checklist; audit logs tamper-proof

---

### Phase 15 — Deployment & Production Readiness (Weeks 18-22)
**Goal:** Production-grade deployment with CI/CD, monitoring, scaling.

- [ ] Production Docker Compose: DB, cache store, reverse proxy (SSL termination), app servers
- [ ] CI/CD pipeline: GitHub Actions or equivalent (lint → test → build → deploy)
- [ ] Health checks: `/health` endpoint with DB/cache status
- [ ] Rate limiting: per-tenant, per-endpoint (sliding window in store)
- [ ] CDN integration: static assets, chart images
- [ ] Backup strategy: automated DB dumps, config backup
- [ ] Load testing: simulate 1000 concurrent users
- [ ] Security audit: dependency scan, RLS verification, auth hardening
- **Deliverables:** Production Docker Compose, CI/CD, health checks, backup scripts
- **Milestone:** Platform runs in production-like environment with monitoring

---

## DATABASE SCHEMA (Key Tables)

> **Note:** Types below use common SQL naming for illustration — adapt to your DB engine's actual types (PostgreSQL, MySQL, SQLite, SQL Server, etc.). No schema should be hard-coded; all tables, columns, indexes, foreign keys are dynamically configurable from the Admin Portal (see next section).

```
tenants
├── id (UUID (or equivalent surrogate key), PK)
├── name
├── subdomain (unique)
├── plan_id (FK → plans)
├── config (JSON/JSONB: white-label settings)
├── status (active, suspended, trial)
├── created_at, updated_at

users
├── id (UUID (or equivalent surrogate key), PK)
├── tenant_id (FK → tenants)
├── email (unique per tenant)
├── password_hash
├── status
├── created_at, updated_at

roles
├── id (UUID (or equivalent surrogate key), PK)
├── tenant_id (FK → tenants)
├── name
├── permissions (JSON/JSONB: array of "resource:action")
├── hierarchy_level (int)
├── parent_role_id (FK → roles, nullable)

user_roles
├── user_id (FK → users)
├── role_id (FK → roles)

plans
├── id (UUID (or equivalent surrogate key), PK)
├── tenant_id (FK → tenants)
├── name
├── price_cents (int)
├── currency (ISO 4217)
├── interval (month, year, one-time)
├── features (JSON/JSONB)

subscriptions
├── id (UUID (or equivalent surrogate key), PK)
├── user_id (FK → users)
├── plan_id (FK → plans)
├── status (active, cancelled, past_due)
├── current_period_start, current_period_end
├── cancelled_at

payments
├── id (UUID (or equivalent surrogate key), PK)
├── user_id (FK → users)
├── amount_cents
├── currency
├── type (subscription, one-time, refund)
├── status
├── checksum (SHA-256 of transaction data)
├── created_at

birth_charts
├── id (UUID (or equivalent surrogate key), PK)
├── user_id (FK → users)
├── birth_date, birth_time
├── birth_lat, birth_lon, birth_location
├── chart_type (vedic, western)
├── house_system
├── computed_data (JSON/JSONB: planet positions, houses, aspects)
├── created_at

campaigns
├── id (UUID (or equivalent surrogate key), PK)
├── tenant_id (FK → tenants)
├── name, type
├── start_date, end_date
├── budget, spent
├── status

offers
├── id (UUID (or equivalent surrogate key), PK)
├── campaign_id (FK → campaigns)
├── type (percent, fixed, bogo, bundle, tier)
├── value
├── conditions (JSON/JSONB)

coupons
├── id (UUID (or equivalent surrogate key), PK)
├── code (unique)
├── offer_id (FK → offers)
├── usage_limit, used_count
├── expiry, min_purchase

referrals
├── id (UUID (or equivalent surrogate key), PK)
├── referrer_id (FK → users)
├── referee_id (FK → users)
├── code
├── reward_amount
├── status

predictions
├── id (UUID (or equivalent surrogate key), PK)
├── user_id (FK → users)
├── birth_chart_id (FK → birth_charts)
├── type (transit, progression, dasa)
├── result (JSON/JSONB)
├── cached (bool)
├── created_at

reports
├── id (UUID (or equivalent surrogate key), PK)
├── user_id (FK → users)
├── birth_chart_id (FK → birth_charts)
├── template
├── language
├── content (JSON/JSONB)
├── pdf_path
├── created_at

chat_sessions
├── id (UUID (or equivalent surrogate key), PK)
├── user_id (FK → users)
├── type (ai, human)
├── status, started_at, ended_at

chat_messages
├── id (UUID (or equivalent surrogate key), PK)
├── session_id (FK → chat_sessions)
├── role (user, assistant, system)
├── content
├── created_at

astrologers
├── id (UUID (or equivalent surrogate key), PK)
├── tenant_id (FK → tenants)
├── user_id (FK → users)
├── name, bio
├── languages (JSON/JSONB)
├── specialties (JSON/JSONB)
├── rating (float, 0-5)
├── price_per_session
├── status

bookings
├── id (UUID (or equivalent surrogate key), PK)
├── user_id (FK → users)
├── astrologer_id (FK → astrologers)
├── slot_start, slot_end
├── status (pending, confirmed, completed, cancelled)
├── payment_status

reviews
├── id (UUID (or equivalent surrogate key), PK)
├── booking_id (FK → bookings)
├── rating (1-5)
├── comment
├── created_at

rag_documents
├── id (UUID (or equivalent surrogate key), PK)
├── source_text
├── chunk_index
├── embedding (vector)
├── metadata (JSON/JSONB: source, language)

audit_logs
├── id (UUID (or equivalent surrogate key), PK)
├── tenant_id (FK → tenants)
├── user_id (FK → users)
├── action
├── resource
├── old_value (JSON/JSONB)
├── new_value (JSON/JSONB)
├── ip_address
├── user_agent
├── hash_chain (SHA-256 of prev hash + this row)
├── created_at

translations
├── id (UUID (or equivalent surrogate key), PK)
├── tenant_id (FK → tenants)
├── language_code
├── key
├── value
├── updated_at
```

## TEST STRATEGY

- **Unit tests:** test framework for all backend modules (target: 80%+ coverage)
  - Each module gets `tests/` folder with unit tests
  - Astrology engine: validate planetary positions against known values
  - Billing: test coupon application order, BOGO logic, bundle pricing
  - Auth: test token flow, permission checks, role hierarchy
- **Integration tests:** API endpoint tests
  - Multi-tenant isolation: verify RLS blocks cross-tenant access
  - Campaign + offer + coupon full flow
- **Frontend tests:** component test library for key layouts
  - Language switcher, chart rendering, booking flow
- **E2E tests:** browser automation framework for critical user journeys
  - Sign up → create chart → get prediction → download report
  - Book astrologer → complete session → leave review
- **Security tests:** Auth bypass attempts, SQL injection, XSS
- **Performance tests:** load test with 1000 concurrent users (Locust)
- **CI:** run on every PR; block merge on failure

## DEPLOYMENT STRATEGY

- **Development:** `docker compose up` (DB, cache store, backend, frontend)
- **Staging:** separate Docker Compose with production-like config
- **Production:**
  - Reverse proxy (SSL termination)
  - App server workers (backend)
  - Standalone build output (frontend)
  - DB with RLS, vector extension
  - Cache store (sessions, rate-limiting)
  - Queue workers (async tasks: report generation, email, scheduled predictions)
  - Health check endpoint with auto-restart
- **CI/CD:** your CI platform
  - PR: lint → test → build
  - Merge to main: deploy to staging
  - Manual approval: deploy to production

## SECURITY & COMPLIANCE

- **Authentication:** token-based auth with short expiry (15 min access, 7-day refresh), blacklist in cache/store
- **Authorization:** Row-Level Security (or equivalent tenant isolation in your DB engine) + RBAC for user roles
- **Data encryption:** HTTPS everywhere, passwords hashed with bcrypt, PII encrypted at rest
- **GDPR:** data export, deletion (anonymize), consent tracking, 30-day deletion SLA
- **Audit:** immutable SHA-256 chained logs, tamper detection
- **Rate limiting:** per-tenant sliding window (cache store)
- **Input validation:** request/response models (any validation framework), SQL parameterized queries only
- **CSP headers:** strict content-security-policy
- **Dependency scanning:** weekly automated check

## THIRD-PARTY NOTICES

All code is original, generated from scratch. The only external dependencies are standard libraries:
- Relational DB engine (PostgreSQL, MySQL, SQLite, or equivalent — with tenant isolation)
- Cache store (or equivalent for caching / pub/sub)
- Local model inference runtime (or equivalent)
- Backend language runtime + ecosystem
- Frontend SPA/SSR stack (or equivalent)

No GPL/AGPL code is used. All dependencies use permissive licences (MIT, Apache-2.0, BSD).

## RISKS & MITIGATIONS

| Risk | Impact | Mitigation |
|------|--------|------------|
| Ephemeris accuracy | Wrong planetary positions | Cross-validate against Swiss Ephemeris output; unit tests with known dates |
| ONNX model quality | Bad predictions | Start with rule-based predictions; train model on curated data |
| Multi-tenant data leak | Catastrophic | RLS at DB level + application-level checks + audit logging |
| 20-language translation scope | Slow delivery | Start with 5 languages (EN, HI, TA, TE, ES); add others incrementally |
| WebSocket scaling | Connection limits | Use event broker pub/sub for WebSocket scaling; connection pooling |
| Report PDF generation | Slow rendering | Pre-compute + cache; async generation with notification |

## GLOSSARY

- **RLS** — Row-Level Security (DB feature for multi-tenant isolation; equivalent in your DB engine)
- **MCP** — Model Context Protocol (standard for AI tool integration)
- **RAG** — Retrieval-Augmented Generation (combine vector search with LLM)
- **BOGO** — Buy One Get One (promotional pricing)
- **Dasha** — Vedic astrology period system (Mahadasha, Antardasha)
- **Navamsa** — Vedic divisional chart (D-9)
- **Ayanamsa** — Difference between tropical and sidereal zodiac
- **White-label** — Tenant-customized branding (logo, colors, domain)

## APPENDIX A: API ENDPOINTS (Summary)

```
Core:
  GET  /health
  GET  /api/config

Tenants:
  POST /api/tenants
  GET  /api/tenants
  GET  /api/tenants/:id
  PUT  /api/tenants/:id
  DEL  /api/tenants/:id

Auth:
  POST /api/auth/register
  POST /api/auth/login
  POST /api/auth/refresh
  POST /api/auth/logout
  GET  /api/auth/me

RBAC:
  POST /api/roles
  GET  /api/roles
  PUT  /api/roles/:id
  DEL  /api/roles/:id
  POST /api/users/:id/roles
  DEL  /api/users/:id/roles/:role_id

Billing:
  GET  /api/plans
  POST /api/subscriptions
  GET  /api/subscriptions/me
  PUT  /api/subscriptions/:id
  POST /api/payments
  GET  /api/currencies

Offers & Promotions:
  POST /api/campaigns
  GET  /api/campaigns
  PUT  /api/campaigns/:id
  POST /api/offers
  GET  /api/offers/:campaign_id
  POST /api/coupons
  POST /api/coupons/validate/:code
  GET  /api/referrals/me
  POST /api/referrals/apply/:code
  POST /api/cart/apply-coupon
  GET  /api/cart/bundles

Ephemeris & Astrology:
  POST /api/birth-charts
  GET  /api/birth-charts/me
  GET  /api/birth-charts/:id
  GET  /api/ephemeris/planets/:date
  GET  /api/ephemeris/planets/:date/:lat/:lon
  POST /api/matching
  GET  /api/transits/:birth_chart_id

Predictions & Reports:
  POST /api/predictions/generate
  GET  /api/predictions/me
  GET  /api/predictions/:id
  POST /api/reports/generate
  GET  /api/reports/me
  GET  /api/reports/:id/download

i18n:
  GET  /api/translations/:lang
  POST /api/translations (admin)

AI Chat:
  WS   /ws/chat/:session_id
  POST /api/chat/sessions
  GET  /api/chat/sessions/me
  GET  /api/chat/sessions/:id/messages

MCP Server:
  WS   /ws/mcp
  POST /api/mcp/tools

Human Marketplace:
  GET  /api/astrologers
  GET  /api/astrologers/:id
  POST /api/astrologers (astrologer self-registration)
  PUT  /api/astrologers/:id
  GET  /api/astrologers/me/dashboard
  POST /api/bookings
  GET  /api/bookings/me
  PUT  /api/bookings/:id
  POST /api/reviews
  GET  /api/reviews/:astrologer_id

Campaigns:
  POST /api/campaigns/send
  GET  /api/campaigns/:id/analytics

Audit & Compliance:
  GET  /api/audit/logs
  POST /api/gdpr/export
  POST /api/gdpr/delete
  GET  /api/consent
  PUT  /api/consent
```

## APPENDIX B: FRONTEND PAGES

```
/                           — Home (landing, tenant-aware)
/login                      — Login / Register
/dashboard                  — User dashboard (charts, predictions, subscriptions)
/chart                      — Birth chart viewer + builder
/predictions                — AI predictions + forecasts
/reports                    — Report catalog + builder
/billing                    — Plans, subscription management, one-time purchases
/coupons                    — Apply coupon codes, view active promotions
/referrals                  — Referral program page
/marketplace                — Astrologer marketplace (browse, book)
/astrologer/:id             — Astrologer profile page
/chat                       — AI chat + human booking
/campaigns                  — Campaign builder & analytics (admin)
/tenants                    — Tenant management (super-admin)
/rbac                       — Role & permission manager (admin)
/audit                      — Audit log viewer, GDPR controls (admin)
/settings                   — User settings (language, profile, notifications)
```

## APPENDIX C: CONFIGURATION

```env
# Core
APP_ENV=production
APP_SECRET_KEY=<generated>
APP_HOST=0.0.0.0
APP_PORT=8000

# Database
DATABASE_URL={your_db}://user:pass@localhost:5432/luck_db

# Cache
CACHE_URL=cache://localhost:6379  # or equivalent (Redis, Memcached, etc.)

# Token (Session)
TOKEN_ACCESS_EXPIRE_MINUTES=15
TOKEN_REFRESH_EXPIRE_DAYS=7

# Tenant Resolution
TENANT_RESOLUTION_METHOD=subdomain  # or: header, path
DEFAULT_TENANT=main

# i18n
DEFAULT_LANGUAGE=en
SUPPORTED_LANGUAGES=en,hi,ta,te,kn,ml,bn,mr,gu,pa,ur,zh,ja,ko,ar,es,fr,de,pt,ru,it

# Billing
DEFAULT_CURRENCY=USD
PAYMENT_PROVIDER=stripe  # or: simulated

# AI
MODEL_PATH=models/astrology_prediction.onnx  # any model runtime format
RAG_EMBEDDING_MODEL=models/sentence-transformer.onnx
RAG_VECTOR_STORE=pgvector  # or: flatfile

# Email (for campaigns)
EMAIL_PROVIDER=smtp
SMTP_HOST=localhost
SMTP_PORT=587

# Rate Limiting
RATE_LIMIT_REQUESTS=100
RATE_LIMIT_WINDOW_SECONDS=60

# Audit
AUDIT_ENABLED=true
AUDIT_RETENTION_DAYS=90
```

---
*End of Master Plan — 20 modules, 22 weeks, 442+ lines of specification.*
*Next step: Phase 0 (scaffolding) begins after approval.*
