# Cloudflare Setup Guide

## Overview
Protect your GrocerOS site with Cloudflare's free WAF, SSL, and DDoS protection.

**Domain:** `groceros.koroth.xyz`  
**Cost:** Free (Cloudflare Free Plan)

---

## Step 1: Sign Up for Cloudflare

1. Go to https://dash.cloudflare.com/sign-up
2. Create an account with your email
3. Choose the **Free** plan

---

## Step 2: Add Your Domain

1. Click **"Add a site"**
2. Enter: `koroth.xyz`
3. Click **"Continue"**
4. Select **Free** plan → **Continue**

> ⚠️ If `koroth.xyz` is already managed by Cloudflare (e.g., for other subdomains), skip to Step 4.

---

## Step 3: Update Nameservers

Cloudflare will show you **2 nameservers** (e.g., `alice.ns.cloudflare.com` and `bob.ns.cloudflare.com`).

1. Log in to your domain registrar (e.g., Namecheap, GoDaddy, Google Domains)
2. Find **DNS Settings** or **Nameserver Settings**
3. Replace existing nameservers with Cloudflare's nameservers
4. Save changes
5. Click **"Done, check nameservers"** on Cloudflare

> ⚠️ DNS propagation can take **up to 24 hours** (usually 30-60 minutes). Cloudflare will email you when it's complete.

---

## Step 4: Configure DNS Record

Once your domain is active on Cloudflare:

1. Go to **DNS** → **Records**
2. Click **"Add record"**
3. Configure:

| Field | Value |
|-------|-------|
| Type | `A` |
| Name | `groceros` |
| IPv4 address | `<YOUR_ORACLE_VM_IP>` |
| Proxy status | ✅ **Proxied** (orange cloud) |
| TTL | Auto |

4. Click **"Save"**

> 💡 You can add this DNS record **before** the VM is ready. Just enter a placeholder IP like `1.2.3.4` and update it later.

---

## Step 5: Configure SSL/TLS

1. Go to **SSL/TLS** → **Overview**
2. Set SSL/TLS encryption mode to:

| Mode | When to Use |
|------|-------------|
| **Full (Strict)** | ✅ Use this (Cloudflare validates certificate) |
| **Full** | Only if Strict mode causes errors |
| **Flexible** | ❌ Never use this |

3. Scroll down to **"Edge Certificates"**:
   - ✅ **Always Use HTTPS**: ON
   - ✅ **HTTP Strict Transport Security (HSTS)**: Enable
   - ✅ **Minimum TLS Version**: 1.2
   - ✅ **Automatic HTTPS Rewrites**: ON

---

## Step 6: Security Settings

### Security Level
1. Go to **Security** → **Settings**
2. Set **Security Level** to **Medium**
   - Low: Challenge only most threatening visitors
   - **Medium: Challenge moderate threat visitors** ← Recommended
   - High: Challenge all visitors that have exhibited threatening behavior

### WAF (Web Application Firewall)
1. Go to **Security** → **WAF**
2. Ensure **Managed Rules** are enabled (they are by default on Free plan)
3. This automatically blocks:
   - SQL injection attempts
   - Cross-site scripting (XSS)
   - Common exploits (Shellshock, Log4j, etc.)
   - File inclusion attacks

### Bot Fight Mode
1. Go to **Security** → **Bots**
2. Enable **Bot Fight Mode** (free)

---

## Step 7: Speed Optimization (Optional)

1. Go to **Speed** → **Optimization**
2. Enable:
   - ✅ **Auto Minify**: JavaScript, CSS, HTML
   - ✅ **Brotli**: ON
   - ✅ **Early Hints**: ON

---

## Step 8: Caching Rules

1. Go to **Caching** → **Configuration**
2. Set **Caching Level** to **Standard**
3. Set **Browser Cache TTL** to **4 hours**

### Page Rules (Optional)
Create a page rule for static assets:
1. Go to **Rules** → **Page Rules**
2. Create rule:

| URL Pattern | Setting | Value |
|-------------|---------|-------|
| `groceros.koroth.xyz/assets/*` | Cache Level | Cache Everything |
| `groceros.koroth.xyz/assets/*` | Edge Cache TTL | 30 days |

---

## Step 9: Verify Everything Works

After all setup is complete and your VM is running:

1. Visit **https://groceros.koroth.xyz**
2. Check:
   - ✅ URL shows `https://` (not http)
   - ✅ Green lock icon in browser
   - ✅ Login page loads
   - ✅ PWA can be installed
   - ✅ API calls work (check browser DevTools Network tab)

3. Test SSL: https://www.ssllabs.com/ssltest/analyze.html?d=groceros.koroth.xyz
   - Should get A+ rating

4. Test WAF: Try visiting `https://groceros.koroth.xyz/?test=<script>alert(1)</script>`
   - Should return Cloudflare challenge or block

---

## Troubleshooting

| Issue | Solution |
|-------|----------|
| **"DNS not propagating"** | Wait up to 24 hours. Check at https://www.whatsmydns.net |
| **"SSL certificate error"** | Wait 15 min for Cloudflare to issue certificate. Check SSL/TLS mode is "Full (Strict)" |
| **"Too many redirects"** | Check SSL/TLS → Always Use HTTPS is NOT causing a redirect loop with Nginx |
| **"502 Bad Gateway"** | VM is down or not accessible. Check Oracle VM is running |
| **"Origin not reachable"** | Check firewall inbound rules on Oracle (port 80/443 must be open) |
| **"Site loads but API fails"** | Check Nginx is proxying /api correctly. Test `curl http://localhost/api/v1/analytics/config` on VM |
| **"Mixed content warning"** | Frontend is loading resources over HTTP. Check all API calls use relative URLs (/api/v1) not absolute URLs |

---

## Pro Tips

1. **Hide your origin IP**: Only allow Cloudflare IPs to access your VM:
   ```bash
   # On Oracle VM, add to security list: only allow Cloudflare IP ranges
   # Cloudflare IP ranges: https://www.cloudflare.com/ips/
   ```
   This prevents attackers from bypassing Cloudflare and hitting your VM directly.

2. **Monitor attacks**: Go to **Security** → **Events** to see blocked attacks

3. **Analytics**: Go to **Analytics** → **Web Analytics** for traffic insights

4. **Email routing (optional)**: If you want `orders@groceros.koroth.xyz` email, use Cloudflare Email Routing (free)
