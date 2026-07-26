#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────────────────
# GrocerOS - Oracle VM Setup Script
# Run this once after creating the Oracle Cloud VM instance.
# Usage: sudo bash scripts/setup-vm.sh
# ──────────────────────────────────────────────────────────────────────────────

set -euo pipefail

echo "============================================"
echo "  GrocerOS - Oracle VM Setup"
echo "============================================"

# ── 1. Update system ─────────────────────────────────────────────────────────
echo "[1/7] Updating system packages..."
dnf update -y

# ── 2. Install Docker ────────────────────────────────────────────────────────
echo "[2/7] Installing Docker..."
dnf install -y docker

# Start and enable Docker
systemctl start docker
systemctl enable docker

# ── 3. Install Docker Compose plugin ────────────────────────────────────────
echo "[3/7] Installing Docker Compose..."
dnf install -y docker-compose-plugin

# ── 4. Add current user to docker group ─────────────────────────────────────
echo "[4/7] Configuring Docker permissions..."
usermod -aG docker opc

# ── 5. Configure firewall ────────────────────────────────────────────────────
echo "[5/7] Configuring firewall..."
# Oracle Linux uses firewalld by default
firewall-cmd --permanent --add-service=ssh
firewall-cmd --permanent --add-service=http
firewall-cmd --permanent --add-service=https
firewall-cmd --reload

# ── 6. Create directories ────────────────────────────────────────────────────
echo "[6/7] Creating application directories..."
APP_DIR="/opt/groceros"
mkdir -p "$APP_DIR"
mkdir -p "$APP_DIR/backups"
chown -R opc:opc "$APP_DIR"

# ── 7. Install git (needed for deployment) ──────────────────────────────────
echo "[7/7] Installing additional tools..."
dnf install -y git

# ── Done ─────────────────────────────────────────────────────────────────────
echo ""
echo "============================================"
echo "  Setup Complete!"
echo "============================================"
echo ""
echo "Next steps:"
echo "  1. Clone the repository:"
echo "     cd /opt/groceros && git clone <repo-url> ."
echo ""
echo "  2. Configure environment:"
echo "     cp .env.production.example .env.production"
echo "     nano .env.production  # Set POSTGRES_PASSWORD and SECRET_KEY"
echo ""
echo "  3. Deploy:"
echo "     bash scripts/deploy.sh"
echo ""
echo "  4. Set up daily backups (add to crontab):"
echo "     0 2 * * * /opt/groceros/scripts/backup.sh"
