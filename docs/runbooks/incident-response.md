# Incident Response Runbook — Luck Platform

## Overview

This runbook provides standardized procedures for responding to production incidents affecting the Luck Vedic Astrology SaaS platform.

**Severity Levels:**
- **SEV-1 (Critical)**: Complete service outage, data loss, security breach
- **SEV-2 (Major)**: Partial outage, degraded performance affecting >50% users
- **SEV-3 (Minor)**: Degraded performance affecting <50% users, non-critical feature broken
- **SEV-4 (Low)**: Cosmetic issues, minor bugs, documentation updates

---

## Incident Response Process

### 1. Detection & Alerting
- Alerts fire via Prometheus Alertmanager → PagerDuty/Slack
- On-call engineer receives notification
- Auto-assign to primary on-call, escalate to secondary after 15 min

### 2. Triage (First 5 minutes)
```
1. Acknowledge alert in PagerDuty
2. Check Grafana dashboards: Luck Platform - Overview
3. Determine severity level
4. If SEV-1/SEV-2: Start incident channel (#incident-YYYYMMDD-XXX)
5. Assign roles: Incident Commander, Communications Lead, Technical Lead
```

### 3. Investigation (First 15 minutes)
```
1. Check service health endpoints: /health, /health/ready
2. Review recent deployments: `git log --oneline -20`
3. Check CI/CD pipeline status
4. Query logs: `docker compose logs -f backend | tail -100`
5. Check metrics: Request rate, latency, error rate, resource usage
```

### 4. Mitigation
- Apply immediate fix/workaround
- Rollback if recent deployment caused issue
- Scale resources if capacity issue
- Enable circuit breakers/maintenance mode if needed

### 5. Resolution
- Implement permanent fix
- Deploy fix through CI/CD
- Verify fix in staging then production
- Monitor for 30 minutes post-fix

### 6. Post-Incident
- Write postmortem within 48 hours
- Include: timeline, root cause, impact, action items
- Schedule follow-up meeting for SEV-1/SEV-2
- Update runbooks based on learnings

---

## Common Incident Scenarios

### Scenario 1: Backend API Down (SEV-1)

**Symptoms:**
- `/health` returns 5xx or times out
- Alert: `up{job="luck-backend"} == 0`
- Users cannot access any API functionality

**Investigation:**
```bash
# Check container status
docker compose ps backend

# Check logs
docker compose logs backend --tail=200

# Check database connectivity
docker compose exec backend python -c "
import asyncpg
import asyncio
async def test():
    conn = await asyncpg.connect('postgresql://postgres:password@db:5432/luck')
    print(await conn.fetchval('SELECT 1'))
    await conn.close()
asyncio.run(test())
"

# Check Redis connectivity
docker compose exec backend redis-cli -h redis ping
```

**Common Causes & Fixes:**
| Cause | Fix |
|-------|-----|
| Database connection pool exhausted | Restart backend: `docker compose restart backend` |
| Database down | Check `docker compose ps db`, restart if needed |
| Redis down | Check `docker compose ps redis`, restart if needed |
| OOM kill | Check memory limits, increase if needed |
| Migration failed | Check alembic status, run migration manually |
| Config error | Verify environment variables, restart |

**Rollback Procedure:**
```bash
# If recent deploy caused issue
git log --oneline -5
git revert <bad-commit>
# Or deploy previous image tag
docker compose pull backend:previous-tag
docker compose up -d backend
```

---

### Scenario 2: High Error Rate / 5xx Spike (SEV-2)

**Symptoms:**
- Alert: `rate(http_requests_total{status=~"5.."}[5m]) > 0.05`
- Error rate > 5% for 5 minutes

**Investigation:**
```bash
# Check error breakdown by endpoint
curl -s http://localhost:9090/api/v1/query?query=sum\(rate\(http_requests_total\{job=\"luck-backend\",status=~\"5..\"\}\[5m\]\)\)+by+\(handler\)

# Check logs for specific errors
docker compose logs backend --tail=500 | grep -i error

# Check database errors
docker compose logs db --tail=200 | grep -i error
```

**Common Causes & Fixes:**
| Cause | Fix |
|-------|-----|
| Database deadlock | Check pg_stat_activity, kill blocking queries |
| Redis connection failure | Restart Redis, check network |
| External API timeout (Stripe, LLM) | Enable circuit breaker, check provider status |
| Memory leak | Restart backend, investigate heap |
| Bad deployment | Rollback to previous version |

---

### Scenario 3: High Latency / Slow Response (SEV-2/SEV-3)

**Symptoms:**
- Alert: `histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m])) > 2`
- p95 latency > 2 seconds

**Investigation:**
```bash
# Check latency by endpoint
curl -s "http://localhost:9090/api/v1/query?query=histogram_quantile(0.95,sum(rate(http_request_duration_seconds_bucket{job=\"luck-backend\"}[5m])) by (le, handler))"

# Check database slow queries
docker compose exec db psql -U postgres -c "
SELECT query, calls, mean_exec_time, total_exec_time
FROM pg_stat_statements
WHERE dbid = (SELECT oid FROM pg_database WHERE datname = 'luck')
ORDER BY mean_exec_time DESC LIMIT 20;
"

# Check resource usage
docker stats --no-stream
```

**Common Causes & Fixes:**
| Cause | Fix |
|-------|-----|
| Slow database query | Add index, optimize query, increase work_mem |
| Connection pool exhaustion | Increase pool size, fix connection leaks |
| Redis slow | Check Redis memory, enable LFU eviction |
| CPU throttling | Increase CPU limits, optimize code |
| Cold start | Pre-warm caches, increase min instances |

---

### Scenario 4: Database Issues (SEV-1/SEV-2)

**Symptoms:**
- Connection errors, query timeouts
- Alert: `up{job="postgres"} == 0` or `pg_up == 0`

**Investigation:**
```bash
# Check PostgreSQL status
docker compose exec db pg_isready -U postgres

# Check connections
docker compose exec db psql -U postgres -c "
SELECT count(*), state FROM pg_stat_activity GROUP BY state;
"

# Check locks
docker compose exec db psql -U postgres -c "
SELECT pid, query, state, wait_event_type, wait_event
FROM pg_stat_activity
WHERE state != 'idle' AND pid != pg_backend_pid();
"

# Check disk space
df -h /var/lib/postgresql/data
```

**Common Causes & Fixes:**
| Cause | Fix |
|-------|-----|
| Too many connections | Increase max_connections, use PgBouncer |
| Long-running queries | Kill with `pg_cancel_backend(pid)` |
| Disk full | Clean up logs, increase volume, archive WAL |
| Corruption | Restore from backup, run `pg_dump`/`pg_restore` |
| Replication lag | Check replica status, promote if needed |

---

### Scenario 5: Redis Issues (SEV-2/SEV-3)

**Symptoms:**
- Cache misses spike, rate limiting fails
- Alert: `up{job="redis"} == 0`

**Investigation:**
```bash
# Check Redis status
docker compose exec redis redis-cli ping

# Check memory
docker compose exec redis redis-cli info memory

# Check connected clients
docker compose exec redis redis-cli client list

# Check slowlog
docker compose exec redis redis-cli slowlog get 10
```

**Common Causes & Fixes:**
| Cause | Fix |
|-------|-----|
| Memory OOM | Increase maxmemory, adjust eviction policy |
| Too many connections | Increase maxclients, fix connection leaks |
| Persistence blocking | Adjust save config, use AOF only |
| Network partition | Check network, restart if needed |

---

### Scenario 6: SSL/TLS Certificate Expiry (SEV-2)

**Symptoms:**
- Browser warnings, curl fails with cert error
- Certbot renewal failed alerts

**Investigation:**
```bash
# Check certificate expiry
openssl s_client -connect luck.example.com:443 -servername luck.example.com </dev/null 2>/dev/null | openssl x509 -noout -dates

# Check certbot status
docker compose logs certbot --tail=50

# Check nginx config
docker compose exec nginx nginx -t
```

**Fix:**
```bash
# Force renewal
docker compose run --rm certbot-init

# Or manual renewal
docker compose run --rm certbot certonly --webroot -w /var/www/certbot -d luck.example.com

# Reload nginx
docker compose exec nginx nginx -s reload
```

---

### Scenario 7: Stripe Webhook Failures (SEV-2)

**Symptoms:**
- Stripe dashboard shows webhook failures
- Billing events not processed (subscriptions, payments)

**Investigation:**
```bash
# Check webhook endpoint
curl -X POST https://luck.example.com/api/v1/webhooks/stripe \
  -H "Content-Type: application/json" \
  -d '{"type":"test"}'

# Check backend logs for webhook errors
docker compose logs backend | grep -i stripe

# Check Stripe dashboard for failed deliveries
```

**Fix:**
```bash
# Verify webhook secret
echo $STRIPE_WEBHOOK_SECRET

# Re-register webhook in Stripe dashboard
# Ensure endpoint URL is correct: https://luck.example.com/api/v1/webhooks/stripe
```

---

### Scenario 8: AI Chat / LLM Service Down (SEV-3)

**Symptoms:**
- Chat returns fallback responses
- Alert: `rate(ai_chat_errors_total[5m]) > 0.1`

**Investigation:**
```bash
# Check LLM endpoint
curl -X POST $LUCK_LLM_API_URL/chat/completions \
  -H "Authorization: Bearer $LUCK_LLM_API_KEY" \
  -d '{"model":"test","messages":[{"role":"user","content":"hi"}]}'

# Check backend logs
docker compose logs backend | grep -i "llm\|chat\|openai"
```

**Fix:**
- Verify LLM_API_URL and LLM_API_KEY
- Check provider status (OpenAI, Ollama, etc.)
- Fallback to deterministic responses (already implemented)

---

### Scenario 9: Backup Failure (SEV-3)

**Symptoms:**
- Backup job logs show errors
- No recent backup in S3

**Investigation:**
```bash
# Check backup container logs
docker compose logs backup --tail=100

# Check S3 connectivity
aws s3 ls s3://$BACKUP_S3_BUCKET/backups/ --region $AWS_DEFAULT_REGION

# Check disk space
df -h /backup
```

**Fix:**
```bash
# Manual backup
docker compose exec db pg_dump -U postgres luck | gzip > /backup/manual_$(date +%F_%H-%M-%S).sql.gz
aws s3 cp /backup/manual_*.sql.gz s3://$BACKUP_S3_BUCKET/backups/ --sse aws:kms

# Fix backup container and restart
docker compose restart backup
```

---

### Scenario 10: Security Incident (SEV-1)

**Symptoms:**
- Unauthorized access alerts
- Suspicious login patterns
- Data exfiltration alerts

**Immediate Actions:**
```
1. Isolate affected systems
2. Revoke compromised credentials
3. Enable WAF blocking rules
4. Preserve logs for forensics
5. Notify security team and management
6. Follow GDPR breach notification if PII involved
```

**Investigation:**
```bash
# Check auth logs
docker compose logs backend | grep -i "auth\|login\|token"

# Check audit logs
docker compose exec db psql -U postgres -c "
SELECT * FROM audit_log ORDER BY created_at DESC LIMIT 50;
"

# Check for unusual queries
docker compose exec db psql -U postgres -c "
SELECT query, calls FROM pg_stat_statements
WHERE query LIKE '%union%' OR query LIKE '%drop%' OR query LIKE '%insert%'
ORDER BY calls DESC LIMIT 20;
"
```

---

## Contact Escalation

| Role | Contact | When |
|------|---------|------|
| Primary On-Call | PagerDuty rotation | All incidents |
| Secondary On-Call | PagerDuty rotation | No ack in 15 min |
| Engineering Lead | Slack @eng-lead | SEV-1/SEV-2 |
| CTO | Phone/Slack | SEV-1 |
| Security Team | security@luck.example.com | Security incidents |
| Legal/Compliance | legal@luck.example.com | Data breach, GDPR |

---

## Useful Commands Reference

```bash
# Full stack status
docker compose ps

# View all logs
docker compose logs -f --tail=100

# Restart specific service
docker compose restart <service>

# Scale backend
docker compose up -d --scale backend=3 backend

# Database backup
docker compose exec db pg_dump -U postgres luck > backup.sql

# Database restore
docker compose exec -T db psql -U postgres luck < backup.sql

# Run migration manually
docker compose run --rm migrate alembic upgrade head

# Check alembic status
docker compose run --rm migrate alembic current

# Flush Redis cache
docker compose exec redis redis-cli FLUSHALL

# View Prometheus targets
curl http://localhost:9090/api/v1/targets

# Silence alert
curl -X POST http://localhost:9093/api/v1/silences -d '{"matchers":[{"name":"alertname","value":"HighErrorRate","isRegex":false}],"startsAt":"2024-01-01T00:00:00Z","endsAt":"2024-01-01T01:00:00Z","createdBy":"oncall"}'
```

---

## Postmortem Template

```markdown
# Incident Postmortem: [INC-YYYYMMDD-XXX]

**Date:** YYYY-MM-DD
**Duration:** X hours Y minutes
**Severity:** SEV-X
**Status:** Resolved / Mitigated

## Summary
[2-3 sentences describing what happened]

## Timeline
- HH:MM - Alert fired
- HH:MM - On-call acknowledged
- HH:MM - Root cause identified
- HH:MM - Mitigation applied
- HH:MM - Fix deployed
- HH:MM - Incident closed

## Root Cause
[Technical explanation of what went wrong]

## Impact
- Users affected: X%
- Features affected: [list]
- Revenue impact: $X
- Data loss: Yes/No

## Action Items
- [ ] Item 1 (Owner, Due Date)
- [ ] Item 2 (Owner, Due Date)

## Lessons Learned
[What we learned and how to prevent recurrence]
```

---

*Last Updated: 2026-12-06*
*Version: 1.0*
*Owner: Platform Engineering*