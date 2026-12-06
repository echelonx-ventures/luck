# Service Degradation Runbook — Luck Platform

## Overview

Procedures for handling partial service degradation where the system is up but performing poorly or with reduced functionality.

**Severity:** SEV-2 (Major) or SEV-3 (Minor)
**Target Resolution:** 1 hour for SEV-2, 4 hours for SEV-3

---

## Degradation Types

| Type | Symptoms | Typical Cause |
|------|----------|---------------|
| High Latency | p95 > 2s, timeouts | DB load, slow queries, CPU saturation |
| High Error Rate | 5xx > 1% | Downstream failure, config bug, resource exhaustion |
| Partial Outage | Specific feature broken | Microservice down, queue backup, cache miss storm |
| Capacity Exhaustion | OOM kills, throttling | Memory leak, traffic spike, insufficient limits |
| Dependency Failure | Stripe, LLM, Email down | Third-party outage |

---

## Triage Checklist

```bash
# 1. Check overall health
curl -f http://localhost:8000/health/ready

# 2. Check Grafana Overview dashboard
# - Request rate, latency, error rate, resource usage

# 3. Identify affected component
# Backend? Frontend? Database? Redis? External API?

# 4. Check recent changes
git log --oneline -20 --since="2 hours ago"
gh run list --workflow=ci.yml --limit=5

# 5. Determine if rollback needed (see deployment-rollback.md)
```

---

## Scenario: High Latency (Backend)

### Symptoms
- p95 latency > 2 seconds
- Requests timing out at load balancer
- Users report slow page loads

### Investigation
```bash
# 1. Latency by endpoint
curl -s "http://localhost:9090/api/v1/query?query=histogram_quantile(0.95,sum(rate(http_request_duration_seconds_bucket{job=\"luck-backend\"}[5m])) by (le, handler))"

# 2. Database slow queries
docker compose exec db psql -U postgres -c "
SELECT query, calls, mean_exec_time, total_exec_time, rows
FROM pg_stat_statements
WHERE dbid = (SELECT oid FROM pg_database WHERE datname = 'luck')
ORDER BY mean_exec_time DESC LIMIT 20;
"

# 3. Connection pool status
docker compose exec db psql -U postgres -c "
SELECT count(*), state FROM pg_stat_activity GROUP BY state;
"

# 4. Resource usage
docker stats --no-stream backend db redis

# 5. Check for lock contention
docker compose exec db psql -U postgres -c "
SELECT pid, query, state, wait_event_type, wait_event
FROM pg_stat_activity
WHERE wait_event_type IS NOT NULL;
"
```

### Mitigation
| Cause | Action |
|-------|--------|
| Slow query | Add index, increase `work_mem`, optimize query |
| Pool exhaustion | Increase `LUCK_POOL_SIZE`, fix connection leaks |
| CPU throttling | Increase CPU limits, scale horizontally |
| Cold cache | Pre-warm ephemeris cache |
| Lock contention | Kill blocking queries, check for long transactions |

### Commands
```bash
# Kill blocking query
docker compose exec db psql -U postgres -c "SELECT pg_cancel_backend(<pid>);"

# Increase pool size (requires restart)
# Edit .env: LUCK_POOL_SIZE=20
docker compose up -d --force-recreate backend

# Scale backend horizontally
docker compose up -d --scale backend=3 --no-deps backend

# Clear Redis cache (if stale data causing issues)
docker compose exec redis redis-cli FLUSHALL
```

---

## Scenario: High Error Rate (5xx Spike)

### Symptoms
- Error rate > 1% for 5 minutes
- Alert: `rate(http_requests_total{status=~"5.."}[5m]) > 0.01`

### Investigation
```bash
# 1. Error breakdown by endpoint
curl -s "http://localhost:9090/api/v1/query?query=sum(rate(http_requests_total{job=\"luck-backend\",status=~\"5..\"}[5m])) by (handler, status)"

# 2. Check backend logs
docker compose logs backend --tail=200 | grep -i "error\|exception\|traceback"

# 3. Check specific error types
docker compose logs backend | grep -i "sqlalchemy\|redis\|stripe\|llm" | tail -20
```

### Mitigation
| Error Type | Action |
|------------|--------|
| Database connection | Check pool, restart backend, check DB health |
| Redis connection | Restart Redis, check network |
| Stripe API | Enable circuit breaker, check Stripe status |
| LLM API | Fallback to deterministic responses |
| Migration error | Rollback migration, fix and re-apply |
| OOM | Restart backend, increase memory limit |

---

## Scenario: Feature-Specific Degradation

### Astrology Calculations Slow/Failing
```bash
# Check calculation metrics
curl -s "http://localhost:9090/api/v1/query?query=rate(astrology_calculation_errors_total[5m])"
curl -s "http://localhost:9090/api/v1/query?query=histogram_quantile(0.95,rate(astrology_calculation_duration_seconds_bucket[5m]))"

# Check ephemeris cache
curl -s "http://localhost:9090/api/v1/query?query=rate(ephemeris_cache_hits_total[5m]) / (rate(ephemeris_cache_hits_total[5m]) + rate(ephemeris_cache_misses_total[5m]))"

# Mitigation: Restart backend to clear any stuck calculations
docker compose restart backend
```

### Billing Webhooks Failing
```bash
# Check Stripe webhook status
curl -s "http://localhost:9090/api/v1/query?query=rate(billing_webhook_errors_total[5m])"

# Check Stripe dashboard for delivery attempts
# Replay failed webhooks from Stripe dashboard
```

### AI Chat Fallback Mode
```bash
# Check LLM health
curl -s "http://localhost:9090/api/v1/query?query=rate(ai_chat_errors_total[5m])"

# Verify LLM endpoint
curl -X POST $LUCK_LLM_API_URL/models -H "Authorization: Bearer $LUCK_LLM_API_KEY"

# Mitigation: System already falls back to deterministic responses
# Just monitor and wait for LLM provider recovery
```

---

## Scenario: Resource Exhaustion

### Memory (OOM Kills)
```bash
# Check for OOM
dmesg | grep -i "out of memory\|oom_kill"
docker compose logs backend | grep -i "memory\|oom"

# Mitigation
# 1. Restart backend
docker compose restart backend

# 2. Increase memory limit
# Edit docker-compose.prod.yml: memory: 2G
docker compose up -d backend

# 3. Check for memory leak
# Profile with: python -m memory_profiler
```

### CPU Throttling
```bash
# Check CPU usage
docker stats --no-stream backend
curl -s "http://localhost:9090/api/v1/query?query=rate(process_cpu_seconds_total{job=\"luck-backend\"}[5m])"

# Mitigation
# 1. Increase CPU limit
# 2. Scale horizontally
docker compose up -d --scale backend=3 --no-deps backend
```

### Disk Space
```bash
# Check disk
df -h
docker system df

# Mitigation
# 1. Clean docker
docker system prune -f

# 2. Clean logs
docker compose exec backend find /var/log -name "*.log" -mtime +7 -delete

# 3. Increase volume size (cloud provider)
```

---

## Scenario: External Dependency Failure

### Stripe Down
- Enable graceful degradation (show cached plans, queue webhooks)
- Monitor https://status.stripe.com
- Alert on-call for manual intervention if prolonged

### LLM Provider Down
- System automatically falls back to deterministic responses
- Monitor provider status page
- No immediate action needed unless prolonged

### Email Provider Down
- Queue emails in DB (already implemented)
- Retry via background job when provider recovers
- Check SendGrid/SES status page

---

## Capacity Planning Triggers

| Metric | Warning Threshold | Action Threshold |
|--------|-------------------|------------------|
| CPU Usage | 60% | 80% |
| Memory Usage | 70% | 85% |
| Disk Usage | 70% | 85% |
| DB Connections | 70% of max | 85% of max |
| Redis Memory | 70% | 85% |
| Request Latency p95 | 1s | 2s |
| Error Rate | 0.1% | 1% |

---

## Escalation

| Time | Action |
|------|--------|
| 0 min | On-call investigates |
| 15 min | No progress → Escalate to Engineering Lead |
| 30 min | SEV-2 → Page secondary on-call |
| 1 hour | SEV-1 criteria met → Full incident response |
| 2 hours | Management notification |

---

## Useful Commands

```bash
# Quick health snapshot
./scripts/health-snapshot.sh

# View all service logs
docker compose logs -f --tail=50

# Restart all services (nuclear option)
docker compose restart

# Check Prometheus targets
curl -s http://localhost:9090/api/v1/targets | jq '.data.activeTargets[] | {job: .labels.job, health: .health}'

# Force cache refresh
docker compose exec redis redis-cli FLUSHALL
docker compose restart backend
```

---

*Last Updated: 2026-12-06*
*Version: 1.0*
*Owner: Platform Engineering*