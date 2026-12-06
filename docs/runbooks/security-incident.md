# Security Incident Response Runbook — Luck Platform

## Overview

Procedures for responding to security incidents including unauthorized access, data breaches, and vulnerability exploitation.

**Severity:** All security incidents start at SEV-1 until triaged
**Legal Obligation:** GDPR 72-hour breach notification if PII involved

---

## Incident Classification

| Type | Examples | Initial Severity |
|------|----------|------------------|
| Unauthorized Access | Credential stuffing, session hijack, privilege escalation | SEV-1 |
| Data Breach | PII exposure, database dump, backup theft | SEV-1 |
| Vulnerability Exploitation | SQLi, RCE, SSRF, XSS payload executed | SEV-1 |
| DoS/DDoS | Targeted attack overwhelming resources | SEV-2 |
| Malware/Supply Chain | Compromised dependency, container image | SEV-1 |
| Insider Threat | Unauthorized data access by employee | SEV-1 |

---

## Immediate Response (First 15 Minutes)

### 1. Contain
```bash
# Block suspicious IPs at WAF/nginx
docker compose exec nginx nginx -s reload  # After updating blocklist

# Revoke compromised tokens
docker compose exec db psql -U postgres -c "
DELETE FROM refresh_tokens WHERE user_id = <compromised_user_id>;
"

# Disable compromised user account
docker compose exec db psql -U postgres -c "
UPDATE users SET is_active = false WHERE id = <compromised_user_id>;
"

# Rotate secrets if API keys exposed
# - JWT secrets: LUCK_JWT_SECRET, LUCK_JWT_REFRESH_SECRET
# - Stripe keys: LUCK_STRIPE_SECRET_KEY
# - LLM keys: LUCK_LLM_API_KEY
# - Encryption keys: LUCK_SETTINGS_ENCRYPTION_KEY, LUCK_PII_ENCRYPTION_KEY
```

### 2. Preserve Evidence
```bash
# Snapshot database (if not already backed up)
docker compose exec db pg_dump -U postgres luck > /backup/forensic_$(date +%F_%H-%M-%S).sql

# Export relevant logs
docker compose logs backend > /backup/backend_logs_$(date +%F_%H-%M-%S).txt
docker compose logs nginx > /backup/nginx_logs_$(date +%F_%H-%M-%S).txt
docker compose logs db > /backup/db_logs_$(date +%F_%H-%M-%S).txt

# Capture network connections
docker compose exec db psql -U postgres -c "
SELECT * FROM pg_stat_activity WHERE state != 'idle';
" > /backup/active_connections_$(date +%F_%H-%M-%S).txt
```

### 3. Assess Impact
```bash
# Check audit log for unauthorized actions
docker compose exec db psql -U postgres -c "
SELECT * FROM audit_log
WHERE created_at > NOW() - INTERVAL '24 hours'
AND (action LIKE '%DELETE%' OR action LIKE '%EXPORT%' OR action LIKE '%ADMIN%')
ORDER BY created_at DESC;
"

# Check for data exfiltration (large result sets)
docker compose exec db psql -U postgres -c "
SELECT query, calls, rows
FROM pg_stat_statements
WHERE rows > 10000
ORDER BY rows DESC LIMIT 20;
"

# Check auth logs for anomalies
docker compose logs backend | grep -i "login\|token\|auth" | grep -v "200 OK" | tail -50
```

---

## Investigation Procedures

### Checklist: Unauthorized Access
- [ ] Identify compromised account(s)
- [ ] Determine attack vector (phishing, credential stuffing, token theft, etc.)
- [ ] Check for lateral movement (access to other tenants)
- [ ] Verify RLS policies prevented cross-tenant access
- [ ] Review session activity for compromised user
- [ ] Check for privilege escalation attempts

### Checklist: Data Breach
- [ ] Identify what data was accessed (PII, charts, payments, etc.)
- [ ] Determine number of affected users/tenants
- [ ] Check if data was exfiltrated (network logs, query result sizes)
- [ ] Verify encryption at rest was effective
- [ ] Assess GDPR/privacy law notification requirements

### Checklist: Vulnerability Exploitation
- [ ] Identify exploited vulnerability (CVE or custom)
- [ ] Check WAF logs for attack payloads
- [ ] Determine if RCE achieved or only data access
- [ ] Check for persistence mechanisms (webshells, cron jobs, etc.)
- [ ] Scan for indicators of compromise (IOCs)

---

## Eradication

### For Compromised Credentials
```bash
# 1. Force password reset for affected users
docker compose exec db psql -U postgres -c "
UPDATE users SET password_hash = NULL, must_change_password = true
WHERE id IN (<affected_user_ids>);
"

# 2. Invalidate all sessions
docker compose exec db psql -U postgres -c "
DELETE FROM refresh_tokens WHERE user_id IN (<affected_user_ids>);
DELETE FROM user_sessions WHERE user_id IN (<affected_user_ids>);
"

# 3. Rotate JWT secrets (requires app restart)
# Update LUCK_JWT_SECRET and LUCK_JWT_REFRESH_SECRET in .env
docker compose up -d --force-recreate backend
```

### For SQL Injection
```bash
# 1. Identify vulnerable endpoint
# Check WAF logs for blocked payloads
docker compose logs nginx | grep -i "sql\|union\|select.*from" | head -20

# 2. Apply WAF rule to block pattern
# Update nginx WAF config, reload
docker compose exec nginx nginx -s reload

# 3. Fix code vulnerability (parameterized queries)
# Deploy patch
```

### For Supply Chain Compromise
```bash
# 1. Identify compromised package
# Check: npm audit, pip-audit, trivy scan results

# 2. Pin to known good version
# Update package-lock.json / requirements.txt

# 3. Rebuild and redeploy all images
docker compose build --no-cache --pull
docker compose up -d
```

---

## Recovery

### Verify Clean State
```bash
# 1. Run security scan
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock \
  aquasec/trivy:latest image luck-backend:latest luck-frontend:latest

# 2. Verify no unauthorized users
docker compose exec db psql -U postgres -c "
SELECT id, email, is_active, created_at FROM users
WHERE is_superuser = true OR created_at > NOW() - INTERVAL '7 days';
"

# 3. Verify audit log integrity
docker compose exec db psql -U postgres -c "
SELECT verify_audit_chain();  -- If hash chain function exists
"

# 4. Test critical functions
# - User login/registration
# - Chart creation
# - Payment processing
# - Admin panel access
```

### Restore from Clean Backup (if needed)
```bash
# Only if persistence confirmed
# Follow database-recovery.md Scenario 1
# Use backup from BEFORE incident timestamp
```

---

## Notification Requirements

### Internal (Immediate)
- [ ] Engineering Lead
- [ ] CTO
- [ ] Security Team
- [ ] Legal/Compliance

### External (Within 72 hours for GDPR)
- [ ] Affected users (if PII exposed)
- [ ] Data Protection Authority (if EU users affected)
- [ ] Stripe (if payment data involved)
- [ ] Cloud provider (if infrastructure compromised)

### Notification Template
```
Subject: [SECURITY] Incident Notice - Luck Platform - YYYY-MM-DD

Summary: Brief description of incident
Affected Data: [PII types / None / Under investigation]
Affected Users: [Count or "Under investigation"]
Root Cause: [Known / Under investigation]
Actions Taken: [Containment steps]
Next Steps: [Investigation, remediation timeline]
Contact: security@luck.example.com
```

---

## Post-Incident

### Within 24 Hours
- [ ] Complete forensic analysis
- [ ] Draft preliminary incident report
- [ ] Notify affected parties if required

### Within 7 Days
- [ ] Complete root cause analysis
- [ ] Implement preventive measures
- [ ] Update runbooks and detection rules
- [ ] Conduct team retrospective

### Within 30 Days
- [ ] Complete all action items
- [ ] Verify preventive measures effective
- [ ] Update security training
- [ ] Report to board/management

---

## Useful Queries

```sql
-- Recent admin actions
SELECT * FROM audit_log
WHERE resource_type = 'user' AND action IN ('create', 'delete', 'update_role')
AND created_at > NOW() - INTERVAL '24 hours';

-- Large data exports
SELECT * FROM audit_log
WHERE action = 'export' AND created_at > NOW() - INTERVAL '24 hours';

-- Failed login attempts
SELECT * FROM audit_log
WHERE action = 'login_failed' AND created_at > NOW() - INTERVAL '1 hour';

-- Cross-tenant access attempts (should be blocked by RLS)
SELECT * FROM pg_stat_statements
WHERE query LIKE '%tenant_id%' AND query NOT LIKE '%tenant_id = $1%';

-- Privilege escalation
SELECT * FROM audit_log
WHERE action = 'role_change' AND new_value LIKE '%admin%';
```

---

## Security Contacts

| Role | Contact | Availability |
|------|---------|--------------|
| Security Team | security@luck.example.com | 24/7 |
| CISO | Slack @ciso | Business hours |
| Legal | legal@luck.example.com | Business hours |
| DPO (GDPR) | dpo@luck.example.com | Business hours |
| AWS Security | AWS Support Center | 24/7 (Business+) |

---

*Last Updated: 2026-12-06*
*Version: 1.0*
*Owner: Security Engineering*