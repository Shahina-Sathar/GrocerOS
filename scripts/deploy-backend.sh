#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────────────────
# GrocerOS - deploy a new backend image on the VM (the VM's side of a deploy).
#
# The VM runs only the backend; both web apps are Cloudflare Workers
# (`npm run deploy` in frontend/ and storefront/). So a backend image is the
# only thing that ever ships here.
#
# From your machine:
#   1. docker build -f backend/Dockerfile.prod \
#        -t ghcr.io/shahina-sathar/groceros/groceros-backend:latest backend
#   2. docker save ghcr.io/shahina-sathar/groceros/groceros-backend:latest \
#        | gzip -1 > backend.tar.gz
#   3. gcloud compute scp backend.tar.gz scripts/deploy-backend.sh \
#        groceros:/tmp/ --zone us-west1-c
#   4. gcloud compute ssh groceros --zone us-west1-c \
#        --command 'bash /tmp/deploy-backend.sh'
#
# Why it is written this way: on 2026-09-24 a deploy run as one long inline
# SSH command, with its output piped through `tail`, wedged this 1GB VM for
# three hours and printed nothing while it did. So every step that can hang
# has a time limit, output appears as it happens, the database is migrated
# while the old backend keeps serving, and a failed health check puts the
# previous image straight back.
# ──────────────────────────────────────────────────────────────────────────────
set -euo pipefail
cd /opt/groceros
COMPOSE="sudo docker compose -f docker-compose.prod.yml --env-file .env.production"
IMAGE=ghcr.io/shahina-sathar/groceros/groceros-backend
API=http://127.0.0.1:8000

rollback() {
  echo "!! ROLLING BACK to the previous image"
  sudo docker tag "$IMAGE:previous" "$IMAGE:latest"
  $COMPOSE up -d
  exit 1
}

echo "== 0. checkout and memory =="
git log --oneline -1
free -m

echo "== 1. keep the running image as :previous, for rollback =="
PREV=$(sudo docker inspect groceros-backend-1 --format '{{.Image}}')
sudo docker tag "$PREV" "$IMAGE:previous"
echo "previous = $PREV"

echo "== 2. load the new image =="
timeout 600 sudo docker load -i /tmp/backend.tar.gz
rm -f /tmp/backend.tar.gz
free -m

echo "== 3. migrate (old backend keeps serving meanwhile) =="
# Only ever nullable column adds and indexes so far, which Postgres does
# without rewriting the table; the running old code ignores the new columns.
if ! timeout 120 $COMPOSE run --rm -T backend alembic upgrade head; then
  echo "!! migration failed or timed out - old backend still serving"
  sudo docker tag "$IMAGE:previous" "$IMAGE:latest"
  exit 1
fi
timeout 60 $COMPOSE run --rm -T backend alembic current

echo "== 4. switch to the new backend =="
$COMPOSE up -d
for i in $(seq 1 30); do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "$API/health" || true)
  [ "$code" = "200" ] && break
  sleep 3
done
echo "health -> $code"
[ "$code" = "200" ] || rollback

echo "== 5. the new fields are live =="
# Each check names a field or route that a *previous* deploy added, and a new
# one is appended whenever something ships. The point is to catch an image that
# starts and answers /health while serving the wrong code - which a plain health
# check cannot tell apart from a good deploy.
check() {
  local label="$1" url="$2" needle="$3"
  if ! curl -sS --max-time 20 "$url" | grep -q "$needle"; then
    echo "!! $label"
    rollback
  fi
  echo "ok: $label"
}

check "/products carries variant_group" \
  "$API/api/v1/storefront/greenland/products" '"variant_group"'
# The money page reads Cashfree live; this is its only route.
check "/money/overview is mounted" "$API/openapi.json" '"/api/v1/money/overview"'
# Order progress: the public order payload must carry the fulfilment stages, or
# the storefront's tracking page has nothing to show.
check "the public order payload carries its timeline" \
  "$API/openapi.json" '"delivery_status_label"'
check "the order timeline step schema is published" \
  "$API/openapi.json" 'OrderTimelineStep'
# Customers are shown a generated code instead of the sale's primary key. This
# field is how the admin can still match one, so its presence proves the image
# carries the change rather than merely starting.
check "orders carry a customer-facing reference" \
  "$API/openapi.json" '"public_reference"'

$COMPOSE ps

free -m
echo "== DONE =="
