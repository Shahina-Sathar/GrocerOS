#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────────────────
# GrocerOS - Deployment Script
# Pulls latest code, builds, starts services (Supabase is the remote DB).
# Usage: bash scripts/deploy.sh
# ──────────────────────────────────────────────────────────────────────────────

set -euo pipefail

APP_DIR="/opt/groceros"
cd "$APP_DIR"

echo "============================================"
echo "  GrocerOS - Deployment"
echo "============================================"

# ── 1. Pull latest code ──────────────────────────────────────────────────────
echo "[1/5] Pulling latest code..."
if [ "$EUID" -eq 0 ] && ! git config --global --get safe.directory "$APP_DIR" > /dev/null 2>&1; then
    git config --global --add safe.directory "$APP_DIR"
fi
git pull origin main 2>/dev/null || echo "   ⚠️  git pull failed. Pull manually: cd $APP_DIR && git pull origin main"

# ── 2. Generate .env.production if missing ───────────────────────────────────
if [ ! -f .env.production ]; then
    echo "[2/5] Generating environment file..."
    cp .env.production.example .env.production

    # Generate secure SECRET_KEY if not set
    if grep -q "REPLACE_WITH_64_CHAR_RANDOM_STRING" .env.production; then
        SECRET_KEY=$(openssl rand -hex 32)
        sed -i "s/REPLACE_WITH_64_CHAR_RANDOM_STRING/$SECRET_KEY/" .env.production
        echo "   Generated SECRET_KEY"
    fi

    echo "   ⚠️  You MUST edit .env.production and set SUPABASE_DATABASE_URL!"
    echo "   Get it from: Supabase Dashboard > Project Settings > Database > Connection String"
    echo "   Use the 'Session pooler' connection string (port 6543)."
    exit 1
else
    echo "[2/5] Environment file exists."
fi

# Ensure SUPABASE_DATABASE_URL is set
if grep -q "REPLACE_WITH_SUPABASE_CONNECTION_STRING" .env.production; then
    echo "   ❌ SUPABASE_DATABASE_URL is not set in .env.production!"
    echo "   Edit the file and set it before deploying."
    exit 1
fi

# ── 3. Prepare images ────────────────────────────────────────────────────────
# Images are built and pushed to GHCR by GitHub Actions (build-images.yml), so
# the e2-micro never has to compile. BUILD_IMAGES=1 forces an on-VM build
# (slow; only for emergencies when GHCR is unavailable).
if [ "${BUILD_IMAGES:-0}" = "1" ]; then
    echo "[3/6] Building Docker images on the VM (slow on e2-micro)..."
    docker compose -f docker-compose.prod.yml --env-file .env.production build --pull
else
    echo "[3/6] Using pre-built images (loaded via docker save/load or pulled from GHCR)..."
    docker compose -f docker-compose.prod.yml --env-file .env.production pull --ignore-pull-failures 2>/dev/null || true
fi

# ── 4. Run database migrations ───────────────────────────────────────────────
echo "[4/6] Running database migrations (alembic upgrade head)..."
if docker compose -f docker-compose.prod.yml --env-file .env.production run --rm --no-deps backend alembic upgrade head; then
    echo "   ✅ Migrations applied."
else
    echo "   ❌ Migrations failed. Fix the schema issue before starting services."
    exit 1
fi

# ── 5. Start services ────────────────────────────────────────────────────────
echo "[5/6] Starting services..."
docker compose -f docker-compose.prod.yml --env-file .env.production up -d

# ── 6. Verify health ─────────────────────────────────────────────────────────
echo "[6/6] Verifying deployment..."
sleep 5

HEALTH=$(curl -s -o /dev/null -w "%{http_code}" http://localhost/health || echo "000")
if [ "$HEALTH" = "200" ]; then
    echo "   ✅ Health check passed!"
else
    echo "   ⚠️  Health check returned: $HEALTH"
    echo "   Check logs: docker compose -f docker-compose.prod.yml logs backend"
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
echo "Access your app at: https://millx.in"
echo ""
echo "Useful commands:"
echo "  docker compose -f docker-compose.prod.yml logs -f    # View logs"
echo "  docker compose -f docker-compose.prod.yml ps          # Service status"
echo "  bash scripts/backup.sh                                # Manual backup"
