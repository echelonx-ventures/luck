# Data Breach Response Runbook — Luck Platform

## Overview

Procedures for responding to confirmed or suspected data breaches involving personal data (PII).

**Legal Basis:** GDPR Article 33 (72-hour notification), CCPA, PDPA
**Severity:** SEV-1 (Critical)
**Owner:** Security Engineering + Legal/Compliance

---

## Breach Definition

A data breach occurs when there is:
- Unauthorized access to personal data
- Accidental disclosure of personal data
- Loss of personal data (unencrypted backup, lost device)
- Alteration of personal data without authorization

**Personal Data in Luck Platform:**
- User: email, name, password hash, birth data (DOB, time, location)
- Charts: birth data, planetary positions, predictions
- Billing: Stripe customer ID, payment method tokens (not full PAN), invoices
- Tenant: admin users, branding, settings

---

## Phase 1: Detection & Confirmation (0-2 hours)

### Detection Sources
- Security alerts (WAF, audit logs, anomaly detection)
- User reports
- Third-party notification (Stripe, cloud provider)
- Internal discovery (code review, log analysis)

### Confirmation Checklist
```bash
# 1. Verify breach indicators
# Check audit logs for unauthorized exports
docker compose exec db psql -U postgres -c "
SELECT * FROM audit_log
WHERE action IN ('export', 'download', 'bulk_read')
AND created_at > NOW() - INTERVAL '72 hours';
"

# 2. Check for large query results (exfiltration)
docker compose exec db psql -U postgres -c "
SELECT query, calls, rows, total_exec_time
FROM pg_stat_statements
WHERE rows > 10000
AND query NOT LIKE '%pg_stat%'
ORDER BY rows DESC LIMIT 20;
"

# 3. Verify encryption status
docker compose exec db psql -U postgres -c "
SELECT tablename, column_name, encryption_type
FROM information_schema.columns
WHERE table_schema = 'public'
AND column_name LIKE '%pii%' OR column_name IN ('email', 'birth_data', 'password_hash');
"

# 4. Check backup encryption
aws s3 ls s3://$BACKUP_S3_BUCKET/backups/ --region $AWS_DEFAULT_REGION
# Verify SSE-KMS was used
```

### Evidence Preservation
```bash
# Create forensic snapshot
mkdir -p /backup/forensic/$(date +%F_%H-%M-%S)
cd /backup/forensic/$(date +%F_%H-%M-%S)

# Database dump
docker compose exec db pg_dump -U postgres luck > database.sql

# Application logs
docker compose logs backend > backend.logs
docker compose logs nginx > nginx.logs
docker compose logs db > db.logs

# Audit logs
docker compose exec db psql -U postgres -c "
COPY (SELECT * FROM audit_log ORDER BY created_at DESC) TO STDOUT WITH CSV HEADER;
" > audit_logs.csv

# Active sessions
docker compose exec db psql -U postgres -c "
SELECT * FROM pg_stat_activity;
" > active_sessions.txt

# Network connections
netstat -tulpn > netstat.txt
ss -tulpn > ss.txt
```

---

## Phase 2: Containment (2-4 hours)

### Immediate Actions
```bash
# 1. Revoke all active sessions (force re-auth)
docker compose exec db psql -U postgres -c "
DELETE FROM refresh_tokens;
DELETE FROM user_sessions;
"

# 2. Rotate JWT secrets
# Generate new secrets
python3 -c "import secrets; print(secrets.token_hex(64))"
python3 -c "import secrets; print(secrets.token_hex(64))"

# Update in .env and restart
# LUCK_JWT_SECRET=<new>
# LUCK_JWT_REFRESH_SECRET=<new>
docker compose up -d --force-recreate backend

# 3. Rotate encryption keys (if PII encryption key compromised)
# This requires re-encryption of all PII data
# Follow key rotation procedure in settings service

# 4. Rotate Stripe keys (if payment data involved)
# In Stripe Dashboard: Developers > API Keys > Roll keys
# Update LUCK_STRIPE_SECRET_KEY, LUCK_STRIPE_WEBHOOK_SECRET
docker compose up -d --force-recreate backend

# 5. Block attack vectors
# Update WAF rules
# Block suspicious IPs at nginx/cloud firewall
```

### Scope Determination
| Question | Investigation Method |
|----------|---------------------|
| What data? | Audit logs, query analysis, table schema |
| How many records? | COUNT queries on affected tables |
| Which tenants? | Filter by tenant_id in audit logs |
| Time window? | Earliest suspicious activity to containment |
| Attack vector? | WAF logs, entry point analysis |
| Exfiltration confirmed? | Network logs, query result sizes |

---

## Phase 3: Risk Assessment (4-24 hours)

### Risk Matrix (GDPR Guidelines)

| Likelihood × Severity | Low Impact | Medium Impact | High Impact |
|----------------------|------------|---------------|-------------|
| **High Likelihood** | Notify DPA | Notify DPA + Users | Notify DPA + Users + Media |
| **Medium Likelihood** | Document | Notify DPA | Notify DPA + Users |
| **Low Likelihood** | Document | Document | Notify DPA |

### Assessment Factors
- **Data Sensitivity:** Birth data (special category under GDPR), email, payment info
- **Data Volume:** Number of records, number of tenants
- **Encryption:** Was data encrypted at rest? In transit?
- **Access Control:** Was RLS bypassed? Were admin credentials used?
- **Exfiltration:** Network evidence of data leaving
- **Vulnerability:** Was it a known vuln or zero-day?

### Risk Assessment Template
```
Breach ID: BR-YYYYMMDD-XXX
Date Discovered: YYYY-MM-DD HH:MM UTC
Date Contained: YYYY-MM-DD HH:MM UTC

Data Categories Affected:
- [ ] Email addresses
- [ ] Names
- [ ] Birth data (DOB, time, location) - SPECIAL CATEGORY
- [ ] Planetary positions / charts
- [ ] Predictions / reports
- [ ] Payment data (Stripe customer ID, last4)
- [ ] Authentication data (password hashes, tokens)

Volume:
- Records: X
- Users: Y
- Tenants: Z

Encryption Status:
- At rest: [Encrypted / Partial / None]
- In transit: [TLS 1.2+ / Mixed]
- Keys compromised: [Yes / No / Unknown]

Attack Vector:
- [ ] Credential stuffing
- [ ] SQL injection
- [ ] Insider access
- [ ] Lost/stolen backup
- [ ] Misconfigured storage
- [ ] Supply chain
- [ ] Other: ________

Exfiltration Confirmed: [Yes / No / Under investigation]

Risk Level: [Low / Medium / High / Critical]

DPA Notification Required: [Yes / No]
User Notification Required: [Yes / No]
Media Notification Required: [Yes / No]
```

---

## Phase 4: Notification (24-72 hours)

### Supervisory Authority (DPA) Notification
**Deadline:** 72 hours from awareness
**Method:** Online form / email to relevant DPA(s)

**Required Information:**
1. Nature of breach
2. Categories and approximate number of data subjects
3. Categories and approximate number of records
4. Contact details of DPO
5. Likely consequences
6. Measures taken or proposed

### Data Subject Notification
**Required when:** High risk to rights and freedoms
**Method:** Email to affected users (not public announcement unless disproportionate effort)

**Template:**
```
Subject: Important Security Notice - Your Luck Platform Data

Dear [Name],

We are writing to inform you of a security incident that may have affected your personal data.

What happened:
[Brief description - when, how discovered, what data]

What data was involved:
[Specific categories - birth data, email, etc.]

What we are doing:
[Containment, investigation, prevention measures]

What you should do:
[Password reset, monitor accounts, etc.]

Contact:
security@luck.example.com
DPO: dpo@luck.example.com

We sincerely apologize for this incident.
```

### Stakeholder Notification
- [ ] Board/Executives
- [ ] Affected tenants (B2B)
- [ ] Stripe (if payment data)
- [ ] Cloud provider (if infrastructure)
- [ ] Insurance (cyber policy)
- [ ] Law enforcement (if criminal)

---

## Phase 5: Remediation (1-30 days)

### Technical Remediation
- [ ] Patch exploited vulnerability
- [ ] Implement additional WAF rules
- [ ] Enhance monitoring/alerting
- [ ] Improve encryption (if gaps found)
- [ ] Implement/improve RLS policies
- [ ] Add anomaly detection
- [ ] Conduct penetration test

### Process Remediation
- [ ] Update incident response plan
- [ ] Conduct security training
- [ ] Review vendor security
- [ ] Update data retention policies
- [ ] Improve backup encryption verification

### Verification
- [ ] Re-scan for vulnerabilities
- [ ] Penetration test critical paths
- [ ] Verify audit logging completeness
- [ ] Test breach detection rules
- [ ] Tabletop exercise

---

## Phase 6: Post-Incident Review (30-60 days)

### Root Cause Analysis
- 5 Whys analysis
- Timeline reconstruction
- Control failure identification

### Metrics
- Mean time to detect (MTTD)
- Mean time to contain (MTTC)
- Mean time to notify (MTTN)
- Records affected per capita
- Cost per record

### Report Sections
1. Executive Summary
2. Timeline
3. Root Cause
4. Impact Assessment
5. Notification Summary
6. Remediation Actions
7. Lessons Learned
8. Preventive Measures

---

## GDPR-Specific Considerations

### Special Category Data (Article 9)
Birth data (date, time, location) + astrological predictions may constitute:
- Health data (if used for health predictions)
- Biometric data (unlikely)
- Data concerning sex life (if compatibility reports)

**Higher protection required:**
- Explicit consent for processing
- DPIA mandatory
- Stricter breach notification

### Data Protection Impact Assessment (DPIA)
If not already done, conduct DPIA for:
- Astrology processing (systematic monitoring)
- Birth data processing (special category)
- Automated decision-making (AI predictions)

### Records of Processing Activities (ROPA)
Ensure ROPA updated with:
- Breach incident reference
- New security measures
- Updated retention periods

---

## Checklists

### Pre-Breach Preparedness
- [ ] DPO appointed and registered
- [ ] DPIAs completed for all high-risk processing
- [ ] Encryption at rest for all PII
- [ ] Audit logging on all data access
- [ ] Breach detection rules in SIEM
- [ ] Incident response team trained
- [ ] Cyber insurance active
- [ ] Vendor DPAs signed

### During Breach
- [ ] Evidence preserved (chain of custody)
- [ ] Legal counsel engaged
- [ ] DPA notification drafted
- [ ] User notification drafted
- [ ] Technical containment verified
- [ ] Scope documented

### Post-Breach
- [ ] All notifications sent within deadlines
- [ ] Remediation tracked to completion
- [ ] Lessons learned documented
- [ ] Runbooks updated
- [ ] Training conducted
- [ ] Insurance claim filed (if applicable)

---

## Contact Information

| Role | Contact | Backup |
|------|---------|--------|
| DPO | dpo@luck.example.com | legal@luck.example.com |
| Security Lead | security@luck.example.com | Slack @security-lead |
| Legal Counsel | legal@luck.example.com | External counsel |
| CISO | Slack @ciso | CTO |
| PR/Communications | comms@luck.example.com | CEO |

### DPA Contacts (EU)
| Country | Authority | Contact |
|---------|-----------|---------|
| Ireland | DPC | dataprotection.ie |
| Germany | BfDI | bfdi.bund.de |
| France | CNIL | cnil.fr |
| Netherlands | AP | autoriteitpersoonsgegevens.nl |

---

*Last Updated: 2026-12-06*
*Version: 1.0*
*Owner: Security Engineering + Legal/Compliance*