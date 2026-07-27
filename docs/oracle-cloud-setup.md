# Oracle Cloud Free Tier VM Setup Guide

## Overview
Create an always-free ARM VM on Oracle Cloud to host GrocerOS.

**Total cost:** $0/month forever  
**Resources:** 4 OCPU, 24GB RAM, 200GB storage (ARM Ampere A1)

---

## Step 1: Sign Up

1. Go to https://signup.cloud.oracle.com
2. Fill in your details **exactly** as they appear on your credit card:
   - Full legal name (no abbreviations)
   - Exact billing address from your card statement
   - Valid mobile number (not VoIP)
3. Choose region: **India West (Mumbai)** or closest available
4. Use a **Gmail/Outlook** email (not work/alias)
5. **BEFORE clicking submit:**
   - Turn OFF VPN completely
   - Use Chrome Incognito Mode (CTRL+Shift+N)
   - Disable ad-blockers

> ⚠️ **Common rejection causes:**
> - VPN/Proxy detected → Oracle blocks signup
> - Address doesn't match credit card → Use exact billing address
> - Phone is VoIP/Virtual → Use a real mobile number
> - Prepaid card → Use a real credit/debit card

---

## Step 2: Create VM Instance

1. Login to https://cloud.oracle.com
2. Hamburger menu → **Compute** → **Instances**
3. Click **"Create instance"**

### Instance Configuration

| Field | Value |
|-------|-------|
| Name | `groceros-prod` |
| Create in compartment | (default) |

### Image and Shape

| Field | Value |
|-------|-------|
| Image | **Oracle Linux 9** (click "Change image") |
| Shape | **Ampere** → **VM.Standard.A1.Flex** (click "Change shape") |

> ⚠️ If Mumbai has no capacity, try:
> - Hyderabad (AP-Hyderabad-1)
> - Singapore (AP-Singapore-1)
> - Wait until late night IST and retry

### Shape Configuration

| Field | Value |
|-------|-------|
| Number of OCPUs | `2` (use up to 4 for free) |
| Amount of memory (GB) | `12` (6GB per OCPU, auto-calculated) |

> 💡 Even 2 OCPU with 12GB RAM is more than enough for GrocerOS.

### Boot Volume

| Field | Value |
|-------|-------|
| Boot volume size | Leave default (check "Specify a custom boot volume size" → set to 200GB if you want) |

### Add SSH Keys

| Option | Action |
|--------|--------|
| **Generate a key pair for me** | Select this ✅ |

> ⚠️ **CRITICAL:** Oracle will prompt you to download 2 files:
> - `ssh-key-YYYY-MM-DD.key` → **Save this!** (private key)
> - `ssh-key-YYYY-MM-DD.key.pub` → Public key (kept on server)
>
> **Save the `.key` file to `~/Downloads/` or `~/.ssh/`**

### Boot Volume

Leave encryption default.

4. Click **"Create"**

---

## Step 3: Wait for Provisioning

The instance takes 1-2 minutes. Status changes:
- **Provisioning** → **Starting** → **Running**

---

## Step 4: Configure Firewall (Security List)

1. On your instance page, find the **"Primary VNIC"** section
2. Click the **"Subnet: public subnet"** link
3. Click **"Security Lists"** tab
4. Click the default security list (e.g., "Default Security List")
5. Click **"Add Ingress Rules"**

Add these rules:

| Source Type | Source CIDR | IP Protocol | Destination Port Range | Description |
|-------------|-------------|-------------|----------------------|-------------|
| CIDR | `0.0.0.0/0` | TCP | `22` | SSH Access |
| CIDR | `0.0.0.0/0` | TCP | `80` | HTTP Web Server |
| CIDR | `0.0.0.0/0` | TCP | `443` | HTTPS Web Server |

6. Click **"Add Ingress Rules"**

---

## Step 5: Get Public IP

On your instance detail page, find **"Public IP address"**. Copy it.

---

## Step 6: SSH into the VM

On your local machine:

```bash
# Set correct permissions
chmod 600 ~/Downloads/ssh-key-*.key

# SSH into VM
ssh -i ~/Downloads/ssh-key-*.key opc@<PUBLIC_IP>
```

You should see:
```
[opc@groceros-prod ~]$
```

> **Troubleshooting:**
> - "Permission denied": Check the key path is correct
> - "Connection refused": Firewall not configured (Step 4)
> - "Connection timed out": Wrong IP or Oracle firewall blocking

---

## Step 7: Clone and Setup

```bash
# Create app directory
sudo mkdir -p /opt/groceros
sudo chown opc:opc /opt/groceros

# Clone your repo
cd /opt/groceros
git clone https://github.com/Shahina-Sathar/grocerOS.git .

# Run setup script (installs Docker, configures firewall, etc.)
sudo bash scripts/setup-vm.sh
```

---

## Step 8: Deploy the Application

```bash
cd /opt/groceros

# One-command deploy:
# - Generates secure passwords
# - Builds Docker images
# - Runs database migrations
# - Starts all services
bash scripts/deploy.sh
```

First deploy takes 3-5 minutes to build Docker images.

---

## Step 9: Set Up Daily Backups

```bash
# Add backup cron job (runs at 2 AM daily)
(crontab -l 2>/dev/null; echo "0 2 * * * /opt/groceros/scripts/backup.sh") | crontab -
```

---

## Step 10: Verify Deployment

```bash
# Check all containers are running
docker compose -f docker-compose.prod.yml ps

# Health check
curl http://localhost/health
# Expected: {"status":"ok"}

# Test API
curl http://localhost/api/v1/analytics/config
```

---

## Useful Commands

```bash
# View logs
docker compose -f docker-compose.prod.yml logs -f

# View specific service logs
docker compose -f docker-compose.prod.yml logs -f backend

# Restart all services
docker compose -f docker-compose.prod.yml restart

# Restart a specific service
docker compose -f docker-compose.prod.yml restart backend

# Stop everything
docker compose -f docker-compose.prod.yml down

# Update and redeploy
cd /opt/groceros
git pull origin main
bash scripts/deploy.sh

# Manual backup
bash scripts/backup.sh

# Restore from backup
bash scripts/restore.sh /opt/groceros/backups/backup_20260101_020000.sql.gz

# Check disk space
df -h

# Check memory usage
free -h
```

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| **Docker not found** | Run `sudo dnf install -y docker` |
| **Permission denied with Docker** | Run `newgrp docker` or re-login |
| **Port 80 already in use** | Check `sudo lsof -i :80` |
| **Database connection refused** | Check `docker compose ps` — db may still be starting |
| **502 Bad Gateway** | Backend not running: `docker compose logs backend` |
| **Migration fails** | Check backend logs: `docker compose logs backend` |
| **Disk full** | Clean old Docker images: `docker system prune -a` |
