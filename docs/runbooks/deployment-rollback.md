# Deployment Rollback Runbook — Luck Platform

## Overview

Procedures for rolling back deployments when a new release causes issues.

**Rollback Target:** Previous stable version
**Rollback Time:** < 10 minutes

---

## Rollback Triggers

- SEV-1/SEV-2 incident within 30 minutes of deployment
- Error rate > 5% post-deployment
- Latency p95 > 2x baseline
- Critical feature broken
- Smoke tests fail post-deploy

---

## Pre-Rollback Checks

```bash
# 1. Confirm current version
docker compose ps
docker compose images

# 2. Check recent deployments
git log --oneline -10

# 3. Verify issue is deployment-related (not infrastructure)
# Check: DB, Redis, Network, DNS all healthy

# 4. Identify last known good version
git tag -l "v*" | sort -V | tail -5
```

---

## Rollback Procedures

### Option 1: Docker Image Rollback (Fastest - Recommended)

**Use when:** Previous image tag available in registry

```bash
# 1. List available tags
curl -s https://ghcr.io/v2/echelonx-ventures/luck-backend/tags/list | jq .tags[]

# 2. Pull previous stable tag
PREV_TAG="sha-abc1234"  # or "v1.2.3"
docker pull ghcr.io/echelonx-ventures/luck-backend:$PREV_TAG
docker pull ghcr.io/echelonx-ventures/luck-frontend:$PREV_TAG

# 3. Update docker-compose to use specific tag
# Edit docker-compose.prod.yml or use env var
export BACKEND_IMAGE=ghcr.io/echelonx-ventures/luck-backend:$PREV_TAG
export FRONTEND_IMAGE=ghcr.io/echelonx-ventures/luck-frontend:$PREV_TAG

# 4. Deploy
docker compose up -d --no-deps backend frontend

# 5. Run migrations (if needed - usually not for rollback)
# docker compose run --rm migrate alembic downgrade -1  # ONLY if migration was the issue

# 6. Verify
curl -f http://localhost:8000/health/ready
curl -f http://localhost:3000/health
```

### Option 2: Git Revert + Rebuild (If no image tags)

**Use when:** Need to revert code changes and rebuild

```bash
# 1. Identify bad commit
git log --oneline -10

# 2. Revert commit(s)
git revert <bad-commit-hash>
# Or revert merge commit
git revert -m 1 <merge-commit-hash>

# 3. Push revert
git push origin main

# 4. CI/CD will build and deploy automatically
# Monitor: https://github.com/echelonx-ventures/luck/actions

# 5. Or manual build if CI slow
docker compose build backend frontend
docker compose up -d backend frontend
```

### Option 3: Kubernetes-style Blue/Green (Future)

**When implemented:** Zero-downtime rollback

```bash
# Switch traffic back to blue environment
kubectl patch service luck-backend -p '{"spec":{"selector":{"version":"blue"}}}'
```

---

## Database Migration Rollback

**⚠️ ONLY run if migration caused the issue**

```bash
# 1. Check current migration state
docker compose run --rm migrate alembic current

# 2. Check migration history
docker compose run --rm migrate alembic history --verbose

# 3. Rollback one migration
docker compose run --rm migrate alembic downgrade -1

# 4. Verify schema
docker compose run --rm migrate alembic current

# 5. If multiple bad migrations, rollback to specific revision
docker compose run --rm migrate alembic downgrade <revision-id>
```

**Data Migration Rollback (if data was transformed):**
```bash
# Restore from pre-migration backup (if available)
# OR run custom rollback script
docker compose run --rm migrate python -m scripts.rollback_migration_010
```

---

## Post-Rollback Verification

```bash
# 1. Health checks
curl -f http://localhost:8000/health
curl -f http://localhost:8000/health/ready
curl -f http://localhost:3000/health

# 2. Critical user journeys (run E2E tests)
cd frontend && npm run test:e2e

# 3. Check error rates (should drop to baseline)
# Grafana: Luck Platform - Overview > Error Rate

# 4. Check key metrics
# - Request rate normal
# - Latency p95 < 500ms
# - Active users recovering

# 5. Notify team
# Slack: "Rolled back to v1.2.3 due to [reason]. Monitoring for 30 min."
```

---

## Rollback Decision Matrix

| Scenario | Action |
|----------|--------|
| Backend crash on startup | Image rollback (Option 1) |
| High error rate post-deploy | Image rollback (Option 1) |
| Migration failure | Migration rollback + image rollback |
| Frontend JS errors | Frontend image rollback only |
| Performance regression | Image rollback (Option 1) |
| Security vulnerability in new code | Image rollback + emergency patch |
| Data corruption from migration | DB recovery + migration rollback |

---

## Rollback Communication Template

```
🔴 ROLLBACK INITIATED
Service: Luck Platform
Previous Version: v1.2.3 (sha-abc1234)
Current Version: v1.2.4 (sha-def5678) - ROLLED BACK
Reason: [High error rate / Migration failure / Performance regression]
Time: 2024-01-15 14:30 UTC
Initiated by: @oncall-engineer
Status: In progress / Complete
ETA to stable: 10 minutes
```

---

## Prevention Checklist (Post-Incident)

- [ ] Add integration test for failed scenario
- [ ] Improve staging environment parity
- [ ] Add canary deployment step
- [ ] Improve health check coverage
- [ ] Add deployment gate (manual approval for prod)
- [ ] Update runbook with new learnings

---

## Useful Commands

```bash
# Quick status
watch -n 2 'docker compose ps && echo "---" && curl -s http://localhost:8000/health | jq'

# View deployment history
gh run list --workflow=ci.yml --limit=20

# Force rebuild without cache
docker compose build --no-cache backend frontend

# Check image digests
docker images --digests | grep luck
```

---

*Last Updated: 2026-12-06*
*Version: 1.0*
*Owner: Platform Engineering*