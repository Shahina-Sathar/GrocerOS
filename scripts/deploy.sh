#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────────────────
# GrocerOS - Deployment Script
# Pulls latest code, builds, migrates DB, and starts services.
# Usage: bash scripts/deploy.sh
# ──────────────────────────────────────────────────────────────────────────────

set -euo pipefail

APP_DIR="/opt/groceros"
cd "$APP_DIR"

echo "============================================"
echo "  GrocerOS - Deployment"
echo "============================================"

# ── 1. Pull latest code ──────────────────────────────────────────────────────
echo "[1/6] Pulling latest code..."
git pull origin main

# ── 2. Generate .env.production if missing ───────────────────────────────────
if [ ! -f .env.production ]; then
    echo "[2/6] Generating environment file..."
    cp .env.production.example .env.production

    # Generate secure passwords if not set
    if grep -q "REPLACE_WITH_SECURE_PASSWORD" .env.production; then
        POSTGRES_PASSWORD=$(openssl rand -base64 32)
        sed -i "s/REPLACE_WITH_SECURE_PASSWORD/$POSTGRES_PASSWORD/" .env.production
        echo "   Generated POSTGRES_PASSWORD"
    fi

    if grep -q "REPLACE_WITH_64_CHAR_RANDOM_STRING" .env.production; then
        SECRET_KEY=$(openssl rand -hex 32)
        sed -i "s/REPLACE_WITH_64_CHAR_RANDOM_STRING/$SECRET_KEY/" .env.production
        echo "   Generated SECRET_KEY"
    fi
else
    echo "[2/6] Environment file exists, skipping generation."
fi

# ── 3. Build images ──────────────────────────────────────────────────────────
echo "[3/6] Building Docker images..."
docker compose -f docker-compose.prod.yml --env-file .env.production build --pull

# ── 4. Start services ────────────────────────────────────────────────────────
echo "[4/6] Starting services..."
docker compose -f docker-compose.prod.yml --env-file .env.production up -d

# ── 5. Wait for database and run migrations ──────────────────────────────────
echo "[5/6] Waiting for database to be ready..."
sleep 5

echo "   Running database migrations..."
docker compose -f docker-compose.prod.yml exec -T backend alembic upgrade head || true

# ── 6. Verify health ─────────────────────────────────────────────────────────
echo "[6/6] Verifying deployment..."
sleep 3

HEALTH=$(curl -s -o /dev/null -w "%{http_code}" http://localhost/health || echo "000")
if [ "$HEALTH" = "200" ]; then
    echo "   ✅ Health check passed!"
else
    echo "   ⚠️  Health check returned: $HEALTH"
    echo "   Services may need a moment to start."
fi

# ── Status ───────────────────────────────────────────────────────────────────
echo ""
echo "============================================"
echo "  Deployment Complete!"
echo "============================================"
echo ""
echo "Service status:"
docker compose -f docker-compose.prod.yml ps
echo ""
echo "Access your app at: https://groceros.koroth.xyz"
echo ""
echo "Useful commands:"
echo "  docker compose -f docker-compose.prod.yml logs -f    # View logs"
echo "  docker compose -f docker-compose.prod.yml ps          # Service status"
echo "  bash scripts/backup.sh                                # Manual backup"
