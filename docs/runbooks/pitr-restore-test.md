# PITR Restore Test Procedure — Luck Platform

## Overview

Procedure for testing Point-in-Time Recovery (PITR) to validate backup and recovery capabilities.

**Frequency:** Monthly (automated) + Quarterly (manual full test)
**Duration:** ~2 hours for full test
**Environment:** Staging (isolated from production)

---

## Prerequisites

### Infrastructure (Required for PITR)
- PostgreSQL WAL archiving enabled
- WAL files stored in S3 with SSE-KMS
- Base backup stored in S3
- `recovery.signal` and `restore_command` support

### Current Status (as of 2026-12-06)
⚠️ **PITR NOT YET IMPLEMENTED** - This runbook documents the planned procedure

**Required PostgreSQL Configuration:**
```conf
# postgresql.conf
wal_level = replica
archive_mode = on
archive_command = 'aws s3 cp %p s3://$BACKUP_S3_BUCKET/wal/%f --sse aws:kms --sse-kms-key-id $BACKUP_KMS_KEY_ID'
archive_timeout = 300
max_wal_senders = 3
wal_keep_segments = 64
wal_log_hints = on
```

---

## Test Procedure

### Phase 1: Prepare Test Environment

```bash
# 1. Create isolated test database cluster
# Use separate PostgreSQL instance or container
docker run -d --name pg-pitr-test \
  -e POSTGRES_PASSWORD=test \
  -e POSTGRES_DB=luck_test \
  -v pg-pitr-test-data:/var/lib/postgresql/data \
  -p 5433:5432 \
  postgres:16-alpine

# 2. Wait for startup
sleep 10

# 3. Configure WAL archiving on test instance
docker exec pg-pitr-test psql -U postgres -c "
ALTER SYSTEM SET wal_level = replica;
ALTER SYSTEM SET archive_mode = on;
ALTER SYSTEM SET archive_command = 'cp %p /var/lib/postgresql/wal_archive/%f';
ALTER SYSTEM SET archive_timeout = 60;
ALTER SYSTEM SET max_wal_senders = 3;
ALTER SYSTEM SET wal_keep_segments = 32;
"
docker restart pg-pitr-test
sleep 5

# 4. Create WAL archive directory
docker exec pg-pitr-test mkdir -p /var/lib/postgresql/wal_archive
docker exec pg-pitr-test chown postgres:postgres /var/lib/postgresql/wal_archive
```

### Phase 2: Generate Test Data & Activity

```bash
# 1. Create test schema (simplified Luck schema)
docker exec pg-pitr-test psql -U postgres luck_test <<'EOF'
CREATE TABLE tenants (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    tenant_id INT REFERENCES tenants(id),
    email VARCHAR(255),
    name VARCHAR(100),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE charts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id INT REFERENCES tenants(id),
    user_id INT REFERENCES users(id),
    name VARCHAR(200),
    birth_data JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE audit_log (
    id BIGSERIAL PRIMARY KEY,
    tenant_id INT,
    user_id INT,
    action VARCHAR(50),
    resource_type VARCHAR(50),
    created_at TIMESTAMP DEFAULT NOW()
);
EOF

# 2. Insert test data
docker exec pg-pitr-test psql -U postgres luck_test <<'EOF'
INSERT INTO tenants (name) VALUES ('Test Tenant 1'), ('Test Tenant 2');
INSERT INTO users (tenant_id, email, name) VALUES
  (1, 'user1@test.com', 'User One'),
  (1, 'user2@test.com', 'User Two'),
  (2, 'user3@test.com', 'User Three');

-- Record baseline timestamp
SELECT NOW() AS baseline_time;
EOF

BASELINE_TIME=$(docker exec pg-pitr-test psql -U postgres luck_test -t -c "SELECT NOW();" | xargs)
echo "Baseline: $BASELINE_TIME"

# 3. Generate WAL activity (simulate production load)
for i in {1..100}; do
  docker exec pg-pitr-test psql -U postgres luck_test -c "
  INSERT INTO charts (tenant_id, user_id, name, birth_data)
  VALUES (1, 1, 'Chart $i', '{\"dob\": \"1990-01-01\", \"lat\": 28.6, \"lon\": 77.2}');
  INSERT INTO audit_log (tenant_id, user_id, action, resource_type)
  VALUES (1, 1, 'create', 'chart');
  " > /dev/null
done

# 4. Record midpoint timestamp
MID_TIME=$(docker exec pg-pitr-test psql -U postgres luck_test -t -c "SELECT NOW();" | xargs)
echo "Midpoint: $MID_TIME"

# 5. More activity
for i in {101..200}; do
  docker exec pg-pitr-test psql -U postgres luck_test -c "
  INSERT INTO charts (tenant_id, user_id, name, birth_data)
  VALUES (2, 3, 'Chart $i', '{\"dob\": \"1992-06-15\", \"lat\": 19.1, \"lon\": 72.9}');
  " > /dev/null
done

# 6. Record end timestamp
END_TIME=$(docker exec pg-pitr-test psql -U postgres luck_test -t -c "SELECT NOW();" | xargs)
echo "End: $END_TIME"
```

### Phase 3: Create Base Backup

```bash
# 1. Create base backup using pg_basebackup
docker exec pg-pitr-test pg_basebackup -U postgres -D /tmp/base_backup -Ft -z -P

# 2. Upload to S3 (simulated - copy to test location)
docker cp pg-pitr-test:/tmp/base_backup /tmp/test_base_backup

# 3. Verify backup
ls -la /tmp/test_base_backup/
```

### Phase 4: Simulate Failure & Restore

```bash
# 1. Stop test instance (simulate crash)
docker stop pg-pitr-test

# 2. Create fresh instance for restore
docker run -d --name pg-pitr-restore \
  -e POSTGRES_PASSWORD=test \
  -v pg-pitr-restore-data:/var/lib/postgresql/data \
  -p 5434:5432 \
  postgres:16-alpine

sleep 10

# 3. Restore base backup
docker exec pg-pitr-restore rm -rf /var/lib/postgresql/data/*
docker cp /tmp/test_base_backup/base.tar.gz pg-pitr-restore:/tmp/
docker exec pg-pitr-restore tar -xzf /tmp/base.tar.gz -C /var/lib/postgresql/data

# 4. Create recovery.signal
docker exec pg-pitr-restore touch /var/lib/postgresql/data/recovery.signal

# 5. Configure restore_command (copy from local archive)
docker exec pg-pitr-restore bash -c 'cat > /var/lib/postgresql/data/restore_command.sh <<'"'"'EOF'"'"'
#!/bin/bash
cp /var/lib/postgresql/wal_archive/$1 $2
EOF'"'"''
docker exec pg-pitr-restore chmod +x /var/lib/postgresql/data/restore_command.sh

# Copy WAL files from original instance
docker cp pg-pitr-test:/var/lib/postgresql/wal_archive pg-pitr-restore:/var/lib/postgresql/

# 6. Set recovery target to midpoint (test PITR)
docker exec pg-pitr-restore bash -c "
echo \"restore_command = '/var/lib/postgresql/data/restore_command.sh %f %p'\" >> /var/lib/postgresql/data/postgresql.conf
echo \"recovery_target_time = '$MID_TIME'\" >> /var/lib/postgresql/data/postgresql.conf
echo \"recovery_target_action = 'promote'\" >> /var/lib/postgresql/data/postgresql.conf
"

# 7. Start restored instance
docker start pg-pitr-restore
sleep 30

# 8. Wait for promotion (check logs)
docker logs pg-pitr-restore -f 2>&1 | grep -E "recovery|promote|consistent" | head -20
```

### Phase 5: Verify Restore

```bash
# 1. Check data at midpoint
docker exec pg-pitr-restore psql -U postgres luck_test -c "
SELECT count(*) as charts_at_midpoint FROM charts;
SELECT count(*) as audit_at_midpoint FROM audit_log;
"

# 2. Verify charts 1-100 exist, 101-200 do NOT exist
docker exec pg-pitr-restore psql -U postgres luck_test -c "
SELECT count(*) FROM charts WHERE name LIKE 'Chart %' AND CAST(replace(name, 'Chart ', '') AS INT) <= 100;
SELECT count(*) FROM charts WHERE name LIKE 'Chart %' AND CAST(replace(name, 'Chart ', '') AS INT) > 100;
"

# 3. Verify tenant isolation
docker exec pg-pitr-restore psql -U postgres luck_test -c "
SELECT tenant_id, count(*) FROM charts GROUP BY tenant_id;
"

# 4. Check audit log integrity
docker exec pg-pitr-restore psql -U postgres luck_test -c "
SELECT action, count(*) FROM audit_log GROUP BY action;
"
```

### Phase 6: Cleanup

```bash
# Remove test containers
docker rm -f pg-pitr-test pg-pitr-restore
docker volume rm pg-pitr-test-data pg-pitr-restore-data

# Clean temp files
rm -rf /tmp/test_base_backup /tmp/base_backup
```

---

## Automated Monthly Test (CI/CD)

### GitHub Actions Workflow

```yaml
# .github/workflows/pitr-test.yml
name: PITR Restore Test

on:
  schedule:
    - cron: '0 3 1 * *'  # Monthly on 1st at 3 AM
  workflow_dispatch:

jobs:
  pitr-test:
    runs-on: ubuntu-latest
    timeout-minutes: 120
    steps:
      - uses: actions/checkout@v4
      
      - name: Set up PostgreSQL
        uses: harmon758/postgresql-action@v1
        with:
          postgresql version: '16'
          postgresql db: 'luck_test'
          
      - name: Run PITR test script
        run: |
          chmod +x scripts/test-pitr.sh
          ./scripts/test-pitr.sh
          
      - name: Upload test results
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: pitr-test-results
          path: pitr-test-results/
```

### Test Script (`scripts/test-pitr.sh`)

```bash
#!/bin/bash
set -e

RESULTS_DIR="pitr-test-results/$(date +%F_%H-%M-%S)"
mkdir -p $RESULTS_DIR

# Run all phases, capture output
{
  echo "=== Phase 1: Prepare ==="
  # ... Phase 1 commands ...
  
  echo "=== Phase 2: Generate Data ==="
  # ... Phase 2 commands ...
  
  echo "=== Phase 3: Base Backup ==="
  # ... Phase 3 commands ...
  
  echo "=== Phase 4: Restore ==="
  # ... Phase 4 commands ...
  
  echo "=== Phase 5: Verify ==="
  # ... Phase 5 commands with assertions ...
  
  # Verification assertions
  CHARTS_AT_MIDPOINT=$(docker exec pg-pitr-restore psql -U postgres luck_test -t -c "SELECT count(*) FROM charts WHERE CAST(replace(name, 'Chart ', '') AS INT) <= 100;" | xargs)
  if [ "$CHARTS_AT_MIDPOINT" -ne 100 ]; then
    echo "FAIL: Expected 100 charts at midpoint, got $CHARTS_AT_MIDPOINT"
    exit 1
  fi
  
  FUTURE_CHARTS=$(docker exec pg-pitr-restore psql -U postgres luck_test -t -c "SELECT count(*) FROM charts WHERE CAST(replace(name, 'Chart ', '') AS INT) > 100;" | xargs)
  if [ "$FUTURE_CHARTS" -ne 0 ]; then
    echo "FAIL: Expected 0 future charts, got $FUTURE_CHARTS"
    exit 1
  fi
  
  echo "PASS: PITR restore verified correctly"
  
} 2>&1 | tee $RESULTS_DIR/test.log

# Cleanup
docker rm -f pg-pitr-test pg-pitr-restore 2>/dev/null || true
docker volume rm pg-pitr-test-data pg-pitr-restore-data 2>/dev/null || true
```

---

## Success Criteria

| Check | Expected Result |
|-------|-----------------|
| Restore completes | No errors in PostgreSQL logs |
| Promotion occurs | `recovery_target_action = 'promote'` triggers |
| Data at recovery point | All transactions ≤ recovery_target_time present |
| Data after recovery point | No transactions > recovery_target_time present |
| Schema integrity | All tables, indexes, constraints present |
| RLS policies | Row-level security enforced |
| Audit chain | Hash chain verifies (if implemented) |
| Restore time | < 30 minutes for current data volume |

---

## Failure Scenarios & Troubleshooting

| Issue | Cause | Resolution |
|-------|-------|------------|
| Restore_command fails | WAL file missing | Check archive_command, verify S3 sync |
| Recovery never completes | Corrupt WAL | Use latest valid WAL, accept data loss |
| Promotion doesn't happen | recovery_target_time not reached | Verify timestamp format, check WAL timeline |
| Data inconsistency | Base backup + WAL mismatch | Ensure base backup and WAL from same timeline |
| Permission errors | File ownership | Run as postgres user, fix permissions |

---

## Metrics to Track

- **Restore Time:** Time from start to promotion
- **Data Loss:** Transactions between recovery point and failure
- **RTO Actual:** Compare to 30-minute target
- **RPO Actual:** Compare to 5-minute target (WAL archive interval)
- **Test Pass Rate:** Monthly test success percentage

---

## Documentation Updates

After each test:
- [ ] Update test results in tracking sheet
- [ ] Document any issues found
- [ ] Update runbook if procedure changes
- [ ] Review RTO/RPO targets
- [ ] Update runbook version

---

*Last Updated: 2026-12-06*
*Version: 1.0*
*Owner: Platform Engineering*
*Status: PLANNED - Requires WAL archiving implementation*