# Deploy Runbook — Luck Platform

## Overview

The deployment model is **Docker Compose on a single VM**, pushed via SSH from CI. Images are built by GitHub Actions, tagged and pushed to a container registry, then pulled on the target host by SSH commands.

## Environments

| Env | Host | CI trigger | Docker Compose file |
|-----|------|-----------|---------------------|
| staging | `<staging-host>` | push to `main` | `docker-compose.prod.yml` (+ staging overrides) |
| production | `<production-host>` | GitHub Release published | `docker-compose.prod.yml` |

## Required GitHub Secrets (organisation or repo)

Set these on `https://github.com/<owner>/luck/settings/secrets/actions`:

### Staging

| Secret | Purpose |
|--------|---------|
| `STAGING_SSH_USER` | SSH username on the staging VM |
| `STAGING_SSH_HOST` | Staging VM hostname / IP |
| `STAGING_SSH_KEY` | Private SSH key (ed25519, no passphrase) |
| `STAGING_REGISTRY` | Container registry (e.g. `ghcr.io/<org>`) |
| `STAGING_DOMAIN` | Serving domain (e.g. `staging.luck.example.com`) |

### Production

| Secret | Purpose |
|--------|---------|
| `PRODUCTION_SSH_USER` | SSH username on the prod VM |
| `PRODUCTION_SSH_HOST` | Production VM hostname / IP |
| `PRODUCTION_SSH_KEY` | Private SSH key (ed25519, no passphrase) |
| `PRODUCTION_REGISTRY` | Container registry |
| `PRODUCTION_DOMAIN` | Serving domain (e.g. `app.luck.example.com`) |

> **SSH key security:** Add the public key to `~/.ssh/authorized_keys` on the target VM.
> Restrict IPs in `~/.ssh/sshd_config` (`AllowUsers` + `Match Address`) to GitHub's runner CIDR range
> (`meta.github.com` → `api.github.com/meta`).

## VM Bootstrap (out-of-order first deploy)

Perform these steps **manually** on a fresh VM before CI can deploy.

```bash
# 1. Install Docker and Compose plugin
sudo apt update && sudo apt install -y docker.io docker-compose-plugin

# 2. Create app directory
sudo mkdir -p /opt/luck/{data/{postgres,backups},certs,env}

# 3. Create the env file (copy from .env.example, fill all values)
sudo nano /opt/luck/env/luck.env

# 4. Clone the repository (once, for the compose files and scripts)
git clone https://github.com/<owner>/luck.git /opt/luck/repo

# 5. Set up SSL with certbot (Nginx template expects certs at these paths)
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

### Required env vars (in `luck.env`)

```bash
# Database
LUCK_DATABASE_URL=postgresql+asyncpg://user:pass@postgres:5432/luck_prod
LUCK_REDIS_URL=redis://redis:6379/0

# Security (generate both with: openssl rand -base64 64)
LUCK_JWT_SECRET=<64+ char base64>

# CORS — the production domain
LUCK_CORS_ORIGINS_STR=https://app.luck.example.com

# LLM
LUCK_LLM_API_URL=http://localhost:11434/v1
LUCK_LLM_API_KEY=
LUCK_LLM_MODEL=solar-pro

# Stripe (billing uses server-redirect only; no publishable key needed)
LUCK_STRIPE_SECRET_KEY=sk_live_...
LUCK_STRIPE_WEBHOOK_SECRET=whsec_...

# Sentry
LUCK_SENTRY_DSN=https://...

# Backup (S3-compatible)
LUCK_AWS_ACCESS_KEY_ID=...
LUCK_AWS_SECRET_ACCESS_KEY=...
LUCK_AWS_S3_BUCKET=luck-backups
LUCK_AWS_S3_KMS_KEY_ID=...
LUCK_BACKUP_RETENTION_DAYS=30
```

## First manual deploy

```bash
cd /opt/luck/repo
docker compose -f docker-compose.prod.yml --env-file /opt/luck/env/luck.env pull
docker compose -f docker-compose.prod.yml --env-file /opt/luck/env/luck.env up -d

# Check health
curl -f http://localhost:8000/health/ready
curl -f http://localhost:3000/health
```

## CI deploy flow

1. **`build` job** — triggered on push to `main` (staging) or on release (production).
2. **`deploy-staging`** / **`deploy-production`** — SSH into the target VM, runs:
   ```bash
   cd /opt/luck/repo
   git pull
   docker compose -f docker-compose.prod.yml --env-file /opt/luck/env/luck.env pull
   docker compose -f docker-compose.prod.yml --env-file /opt/luck/env/luck.env up -d --health-cmd --health-interval=30s
   # Rollback on health failure:
   docker compose -f docker-compose.prod.yml --env-file /opt/luck/env/luck.env ps --services --filter "status=unhealthy" | xargs -r docker compose logs --tail 50
   ```

### Rollback procedure

If the deploy is unhealthy:

```bash
# Rollback the backend to the previous tag
docker compose -f docker-compose.prod.yml --env-file /opt/luck/env/luck.env pull luck-backend:<previous-sha>
docker compose -f docker-compose.prod.yml --env-file /opt/luck/env/luck.env up -d luck-backend
```

For a full rollback see `docs/runbooks/deployment-rollback.md`.

## Monitoring

| Service | Where | URL (internal) |
|---------|-------|---------------|
| **Grafana** | VPS port 3001 | `http://<host>:3001` (or via reverse proxy) |
| **Prometheus** | VPS port 9090 | `http://<host>:9090` |
| **Prometheus Alertmanager** | Not yet deployed | — |
| **Sentry** | `LUCK_SENTRY_DSN` | Cloud dashboard |
| **Backup service** | Sidecar container | S3 bucket |

> **Log aggregation:** not yet set up. For now: `docker compose logs -f --tail 100`.

## Known production gaps

While the platform passes its test suite, the following are **not yet production-hardened** and should be addressed before launch:

1. **Row-Level Security** — only 13 of 34 multi-tenant tables have RLS enabled. A migration (010) is ready.
2. **Dunning emails** — failed-payment notifications are stubbed in `billing/dunning.py`.
3. **Push notifications** — FCM/APNs are stubbed (push service returns a dummy client).
4. **Stripe disputes** — dispute evidence upload is not implemented.
5. **Alerting rules** — Prometheus `rule_files` is empty; Alertmanager has no targets.
6. **Log aggregation** — no Loki/ELK/CloudWatch deployed; OTel exports traces and metrics only.
7. **MCP server** — the astrologer marketplace MCP server is runnable (`apps/astrologer_marketplace/mcp_server.py`) but not yet exposed behind a service endpoint.
8. **2FA** — the settings page has a stub UI but no backend.
9. **AI chart context** — live chart data is not injected into the LLM system prompt (flagged in code).
10. **Exchange rates** — hardcoded fallback used when no live rates are fetched.