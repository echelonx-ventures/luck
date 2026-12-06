# Luck Platform — Architecture Documentation

**Version:** 1.0
**Last Updated:** 2026-12-06

---

## System Overview

Luck is a multi-tenant Vedic Astrology SaaS platform built with a modern, cloud-native architecture. It provides birth chart calculations, AI-powered predictions, kundali matching, astrologer marketplace, and subscription billing.

```
┌─────────────────────────────────────────────────────────────────────┐
│                        CLIENTS                                       │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                  │
│  │   Browser   │  │   Mobile    │  │  MCP Client │                  │
│  │  (Next.js)  │  │   (PWA)     │  │   (Claude)  │                  │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘                  │
└─────────┼────────────────┼────────────────┼─────────────────────────┘
          │                │                │
          ▼                ▼                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      NGINX (Reverse Proxy)                          │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  TLS Termination │ Rate Limiting │ WAF │ Static Caching     │   │
│  └─────────────────────────────────────────────────────────────┘   │
└─────────────────────────┬───────────────────────────────────────────┘
                          │
        ┌─────────────────┼─────────────────┐
        ▼                 ▼                 ▼
┌───────────────┐ ┌───────────────┐ ┌───────────────┐
│   Frontend    │ │   Backend     │ │  WebSocket    │
│  (Next.js)    │ │  (FastAPI)    │ │   Server      │
│  Port: 3000   │ │  Port: 8000   │ │  (in FastAPI) │
└───────┬───────┘ └───────┬───────┘ └───────┬───────┘
        │                 │                 │
        └─────────────────┼─────────────────┘
                          ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        DATA LAYER                                    │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐              │
│  │ PostgreSQL 16│  │   Redis 7    │  │  Object Store│              │
│  │  (Primary)   │  │  (Cache/RL)  │  │   (S3/R2)    │              │
│  └──────────────┘  └──────────────┘  └──────────────┘              │
└─────────────────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      OBSERVABILITY                                   │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐            │
│  │ Prometheus│  │  Grafana │  │  Sentry  │  │   OTel   │            │
│  │  Metrics  │  │ Dashboards│  │  Errors  │  │  Traces  │            │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘            │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Technology Stack

### Frontend
| Component | Technology | Version |
|-----------|------------|---------|
| Framework | Next.js | 16.4.6 (App Router, Turbopack) |
| Language | TypeScript | 5.x |
| Styling | Tailwind CSS | 3.x |
| State | React Query + Zustand | Latest |
| i18n | next-intl | 3.x |
| Charts | Recharts / D3 | Latest |
| Testing | Vitest + Playwright | Latest |

### Backend
| Component | Technology | Version |
|-----------|------------|---------|
| Framework | FastAPI | 0.115+ |
| Language | Python | 3.13 |
| ORM | SQLAlchemy | 2.0 (async) |
| Database | PostgreSQL | 16 |
| Cache/Queue | Redis | 7 |
| Auth | JWT (RS256) + Argon2id | python-jose, argon2-cffi |
| Validation | Pydantic | v2 |
| Testing | pytest + pytest-asyncio | Latest |
| Observability | OpenTelemetry, Prometheus | Latest |

### Infrastructure
| Component | Technology |
|-----------|------------|
| Container | Docker (multi-stage) |
| Orchestration | Docker Compose / Kubernetes (planned) |
| Reverse Proxy | Nginx (Alpine) |
| SSL | Let's Encrypt (Certbot) |
| CI/CD | GitHub Actions |
| Monitoring | Prometheus + Grafana + OTel |
| Logging | Structured JSON → Loki (planned) |

---

## Core Architectural Patterns

### 1. Multi-Tenant Architecture (Shared Database, Shared Schema)

```
Tenant Isolation Strategy:
├── Row-Level Security (RLS) Policies  ← PRIMARY enforcement
├── TenantMiddleware (request context) ← Application layer
├── Scoped Queries (tenant_id filter)  ← ORM level
└── JWT Claims (tenant_id, roles)      ← Token level
```

**Key Tables with RLS:**
- `users`, `charts`, `predictions`, `matchings`, `reports`
- `subscriptions`, `invoices`, `usage_meters`
- `audit_logs`, `notifications`, `consents`

**Tenant Resolution Order:**
1. Subdomain (tenant.luck.example.com)
2. Custom domain (CNAME → tenant)
3. JWT `tenant_id` claim
4. Header `X-Tenant-ID` (internal API calls)

### 2. Authentication & Authorization

```
┌────────────────────────────────────────────────────────────┐
│                    AUTH FLOW                                 │
├────────────────────────────────────────────────────────────┤
│  1. User → POST /api/auth/login (email, password)          │
│  2. Server → Verify Argon2id hash                           │
│  3. Server → Create access_token (15 min, RS256)           │
│  4. Server → Create refresh_token (30 days, store hash)    │
│  5. Server → Set HttpOnly Secure cookies                   │
│  6. Client → Include cookie in subsequent requests         │
│  7. Middleware → Validate JWT, extract tenant_id, roles    │
│  8. RBAC → Check permissions per endpoint                  │
└────────────────────────────────────────────────────────────┘
```

**Token Structure:**
```json
{
  "sub": "user_id",
  "tenant_id": 123,
  "roles": ["user", "premium"],
  "permissions": ["charts:read", "charts:write", "predictions:read"],
  "type": "access",
  "exp": 1733452800,
  "iat": 1733451900,
  "jti": "unique-token-id"
}
```

**Refresh Token Rotation:**
- Stored as Argon2id hash in `refresh_tokens` table
- On use: invalidate old, issue new (rotation)
- Revoked on: logout, password change, security event
- Max 5 concurrent sessions per user

### 3. Role-Based Access Control (RBAC)

```
Role Hierarchy:
super_admin (platform)
    │
    ├── tenant_admin (per tenant)
    │       │
    │       ├── premium_user
    │       │       │
    │       │       ├── basic_user
    │       │       │
    │       │       └── trial_user
    │       │
    │       └── astrologer (marketplace)
    │
    └── support_agent (read-only)

Permissions (15+):
├── charts:read, charts:write, charts:delete
├── predictions:read, predictions:write
├── matchings:read, matchings:write
├── reports:read, reports:generate
├── billing:read, billing:manage
├── users:read, users:write, users:delete
├── tenants:read, tenants:write (super_admin only)
├── roles:manage (super_admin only)
└── system:settings (super_admin only)
```

### 4. Plan-Gated Features

| Feature | Free | Basic | Pro | Enterprise |
|---------|------|-------|-----|------------|
| Charts/month | 5 | 50 | 500 | Unlimited |
| Predictions/month | 2 | 20 | 200 | Unlimited |
| Chat messages/month | 10 | 100 | 1000 | Unlimited |
| API calls/month | 100 | 1000 | 10000 | Unlimited |
| Kundali matching | ❌ | ✅ | ✅ | ✅ |
| Yearly predictions | ❌ | ❌ | ✅ | ✅ |
| Transit timeline | ❌ | ❌ | ✅ | ✅ |
| PDF reports | ❌ | Watermarked | ✅ | White-label |
| API access | ❌ | ❌ | ✅ | ✅ |
| Webhooks | ❌ | ❌ | ✅ | ✅ |
| White-label | ❌ | ❌ | ❌ | ✅ |
| Custom domain | ❌ | ❌ | ❌ | ✅ |
| SLA | ❌ | ❌ | 99.9% | 99.99% |

---

## API Architecture

### REST Endpoints (FastAPI)

```
/api/v1/
├── /auth
│   ├── POST   /login
│   ├── POST   /register
│   ├── POST   /refresh
│   ├── POST   /logout
│   ├── POST   /forgot-password
│   ├── POST   /reset-password
│   └── GET    /me
├── /charts
│   ├── GET    /              (list with pagination)
│   ├── POST   /              (create)
│   ├── GET    /{id}          (detail)
│   ├── PUT    /{id}          (update)
│   ├── DELETE /{id}
│   ├── POST   /{id}/recalculate
│   └── GET    /{id}/dasha
├── /predictions
│   ├── GET    /
│   ├── POST   /
│   ├── GET    /{id}
│   └── GET    /{id}/transits
├── /matching
│   ├── POST   /              (create matching)
│   ├── GET    /{id}
│   └── GET    /{id}/report
├── /billing
│   ├── GET    /usage
│   ├── GET    /invoices
│   ├── GET    /invoices/{id}/pdf
│   ├── POST   /checkout      (Stripe session)
│   ├── POST   /portal        (Stripe billing portal)
│   └── POST   /webhook       (Stripe webhook)
├── /marketplace
│   ├── GET    /astrologers
│   ├── GET    /astrologers/{id}
│   ├── POST   /bookings
│   ├── GET    /bookings
│   └── PUT    /bookings/{id}
├── /chat
│   ├── GET    /sessions
│   ├── POST   /sessions
│   ├── GET    /sessions/{id}/messages
│   ├── POST   /sessions/{id}/messages (SSE)
│   └── POST   /book-astrologer
├── /reports
│   ├── POST   /generate
│   ├── GET    /{id}
│   ├── GET    /{id}/download
│   └── GET    /templates
├── /admin
│   ├── /tenants (CRUD)
│   ├── /users (CRUD)
│   ├── /roles (CRUD)
│   └── /settings
└── /webhooks
    ├── POST /stripe
    ├── POST /email
    └── POST /custom
```

### Real-time Chat (SSE streaming)

```
Endpoint: https://api.luck.example.com/api/v1/completions/stream
Auth: Bearer token (Authorization header)
Note: streaming is Server-Sent Events (SSE), not WebSocket.

Messages:
Client → Server:
  { "session_id": "...", "content": "What does Mars in 10th house mean?", "chart_id": 123 }

Server → Client (SSE stream):
  event: token
  data: "Mars in the 10th house indicates..."

  event: done
  data: { "message_id": "msg_456", "tokens_used": 150 }
```

### MCP (Model Context Protocol)

```
Endpoint: https://api.luck.example.com/mcp
Transport: HTTP + SSE

Tools:
- calculate_birth_chart
- get_current_transits
- get_dasha_periods
- detect_yogas
- analyze_compatibility
- generate_prediction
- get_astrologer_availability
- book_consultation
```

---

## Data Models

### Core Entities

```sql
-- Tenants (multi-tenancy root)
tenants (
    id, slug, name, domain, contact_email, plan, status,
    branding_json, settings_json, created_at, updated_at
)

-- Users (scoped to tenant)
users (
    id, tenant_id, email, password_hash, name, role_id,
    is_active, email_verified, last_login, created_at
)

-- Birth Charts
charts (
    id, tenant_id, user_id, name, birth_date, birth_time,
    birth_place, latitude, longitude, timezone, ayanamsa,
    house_system, chart_data_json, created_at, updated_at
)

-- Predictions
predictions (
    id, tenant_id, user_id, chart_id, prediction_type,
    time_range, focus_area, content_json, model_version,
    tokens_used, created_at
)

-- Matchings
matchings (
    id, tenant_id, user_id, chart1_id, chart2_data_json,
    ashtakoot_score, manglik_dosha, nadi_dosha, bhakoot_dosha,
    interpretation_json, created_at
)

-- Subscriptions (Stripe)
subscriptions (
    id, tenant_id, stripe_customer_id, stripe_subscription_id,
    plan, status, current_period_start, current_period_end,
    cancel_at_period_end, created_at, updated_at
)

-- Usage Meters
usage_meters (
    id, tenant_id, user_id, period_start, period_end,
    charts_used, predictions_used, chat_messages_used, api_calls_used
)

-- Audit Logs (immutable, hash-chained)
audit_logs (
    id, tenant_id, user_id, action, resource_type, resource_id,
    old_values_json, new_values_json, ip_address, user_agent,
    prev_hash, current_hash, created_at
)
```

---

## Astrology Engine

### Calculation Pipeline

```
Input (Birth Data)
       │
       ▼
┌──────────────────┐
│  Swiss Ephemeris │  ← Planetary positions (high precision)
└────────┬─────────┘
         │
         ▼
┌──────────────────┐
│  Ayanamsa Apply  │  ← Lahiri / Raman / KP
└────────┬─────────┘
         │
         ▼
┌──────────────────┐
│  House System    │  ← 18 systems (Placidus, Whole Sign, etc.)
└────────┬─────────┘
         │
         ▼
┌──────────────────┐
│  Chart Assembly  │  ← Planets, Houses, Aspects, Signs
└────────┬─────────┘
         │
    ┌────┴────┬────────────┬────────────┐
    ▼         ▼            ▼            ▼
Dashas   Transits     Yogas      Matching
(Vimshottari,  (Orb-based)  (30+ yogas)  (Ashtakoot,
 Yogini, Koota)                          Manglik, Nadi)
```

### Supported Calculations

| Category | Methods |
|----------|---------|
| Ayanamsa | Lahiri (Chitrapaksha), Raman, Krishnamurti (KP) |
| House Systems | 18 systems (Placidus, Whole Sign, Equal, Koch, Regiomontanus, Campanus, Porphyrius, Morinus, Topocentric, etc.) |
| Dasha Systems | Vimshottari (120 yr), Yogini (36 yr), Koota |
| Aspects | Conjunction, Sextile, Square, Trine, Opposition (configurable orbs) |
| Yogas | 30+ classical yogas (Raja, Dhana, Pancha Mahapurusha, Nabhasa, etc.) |
| Transits | Real-time + historical, applying/separating, aspect filtering |
| Matching | Ashtakoot (8 factors), Manglik, Nadi, Bhakoot, Gana, Yoni, Tara, Graha Maitri |

---

## Billing & Subscriptions (Stripe Integration)

### Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Frontend  │────▶│   Backend   │────▶│   Stripe    │
│  (Checkout) │     │  (Webhooks) │     │             │
└─────────────┘     └─────────────┘     └─────────────┘
                           │
                           ▼
                    ┌─────────────┐
                    │  Database   │
                    │ (Sync State)│
                    └─────────────┘
```

### Webhook Events Handled

| Event | Action |
|-------|--------|
| `checkout.session.completed` | Create subscription, grant access |
| `invoice.paid` | Record invoice, update usage limits |
| `invoice.payment_failed` | Trigger dunning, notify user |
| `customer.subscription.updated` | Plan change, quantity update |
| `customer.subscription.deleted` | Revoke access, schedule data purge |
| `charge.refunded` | Adjust usage, credit account |

### Dunning Management

```
Payment Failed
      │
      ▼
┌─────────────┐
│  Grace Period│  (3 days)
└──────┬──────┘
       │
       ▼
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  Retry 1    │────▶│  Retry 2    │────▶│  Retry 3    │
│  (Day 3)    │     │  (Day 5)    │     │  (Day 7)    │
└─────────────┘     └─────────────┘     └──────┬──────┘
                                                │
                                                ▼
                                         ┌─────────────┐
                                         │  Cancel Sub │
                                         │  Downgrade  │
                                         └─────────────┘
```

---

## Deployment Architecture

### Environments

| Environment | Purpose | URL | Auto-Deploy |
|-------------|---------|-----|-------------|
| Development | Local dev | http://localhost:3000 | N/A |
| Staging | Pre-prod testing | https://staging.luck.example.com | On merge to main |
| Production | Live users | https://luck.example.com | Manual approval |

### Production Deployment (Docker Compose)

```
Services (7):
├── nginx          (reverse proxy, TLS, rate limit, WAF)
├── certbot        (Let's Encrypt auto-renewal)
├── db             (PostgreSQL 16, primary)
├── redis          (Redis 7, cache + rate limiting)
├── backend        (FastAPI, 2+ replicas)
├── frontend       (Next.js, 2+ replicas)
├── migrate        (one-shot, runs before backend)
├── backup         (daily pg_dump to S3)
└── otel-collector (OpenTelemetry collector)
```

### Health Checks

| Service | Liveness | Readiness |
|---------|----------|-----------|
| nginx | `GET /health` | `GET /health` |
| backend | `GET /health/live` | `GET /health/ready` (DB + Redis) |
| frontend | `GET /api/health` | `GET /api/health` |
| db | `pg_isready` | `pg_isready` |
| redis | `redis-cli ping` | `redis-cli ping` |

### Scaling Strategy

| Component | Scaling | Trigger |
|-----------|---------|---------|
| Backend | Horizontal (HPA) | CPU > 70%, Memory > 80%, Request latency > 500ms |
| Frontend | Horizontal (HPA) | CPU > 70%, Request count > 1000/min |
| PostgreSQL | Vertical + Read Replicas | Connections > 80%, Query latency > 100ms |
| Redis | Cluster (6 nodes) | Memory > 80%, Latency > 10ms |

---

## Security Architecture

### Defense in Depth

```
Layer 1: Network
  ├── VPC / Private subnets
  ├── Security groups (least privilege)
  ├── WAF (AWS / Cloudflare / Nginx)

Layer 2: Transport
  ├── TLS 1.2/1.3 everywhere
  ├── mTLS (service-to-service, planned)
  ├── Certificate pinning (mobile)

Layer 3: Application
  ├── Input validation (Pydantic)
  ├── Output encoding (CSP, XSS protection)
  ├── Rate limiting (per-tenant, per-endpoint)
  ├── RBAC + RLS

Layer 4: Data
  ├── Encryption at rest (AES-256)
  ├── Encryption in transit (TLS)
  ├── PII field encryption
  ├── Key rotation

Layer 5: Operations
  ├── Audit logging (hash-chained)
  ├── SIEM integration
  ├── Incident response
  ├── Penetration testing
```

---

## Observability

### Metrics (Prometheus)

**HTTP Metrics:**
- `http_requests_total{method, endpoint, status}`
- `http_request_duration_seconds{method, endpoint}`
- `http_requests_in_progress{method, endpoint}`

**Business Metrics:**
- `charts_created_total{tenant, plan}`
- `predictions_generated_total{tenant, type}`
- `matchings_completed_total{tenant}`
- `chat_messages_total{tenant, type}`
- `subscriptions_active{plan}`
- `revenue_usd_total{plan}`

**System Metrics:**
- `db_connections_active`
- `redis_memory_used_bytes`
- `cache_hit_rate{tenant}`
- `celery_tasks_total{status}`

### Distributed Tracing (OpenTelemetry)

```
Trace Context Propagation:
Client → Nginx → Frontend → Backend → DB/Redis
         │         │          │
         ▼         ▼          ▼
      X-Request-ID passed through all layers
      Trace ID / Span ID in logs
```

### Alerting Rules

| Alert | Condition | Severity | Channel |
|-------|-----------|----------|---------|
| High Error Rate | `rate(http_requests_total{status=~"5.."}[5m]) > 0.05` | Critical | PagerDuty |
| High Latency | `histogram_quantile(0.95, http_request_duration_seconds) > 1` | Warning | Slack |
| DB Connections | `db_connections_active > 80` | Warning | Slack |
| Redis Memory | `redis_memory_used_bytes / redis_memory_max_bytes > 0.85` | Warning | Slack |
| Failed Logins | `rate(auth_failures_total[5m]) > 10` | Critical | PagerDuty |
| Certificate Expiry | `ssl_cert_expiry_days < 30` | Warning | Email |

---

## Disaster Recovery

### RPO / RTO Targets

| Scenario | RPO | RTO |
|----------|-----|-----|
| Single AZ failure | 0 (sync replication) | < 5 min |
| Region failure | < 1 hour (async replication) | < 1 hour |
| Data corruption | < 24 hours (daily backup) | < 4 hours |
| Ransomware | < 24 hours (immutable backup) | < 4 hours |

### Backup Strategy

```
Daily (2 AM UTC):
├── pg_dump --format=custom --compress=9
├── Encrypt (AES-256-GCM)
├── Upload to S3 (SSE-KMS)
├── Verify checksum
└── Retain 30 days (daily), 12 months (monthly), 7 years (yearly)

WAL Archiving:
├── archive_command = 'aws s3 cp %p s3://bucket/wal/%f'
├── Continuous backup
└── Point-in-time recovery to any second
```

### Restore Procedure

```bash
# 1. Stop application
docker compose stop backend frontend

# 2. Restore database
pg_restore --clean --if-exists --no-owner --dbname=luck latest.dump

# 3. Run migrations (if schema version differs)
docker compose run migrate

# 4. Start application
docker compose start backend frontend

# 5. Verify health checks
curl https://luck.example.com/health/ready
```

---

## Development Workflow

### Local Development

```bash
# 1. Start infrastructure
docker compose up -d db redis

# 2. Run migrations
cd backend && alembic upgrade head

# 3. Seed development data
cd backend && python -m core.seeder

# 4. Start backend
cd backend && uvicorn api.app:app --reload --port 8000

# 5. Start frontend
cd frontend && npm run dev
```

### Testing

```bash
# Backend tests
cd backend && pytest -v --cov

# Frontend tests
cd frontend && npm test

# E2E tests
cd frontend && npm run test:e2e

# Load tests
k6 run load-test.js --env BASE_URL=http://localhost:3000
```

### CI/CD Pipeline

```
Push to main
    │
    ▼
┌─────────────┐
│   Lint      │  (ruff, mypy, eslint, tsc)
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   Tests     │  (backend, frontend, migration)
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   Security  │  (bandit, safety, npm audit, trivy, trufflehog)
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   Build     │  (multi-arch Docker images → GHCR)
└──────┬──────┘
       │
       ▼
┌─────────────┐
│   Deploy    │  (Staging → Manual → Production)
└─────────────┘
```

---

## Future Architecture Considerations

### Planned Enhancements

1. **Kubernetes Migration**
   - Helm charts for all services
   - ArgoCD for GitOps
   - Istio for service mesh

2. **Event-Driven Architecture**
   - Kafka / Redis Streams for async processing
   - Event sourcing for audit trail
   - CQRS for read-heavy endpoints

3. **Global Distribution**
   - Multi-region PostgreSQL (Citus / Neon)
   - Edge caching (Cloudflare Workers)
   - Geo-routing for latency

4. **AI/ML Pipeline**
   - Fine-tuned models for predictions
   - Vector search (pgvector) for classical texts
   - Batch inference for report generation

5. **Advanced Multi-Tenancy**
   - Schema-per-tenant option (large enterprise)
   - Dedicated clusters (single-tenant)
   - Tenant-specific customizations

---

## Appendix: Key Configuration Files

| File | Purpose |
|------|---------|
| `docker-compose.yml` | Local development stack |
| `docker-compose.prod.yml` | Production stack |
| `nginx/conf.d/luck.conf` | Nginx production config |
| `otel-collector-config.yaml` | OpenTelemetry collector |
| `.github/workflows/ci.yml` | CI/CD pipeline |
| `backend/core/config.py` | Backend settings (Pydantic Settings) |
| `frontend/next.config.js` | Next.js configuration |
| `frontend/i18n.ts` | i18n locale configuration |