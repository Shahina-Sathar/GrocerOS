#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────────────────
# GrocerOS - Database Backup Script
# Creates a compressed PostgreSQL dump and manages retention.
# Usage: bash scripts/backup.sh
# Cron:  0 2 * * * /opt/groceros/scripts/backup.sh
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

# ── 1. Create backup ────────────────────────────────────────────────────────
echo "[1/3] Creating database backup..."
docker compose -f docker-compose.prod.yml exec -T db \
    pg_dump -U groceros -d groceros | gzip > "$BACKUP_FILE"

BACKUP_SIZE=$(du -h "$BACKUP_FILE" | cut -f1)
echo "   Backup created: $BACKUP_FILE ($BACKUP_SIZE)"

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
