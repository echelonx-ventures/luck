# Database Recovery Runbook — Luck Platform

## Overview

Procedures for recovering the PostgreSQL database in various failure scenarios.

**RTO (Recovery Time Objective):** 30 minutes
**RPO (Recovery Point Objective):** 24 hours (daily backup) / 5 minutes (WAL archiving - not yet implemented)

---

## Backup Strategy

| Type | Frequency | Retention | Location |
|------|-----------|-----------|----------|
| pg_dump (logical) | Daily 02:00 UTC | 30 days | S3 (SSE-KMS) |
| WAL Archiving | Continuous | 7 days | S3 (planned) |
| PITR Base Backup | Weekly | 4 weeks | S3 (planned) |

---

## Recovery Scenarios

### Scenario 1: Restore from Latest Daily Backup (RPO ~24h)

**When to use:** Data corruption, accidental deletion, test environment refresh

**Prerequisites:**
- Access to S3 bucket with backups
- AWS credentials configured
- Target database empty or can be dropped

**Steps:**

```bash
# 1. List available backups
aws s3 ls s3://$BACKUP_S3_BUCKET/backups/ --region $AWS_DEFAULT_REGION

# 2. Download latest backup
BACKUP_FILE="luck_2024-01-15_02-00-00.sql.gz"
aws s3 cp s3://$BACKUP_S3_BUCKET/backups/$BACKUP_FILE /tmp/$BACKUP_FILE \
  --region $AWS_DEFAULT_REGION \
  --sse aws:kms --sse-kms-key-id $BACKUP_KMS_KEY_ID

# 3. Stop application (prevent new connections)
docker compose stop backend frontend nginx

# 4. Drop and recreate database
docker compose exec db psql -U postgres -c "DROP DATABASE IF EXISTS luck;"
docker compose exec db psql -U postgres -c "CREATE DATABASE luck OWNER postgres;"

# 5. Restore from backup
gunzip -c /tmp/$BACKUP_FILE | docker compose exec -T db psql -U postgres luck

# 6. Run migrations (in case schema changed since backup)
docker compose run --rm migrate alembic upgrade head

# 7. Restart application
docker compose up -d backend frontend nginx

# 8. Verify health
curl -f http://localhost:8000/health/ready
```

---

### Scenario 2: Point-in-Time Recovery (PITR) - Planned

**When to use:** Need to recover to specific timestamp (e.g., before bad migration)

**Status:** NOT YET IMPLEMENTED - Requires WAL archiving setup

**Planned Implementation:**
```yaml
# In postgresql.conf
wal_level = replica
archive_mode = on
archive_command = 'aws s3 cp %p s3://$BACKUP_S3_BUCKET/wal/%f --sse aws:kms'
max_wal_senders = 3
wal_keep_segments = 64
```

**Recovery Steps (when implemented):**
```bash
# 1. Stop PostgreSQL
docker compose stop db

# 2. Create recovery.signal file
docker compose exec db touch /var/lib/postgresql/data/recovery.signal

# 3. Configure restore_command in postgresql.conf
# restore_command = 'aws s3 cp s3://$BACKUP_S3_BUCKET/wal/%f %p --sse aws:kms'

# 4. Set recovery_target_time
# recovery_target_time = '2024-01-15 14:30:00 UTC'

# 5. Start PostgreSQL
docker compose up -d db

# 6. Wait for recovery to complete (check logs)
docker compose logs -f db

# 7. Promote to primary
docker compose exec db psql -U postgres -c "SELECT pg_wal_replay_resume();"
```

---

### Scenario 3: Recover Single Table

**When to use:** Accidental truncate/delete on specific table

```bash
# 1. Download backup
aws s3 cp s3://$BACKUP_S3_BUCKET/backups/luck_latest.sql.gz /tmp/backup.sql.gz

# 2. Extract single table
gunzip -c /tmp/backup.sql.gz | grep -A 10000 "COPY public.table_name" | head -n +2 > /tmp/table_data.sql

# 3. Restore table (in transaction)
docker compose exec -T db psql -U postgres luck <<EOF
BEGIN;
TRUNCATE TABLE table_name;
\i /tmp/table_data.sql
COMMIT;
EOF
```

---

### Scenario 4: Recover from Replica (if configured)

**When to use:** Primary database hardware failure

**Status:** REPLICATION NOT YET CONFIGURED

**Planned Steps:**
```bash
# 1. Promote replica
docker compose exec replica pg_ctl promote -D /var/lib/postgresql/data

# 2. Update DNS/connection strings to point to replica

# 3. Configure new replica from promoted primary
```

---

## Verification Checklist

After any recovery:

- [ ] Application health checks pass (`/health/ready` returns 200)
- [ ] Can create new birth chart
- [ ] Can generate prediction
- [ ] Can run kundali matching
- [ ] Billing webhooks process correctly
- [ ] Admin panel accessible
- [ ] Data integrity: row counts match expectations
- [ ] RLS policies enforced (test cross-tenant access)

---

## Backup Validation (Run Monthly)

```bash
#!/bin/bash
# validate-backup.sh - Run monthly via cron

set -e

# Download latest backup
BACKUP_FILE=$(aws s3 ls s3://$BACKUP_S3_BUCKET/backups/ | sort | tail -1 | awk '{print $4}')
aws s3 cp s3://$BACKUP_S3_BUCKET/backups/$BACKUP_FILE /tmp/validate_$BACKUP_FILE

# Create test database
docker run -d --name pg-test -e POSTGRES_PASSWORD=test postgres:16-alpine
sleep 10

# Restore
gunzip -c /tmp/validate_$BACKUP_FILE | docker exec -i pg-test psql -U postgres

# Verify key tables
docker exec pg-test psql -U postgres -c "
SELECT 'users' as table, count(*) FROM users
UNION ALL SELECT 'charts', count(*) FROM charts
UNION ALL SELECT 'tenants', count(*) FROM tenants;
"

# Cleanup
docker stop pg-test && docker rm pg-test

echo "Backup validation PASSED"
```

---

## Emergency Contacts

| Role | Contact |
|------|---------|
| Database Admin | Slack @db-admin |
| Platform Lead | Slack @platform-lead |
| AWS Support | Business support case |

---

*Last Updated: 2026-12-06*
*Version: 1.0*
*Owner: Platform Engineering*