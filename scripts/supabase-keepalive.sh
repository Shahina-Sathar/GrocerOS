#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────────────────
# GrocerOS - Supabase Keep-Alive
#
# Supabase free-tier projects are PAUSED after ~7 days of inactivity. This
# script runs a trivial query against the database once a day to keep the
# project active.
#
# Usage: bash scripts/supabase-keepalive.sh
# Cron:  0 3 * * * /opt/groceros/scripts/supabase-keepalive.sh
# ──────────────────────────────────────────────────────────────────────────────

set -euo pipefail

APP_DIR="/opt/groceros"
LOG="/var/log/groceros-supabase-keepalive.log"

cd "$APP_DIR"

# Load DB URL from production env file
if [ ! -f .env.production ]; then
    echo "$(date -u +'%Y-%m-%dT%H:%M:%SZ') ERROR: .env.production not found" >> "$LOG"
    exit 1
fi

DATABASE_URL="$(grep -E '^SUPABASE_DATABASE_URL=' .env.production | cut -d= -f2-)"
if [ -z "$DATABASE_URL" ]; then
    echo "$(date -u +'%Y-%m-%dT%H:%M:%SZ') ERROR: SUPABASE_DATABASE_URL not set" >> "$LOG"
    exit 1
fi

# Run a trivial query inside the backend container (has asyncpg + network).
# statement_cache_size=0 is required for the transaction pooler.
if docker compose -f docker-compose.prod.yml --env-file .env.production \
    exec -T backend python -c "
import asyncio, os
import asyncpg

async def main():
    url = os.environ['DATABASE_URL'].replace('postgresql+asyncpg://', 'postgresql://')
    conn = await asyncpg.connect(url, timeout=15, statement_cache_size=0)
    val = await conn.fetchval('SELECT 1')
    await conn.close()
    if val != 1:
        raise SystemExit('unexpected result')

asyncio.run(main())
"; then
    echo "$(date -u +'%Y-%m-%dT%H:%M:%SZ') OK: Supabase keep-alive query succeeded" >> "$LOG"
else
    echo "$(date -u +'%Y-%m-%dT%H:%M:%SZ') ERROR: Supabase keep-alive query failed" >> "$LOG"
    exit 1
fi
