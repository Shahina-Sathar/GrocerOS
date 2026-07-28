# ─── GrocerOS: Development & Deployment Commands ───────────────────────────────

.PHONY: dev prod deploy clean logs status

# ── Local Development ─────────────────────────────────────────────────────────

dev:     ## Start local development (PostgreSQL + hot reload)
	docker compose up

dev-build: ## Rebuild and start local development
	docker compose up --build

# ── Production ─────────────────────────────────────────────────────────────────

prod:    ## Build and start production (uses Supabase)
	docker compose -f docker-compose.prod.yml --env-file .env.production up -d --build

prod-up: ## Start production without rebuilding
	docker compose -f docker-compose.prod.yml --env-file .env.production up -d

prod-down: ## Stop production containers
	docker compose -f docker-compose.prod.yml down

# ── Deploy to GCP VM ──────────────────────────────────────────────────────────

deploy:  ## Pull latest code on GCP VM and redeploy
	@echo "1. Commit and push your changes first"
	@echo "2. Then on the VM: cd /opt/groceros && git pull origin main && sudo bash scripts/deploy.sh"

# ── Utilities ──────────────────────────────────────────────────────────────────

logs:    ## View production logs
	docker compose -f docker-compose.prod.yml logs -f

status:  ## Show running containers
	@echo "=== Local ==="
	@docker compose ps 2>/dev/null || echo "(not running)"
	@echo ""
	@echo "=== Production ==="
	@docker compose -f docker-compose.prod.yml ps 2>/dev/null || echo "(not running)"

clean:   ## Stop all containers and remove volumes
	docker compose down -v
	docker compose -f docker-compose.prod.yml down

help:    ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-15s\033[0m %s\n", $$1, $$2}'
