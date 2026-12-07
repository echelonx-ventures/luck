#!/bin/bash
# ──────────────────────────────────────────────
# Luck Platform — PostgreSQL Restore Script
# Supports Point-in-Time Recovery (PITR) from S3 backups
# ──────────────────────────────────────────────

set -euo pipefail

# Configuration (from environment or args)
BACKUP_S3_BUCKET="${BACKUP_S3_BUCKET:-}"
AWS_ACCESS_KEY_ID="${AWS_ACCESS_KEY_ID:-}"
AWS_SECRET_ACCESS_KEY="${AWS_SECRET_KEY:-}"
AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-us-east-1}"
BACKUP_KMS_KEY_ID="${BACKUP_KMS_KEY_ID:-}"
POSTGRES_USER="${POSTGRES_USER:-postgres}"
POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-}"
POSTGRES_DB="${POSTGRES_DB:-luck}"
DB_HOST="${DB_HOST:-db}"
DB_PORT="${DB_PORT:-5432}"

# Restore options
TARGET_TIMESTAMP="${TARGET_TIMESTAMP:-}"      # PITR target: "YYYY-MM-DD HH:MM:SS"
BACKUP_FILE="${BACKUP_FILE:-}"                # Specific backup file to restore
LATEST="${LATEST:-false}"                     # Restore latest backup
LIST_ONLY="${LIST_ONLY:-false}"               # List available backups

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_info() { echo -e "${BLUE}[INFO]${NC} $*"; }
log_success() { echo -e "${GREEN}[SUCCESS]${NC} $*"; }
log_warn() { echo -e "${YELLOW}[WARN]${NC} $*"; }
log_error() { echo -e "${RED}[ERROR]${NC} $*"; }

usage() {
    cat <<EOF
Usage: $0 [OPTIONS]

Restore PostgreSQL database from S3 backups (supports PITR).

Options:
  --bucket BUCKET          S3 bucket name (or set BACKUP_S3_BUCKET env)
  --file FILE              Specific backup file to restore (e.g., luck_2026-12-07_02-00-00.sql.gz)
  --latest                 Restore the most recent backup
  --pitr TIMESTAMP         Point-in-time recovery target (e.g., "2026-12-07 14:30:00")
  --list                   List available backups and exit
  --db-host HOST           Database host (default: db)
  --db-port PORT           Database port (default: 5432)
  --db-name NAME           Database name (default: luck)
  --db-user USER           Database user (default: postgres)
  --help                   Show this help

Environment Variables:
  BACKUP_S3_BUCKET         S3 bucket for backups
  AWS_ACCESS_KEY_ID        AWS access key
  AWS_SECRET_ACCESS_KEY    AWS secret key
  AWS_DEFAULT_REGION       AWS region (default: us-east-1)
  BACKUP_KMS_KEY_ID        KMS key ID for SSE-KMS decryption
  POSTGRES_PASSWORD        PostgreSQL password

Examples:
  # List available backups
  $0 --list

  # Restore latest backup
  $0 --latest

  # Restore specific backup file
  $0 --file luck_2026-12-07_02-00-00.sql.gz

  # Point-in-time recovery to specific timestamp
  $0 --pitr "2026-12-07 14:30:00"

EOF
    exit 1
}

check_dependencies() {
    for cmd in aws pg_restore psql gunzip; do
        if ! command -v "$cmd" &> /dev/null; then
            log_error "Required command not found: $cmd"
            exit 1
        fi
    done
}

configure_aws() {
    if [[ -z "$BACKUP_S3_BUCKET" ]]; then
        log_error "BACKUP_S3_BUCKET not set. Use --bucket or set environment variable."
        exit 1
    fi

    export AWS_ACCESS_KEY_ID
    export AWS_SECRET_ACCESS_KEY
    export AWS_DEFAULT_REGION
}

list_backups() {
    log_info "Listing backups in s3://$BACKUP_S3_BUCKET/backups/..."

    if [[ -n "$BACKUP_KMS_KEY_ID" ]]; then
        aws s3 ls "s3://$BACKUP_S3_BUCKET/backups/" --sse aws:kms --sse-kms-key-id "$BACKUP_KMS_KEY_ID"
    else
        aws s3 ls "s3://$BACKUP_S3_BUCKET/backups/"
    fi
}

get_latest_backup() {
    local latest_file
    if [[ -n "$BACKUP_KMS_KEY_ID" ]]; then
        latest_file=$(aws s3 ls "s3://$BACKUP_S3_BUCKET/backups/" --sse aws:kms --sse-kms-key-id "$BACKUP_KMS_KEY_ID" | sort | tail -1 | awk '{print $4}')
    else
        latest_file=$(aws s3 ls "s3://$BACKUP_S3_BUCKET/backups/" | sort | tail -1 | awk '{print $4}')
    fi

    if [[ -z "$latest_file" ]]; then
        log_error "No backups found in bucket"
        exit 1
    fi

    echo "$latest_file"
}

find_pitr_backup() {
    local target_epoch
    target_epoch=$(date -d "$TARGET_TIMESTAMP" +%s 2>/dev/null || date -j -f "%Y-%m-%d %H:%M:%S" "$TARGET_TIMESTAMP" +%s 2>/dev/null)

    if [[ -z "$target_epoch" ]]; then
        log_error "Invalid timestamp format. Use: YYYY-MM-DD HH:MM:SS"
        exit 1
    fi

    log_info "Finding backup closest to $TARGET_TIMESTAMP (epoch: $target_epoch)..."

    local backup_list
    if [[ -n "$BACKUP_KMS_KEY_ID" ]]; then
        backup_list=$(aws s3 ls "s3://$BACKUP_S3_BUCKET/backups/" --sse aws:kms --sse-kms-key-id "$BACKUP_KMS_KEY_ID")
    else
        backup_list=$(aws s3 ls "s3://$BACKUP_S3_BUCKET/backups/")
    fi

    local best_file=""
    local best_diff=9999999999

    while IFS= read -r line; do
        local file_date
        file_date=$(echo "$line" | awk '{print $4}' | sed 's/luck_\(.*\)\.sql\.gz/\1/')
        if [[ -n "$file_date" ]]; then
            local file_epoch
            file_epoch=$(date -d "$file_date" +%s 2>/dev/null || date -j -f "%Y-%m-%d_%H-%M-%S" "$file_date" +%s 2>/dev/null)
            if [[ -n "$file_epoch" ]]; then
                local diff=$((target_epoch - file_epoch))
                if [[ $diff -ge 0 && $diff -lt $best_diff ]]; then
                    best_diff=$diff
                    best_file=$(echo "$line" | awk '{print $4}')
                fi
            fi
        fi
    done <<< "$backup_list"

    if [[ -z "$best_file" ]]; then
        log_error "No backup found before target timestamp $TARGET_TIMESTAMP"
        exit 1
    fi

    log_info "Selected backup for PITR: $best_file (diff: ${best_diff}s)"
    echo "$best_file"
}

download_backup() {
    local file="$1"
    local dest="/tmp/$file"

    log_info "Downloading $file from S3..."

    if [[ -n "$BACKUP_KMS_KEY_ID" ]]; then
        aws s3 cp "s3://$BACKUP_S3_BUCKET/backups/$file" "$dest" --sse aws:kms --sse-kms-key-id "$BACKUP_KMS_KEY_ID"
    else
        aws s3 cp "s3://$BACKUP_S3_BUCKET/backups/$file" "$dest" --sse aws:kms
    fi

    log_success "Downloaded to $dest"
    echo "$dest"
}

restore_database() {
    local backup_path="$1"

    log_warn "⚠️  THIS WILL DESTROY ALL DATA IN DATABASE '$POSTGRES_DB'"
    log_warn "Target: postgresql://$POSTGRES_USER@$DB_HOST:$DB_PORT/$POSTGRES_DB"

    if [[ -t 0 ]]; then
        read -p "Type 'YES' to confirm restore: " confirm
        if [[ "$confirm" != "YES" ]]; then
            log_info "Restore cancelled by user"
            exit 0
        fi
    else
        log_info "Non-interactive mode: proceeding with restore (set CONFIRM_RESTORE=YES to skip prompt)"
        if [[ "${CONFIRM_RESTORE:-}" != "YES" ]]; then
            log_error "CONFIRM_RESTORE=YES required for non-interactive restore"
            exit 1
        fi
    fi

    log_info "Terminating existing connections..."
    PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$POSTGRES_USER" -d postgres -c "
        SELECT pg_terminate_backend(pid)
        FROM pg_stat_activity
        WHERE datname = '$POSTGRES_DB' AND pid <> pg_backend_pid();
    " || true

    log_info "Dropping and recreating database..."
    PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$POSTGRES_USER" -d postgres -c "
        DROP DATABASE IF EXISTS \"$POSTGRES_DB\";
        CREATE DATABASE \"$POSTGRES_DB\" OWNER \"$POSTGRES_USER\";
    "

    log_info "Restoring from backup..."
    gunzip -c "$backup_path" | PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB"

    log_success "Database restored successfully!"

    # Verify restore
    local table_count
    table_count=$(PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -t -c "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public';")
    log_info "Restored database has $table_count tables"
}

main() {
    # Parse arguments
    while [[ $# -gt 0 ]]; do
        case $1 in
            --bucket) BACKUP_S3_BUCKET="$2"; shift 2 ;;
            --file) BACKUP_FILE="$2"; shift 2 ;;
            --latest) LATEST="true"; shift ;;
            --pitr) TARGET_TIMESTAMP="$2"; shift 2 ;;
            --list) LIST_ONLY="true"; shift ;;
            --db-host) DB_HOST="$2"; shift 2 ;;
            --db-port) DB_PORT="$2"; shift 2 ;;
            --db-name) POSTGRES_DB="$2"; shift 2 ;;
            --db-user) POSTGRES_USER="$2"; shift 2 ;;
            --help) usage ;;
            *) log_error "Unknown option: $1"; usage ;;
        esac
    done

    check_dependencies
    configure_aws

    if [[ "$LIST_ONLY" == "true" ]]; then
        list_backups
        exit 0
    fi

    local backup_file=""

    if [[ -n "$BACKUP_FILE" ]]; then
        backup_file="$BACKUP_FILE"
    elif [[ "$LATEST" == "true" ]]; then
        backup_file=$(get_latest_backup)
    elif [[ -n "$TARGET_TIMESTAMP" ]]; then
        backup_file=$(find_pitr_backup)
    else
        log_error "Must specify one of: --file, --latest, --pitr, or --list"
        usage
    fi

    log_info "Selected backup: $backup_file"

    local backup_path
    backup_path=$(download_backup "$backup_file")

    restore_database "$backup_path"

    # Cleanup
    rm -f "$backup_path"
    log_success "Restore complete!"
}

main "$@"