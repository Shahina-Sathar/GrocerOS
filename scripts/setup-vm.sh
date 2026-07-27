#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────────────────
# GrocerOS - GCP VM Setup Script
# Run this ONCE after creating a GCP e2-micro instance (Ubuntu 22.04 LTS).
# Usage: sudo bash scripts/setup-vm.sh
# ──────────────────────────────────────────────────────────────────────────────

set -euo pipefail

# Must run as root
if [ "$EUID" -ne 0 ]; then
    echo "ERROR: This script must be run as root (sudo bash scripts/setup-vm.sh)"
    exit 1
fi

# Detect the non-root user who invoked sudo
ACTUAL_USER="${SUDO_USER:-$USER}"
if [ "$ACTUAL_USER" = "root" ]; then
    echo "ERROR: Could not detect a non-root user. Run with: sudo bash scripts/setup-vm.sh"
    exit 1
fi

echo "============================================"
echo "  GrocerOS - GCP VM Setup"
echo "  Detected user: $ACTUAL_USER"
echo "============================================"

# ── 1. Update system ─────────────────────────────────────────────────────────
echo "[1/7] Updating system packages..."
apt-get update -y && apt-get upgrade -y

# ── 2. Install dependencies ──────────────────────────────────────────────────
echo "[2/7] Installing Docker dependencies..."
apt-get install -y \
    ca-certificates \
    curl \
    gnupg \
    lsb-release

# Detect Debian/Ubuntu codename, fall back to bookworm for unsupported releases
RELEASE=$(lsb_release -cs)
case "$RELEASE" in
    jammy|noble|bookworm|bullseye)
        DOCKER_RELEASE="$RELEASE"
        ;;
    *)
        echo "   ⚠️  No official Docker repo for '$RELEASE', using 'bookworm' (Debian 12) instead."
        DOCKER_RELEASE="bookworm"
        ;;
esac

# Add Docker's official GPG key
mkdir -p /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/debian/gpg | \
    gpg --dearmor -o /etc/apt/keyrings/docker.gpg

# Add Docker repository (use debian path for Debian, ubuntu for Ubuntu)
if [ -f /etc/debian_version ]; then
    DOCKER_REPO="https://download.docker.com/linux/debian"
else
    DOCKER_REPO="https://download.docker.com/linux/ubuntu"
fi

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] \
  $DOCKER_REPO $DOCKER_RELEASE stable" | \
  tee /etc/apt/sources.list.d/docker.list > /dev/null

apt-get update -y
apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

# ── 3. Start and enable Docker ───────────────────────────────────────────────
echo "[3/7] Starting Docker..."
systemctl start docker
systemctl enable docker

# ── 4. Add user to docker group ──────────────────────────────────────────────
echo "[4/7] Configuring Docker permissions..."
usermod -aG docker "$ACTUAL_USER"

# ── 5. Configure firewall (GCP uses ufw, but GCP firewall rules also apply) ──
echo "[5/7] Configuring firewall..."
apt-get install -y ufw
ufw allow ssh
ufw allow 80/tcp
ufw allow 443/tcp
echo "y" | ufw enable
echo "   Note: Also ensure GCP firewall rules allow HTTP (80) and HTTPS (443)"

# ── 6. Install git and other tools ───────────────────────────────────────────
echo "[6/7] Installing additional tools..."
apt-get install -y git

# ── 7. Create application directories ────────────────────────────────────────
echo "[7/7] Creating application directories..."
APP_DIR="/opt/groceros"
mkdir -p "$APP_DIR"
mkdir -p "$APP_DIR/backups"
chown -R "$ACTUAL_USER:$ACTUAL_USER" "$APP_DIR"

# ── Done ─────────────────────────────────────────────────────────────────────
echo ""
echo "============================================"
echo "  Setup Complete!"
echo "============================================"
echo ""
echo "Next steps (run as $ACTUAL_USER):"
echo "  1. Re-login for docker group to take effect, or run: newgrp docker"
echo "  2. Clone the repository:"
echo "     cd /opt/groceros && git clone https://github.com/Shahina-Sathar/grocerOS.git ."
echo ""
echo "  3. Configure environment:"
echo "     cp .env.production.example .env.production"
echo "     nano .env.production  # Set SUPABASE_DATABASE_URL and SECRET_KEY"
echo ""
echo "  4. Deploy:"
echo "     bash scripts/deploy.sh"
echo ""
echo "  5. Set up daily backups (add to crontab):"
echo "     0 2 * * * /opt/groceros/scripts/backup.sh"
