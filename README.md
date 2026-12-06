# Luck Platform

Multi-tenant Vedic astrology (Jyotish) SaaS platform. Compute birth charts, dashas, transits, and yogas — with full multi-tenant isolation, i18n, and PDF report generation.

## Architecture

```
backend/          FastAPI (Python 3.11+), async SQLAlchemy 2.0, PostgreSQL, Redis
├── api/          Application factory, routers, lifespan
├── core/         Config, database, middleware (tenant isolation)
└── alembic/      Database migrations

frontend/         Next.js 16 (App Router), React 19, Tailwind CSS 4, TypeScript
├── app/          Pages (App Router)
├── components/   UI components
└── lib/          API client (axios)
```

## Prerequisites

- **Python 3.11+**
- **Node.js 18+**
- **PostgreSQL 14+**
- **Redis 6+**
- **Swiss Ephemeris** (`sweph`) — installed separately; set `SWEPH_DIR` if not in default path

## Setup

### 1. Clone and configure

```bash
git clone <repo-url> && cd luck
cp backend/.env.example backend/.env   # edit values below
```

### 2. Backend

```bash
cd backend
pip install -r requirements.txt

# Run migrations (creates tables in luck_dev)
alembic upgrade head

# Start dev server (port 8000)
uvicorn backend.api.app:app --reload
```

Health check: `curl http://localhost:8000/health`

### 3. Frontend

```bash
cd frontend
npm install
npm run dev          # runs on port 3000
```

The Next.js dev server proxies `/api/*` to `http://localhost:8000/api/v1/*` automatically.

## Environment Variables

All backend settings use the `LUCK_` prefix (via `pydantic-settings`). Copy `backend/.env.example` and adjust:

| Variable | Default | Description |
|---|---|---|
| `LUCK_APP_NAME` | `Luck Platform` | Service name |
| `LUCK_APP_VERSION` | `0.0.0` | Semantic version |
| `LUCK_DEBUG` | `False` | Enable debug mode |
| `LUCK_APP_PORT` | `8000` | Backend port |
| `LUCK_APP_HOST` | `0.0.0.0` | Bind address |
| `LUCK_DATABASE_URL` | `postgresql+asyncpg://user:pass@localhost:5432/luck_dev` | Async PostgreSQL URL |
| `LUCK_POOL_SIZE` | `5` | Connection pool size |
| `LUCK_MAX_OVERFLOW` | `10` | Overflow connections |
| `LUCK_REDIS_URL` | `redis://localhost:6379/0` | Redis connection |
| `LUCK_CACHE_TTL` | `300` | Cache TTL in seconds |
| `LUCK_JWT_SECRET` | *(placeholder)* | **Change in production** (≥32 chars) |
| `LUCK_JWT_ALGORITHM` | `HS256` | JWT signing algorithm |
| `LUCK_JWT_EXPIRE_MINUTES` | `1440` | Token lifetime |
| `LUCK_API_PREFIX` | `/api/v1` | Route prefix |
| `LUCK_RATE_LIMIT_PER_MINUTE` | `60` | Per-client rate limit |
| `LUCK_CORS_ORIGINS_STR` | `http://localhost:3000` | Comma-separated CORS origins |
| `LUCK_SMTP_HOST` | `localhost` | Mail server host |
| `LUCK_SMTP_PORT` | `587` | Mail server port |
| `LUCK_SMTP_USER` | *(empty)* | SMTP username |
| `LUCK_SMTP_PASSWORD` | *(empty)* | SMTP password |
| `LUCK_FROM_EMAIL` | `noreply@luck.example.com` | Sender address |
| `LUCK_EPHEMERIS_PRECISION` | `0.01` | Swiss Ephemeris arc-seconds precision |
| `LUCK_DEFAULT_AYANAMSA` | `lahiri` | Default ayanamsa system |
| `LUCK_DEFAULT_HOUSE_SYSTEM` | `placidus` | Default house system |
| `LUCK_DEFAULT_TENANT_SLUG` | `default` | Fallback tenant |
| `LUCK_ENFORCE_TENANT_ISOLATION` | `True` | Strict row-level tenant checks |
| `LUCK_DEFAULT_LOCALE` | `en` | Default UI language |
| `LUCK_SUPPORTED_LOCALES_STR` | `en,sa,hi,te,ta,kn,ml` | Comma-separated locales |
| `LUCK_STRIPE_WEBHOOK_SECRET` | *(empty)* | Stripe webhook signing secret |
| `LUCK_LLM_API_URL` | *(empty)* | OpenAI-compatible LLM endpoint (e.g. llama.cpp/ollama/vLLM); empty = deterministic fallback |
| `LUCK_LLM_API_KEY` | *(empty)* | Bearer token for the LLM endpoint |
| `LUCK_LLM_MODEL` | *(empty)* | Model name sent to the endpoint; defaults to the requested model id |

**Frontend** env (add to `frontend/.env.local`):

| Variable | Default | Description |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000/api/v1` | Backend API base URL |
| `BACKEND_URL` | `http://localhost:8000` | Backend URL for server-side rewrites (next.config.js) |

## Key Features

- **Multi-tenant SaaS** — subdomain or URL-path based tenant isolation with row-level security
- **Vedic Astrology Engine** — birth chart (Rashi/Kundali), Vimshottari Dasha, transits, yoga detection via a validated Keplerian ephemeris solver (Swiss Ephemeris integration is on the roadmap)
- **Report Generation** — PDF export of charts and predictions
- **i18n** — English, Sanskrit, Hindi, Telugu, Tamil, Kannada, Malayalam
- **Payments** — Stripe integration (Razorpay planned)
- **AI chat** — SSE streaming chat over an OpenAI-compatible LLM endpoint (llama.cpp / ollama / vLLM) with deterministic fallback

## Development

```bash
# Run backend tests
cd backend && pytest

# Lint frontend
cd frontend && npm run lint

# Type-check + build frontend
cd frontend && npm run type-check && npm run build

# Frontend unit + perf tests
cd frontend && npm test
```

## Production deployment

```bash
# 1. Configure environment
cp .env.example .env          # set DOMAIN, POSTGRES_PASSWORD, LUCK_JWT_SECRET,
cp .env.test.example .env.test #    encryption keys, SMTP, Stripe, LLM endpoint
# 2. Issue the first TLS certificate (one-time)
docker compose -f docker-compose.prod.yml --profile bootstrap up -d nginx-bootstrap
docker compose -f docker-compose.prod.yml --profile bootstrap run --rm certbot-init
docker compose -f docker-compose.prod.yml --profile bootstrap stop nginx-bootstrap
# 3. Start the stack (backend image runs `alembic upgrade head` on start)
docker compose -f docker-compose.prod.yml up -d
```

## License

*See LICENSE file.*
