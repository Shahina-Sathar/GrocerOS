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
# Adds two nullable columns and an index; the running old code ignores them.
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
if ! curl -sS --max-time 20 "$API/api/v1/storefront/greenland/products" | grep -q '"variant_group"'; then
  echo "!! /products does not carry variant_group"
  rollback
fi
echo "/products carries variant_group: yes"
$COMPOSE ps

free -m
echo "== DONE =="
