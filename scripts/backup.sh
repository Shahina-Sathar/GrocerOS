#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────────────────
# GrocerOS - Database Backup Script
# Supabase provides automated daily backups (free tier included).
# This script is for ON-DEMAND exports using Supabase direct connection.
# Usage: bash scripts/backup.sh
# Cron:  0 2 * * * /opt/groceros/scripts/backup.sh (optional — Supabase has auto-backups)
# ──────────────────────────────────────────────────────────────────────────────

set -euo pipefail

APP_DIR="/opt/groceros"
BACKUP_DIR="$APP_DIR/backups"
RETENTION_DAYS=7

cd "$APP_DIR"

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="$BACKUP_DIR/backup_$TIMESTAMP.sql.gz"

echo "============================================"
echo "  GrocerOS - Database Backup"
echo "============================================"

# ── 0. Load environment ──────────────────────────────────────────────────────
if [ ! -f .env.production ]; then
    echo "❌ .env.production not found. Cannot determine database URL."
    exit 1
fi

# Extract database URL from env file
DATABASE_URL=$(grep SUPABASE_DATABASE_URL .env.production | cut -d= -f2- | tr -d '"' | tr -d "'")

if [ -z "$DATABASE_URL" ] || echo "$DATABASE_URL" | grep -q "REPLACE_WITH"; then
    echo "❌ SUPABASE_DATABASE_URL not configured in .env.production"
    exit 1
fi

# ── 1. Create backup using pg_dump ───────────────────────────────────────────
echo "[1/3] Creating database backup from Supabase..."

# pg_dump needs libpq connection string; asyncpg format won't work
# Convert asyncpg:// to postgresql:// for pg_dump compatibility
PG_URL=$(echo "$DATABASE_URL" | sed 's/postgresql+asyncpg/postgresql/')

if command -v pg_dump &> /dev/null; then
    pg_dump "$PG_URL" | gzip > "$BACKUP_FILE"
    BACKUP_SIZE=$(du -h "$BACKUP_FILE" | cut -f1)
    echo "   Backup created: $BACKUP_FILE ($BACKUP_SIZE)"
else
    echo "   ⚠️  pg_dump not found. Install with: apt-get install postgresql-client"
    echo "   Skipping on-demand backup. Supabase daily auto-backups are still active."
    exit 0
fi

# ── 2. Cleanup old backups ──────────────────────────────────────────────────
echo "[2/3] Cleaning up backups older than $RETENTION_DAYS days..."
find "$BACKUP_DIR" -name "backup_*.sql.gz" -mtime "+$RETENTION_DAYS" -delete 2>/dev/null || true

# ── 3. Summary ──────────────────────────────────────────────────────────────
BACKUP_COUNT=$(find "$BACKUP_DIR" -name "backup_*.sql.gz" | wc -l)
TOTAL_SIZE=$(du -sh "$BACKUP_DIR" 2>/dev/null | cut -f1 || echo "0")

echo "[3/3] Backup summary:"
echo "   Total backups: $BACKUP_COUNT"
echo "   Total storage: $TOTAL_SIZE"

echo ""
echo "============================================"
echo "  Backup Complete!"
echo "============================================"
