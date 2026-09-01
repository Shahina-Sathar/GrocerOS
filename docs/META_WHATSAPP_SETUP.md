# Meta WhatsApp Commerce - Manual Setup Guide

**IMPORTANT**: This document contains **ONLY** the manual actions you must perform in Meta's platforms. It does NOT contain any application code or GrocerOS implementation details (those are in `META_GROCEROS_INTEGRATION.md`).

**Catalog ID (already created)**: `2056406215238982`

---

## Overview

To enable WhatsApp's native shopping cart for Greenland Supermarket, you must complete setup in these Meta platforms:

1. **Meta Business Portfolio** - Business identity
2. **Meta Commerce Manager** - Product catalog
3. **WhatsApp Business Account (WABA)** - Messaging + catalog linking
4. **Meta Developer Dashboard** - App + credentials + webhooks
5. **System Users** - API access tokens

---

## Step 1: Meta Business Portfolio (Business Manager)

**Purpose**: Central business identity. Already created for Greenland Supermarket.

### 1.1 Verify Business Portfolio
1. Navigate to [business.facebook.com](https://business.facebook.com)
2. Confirm your Business Portfolio is named **"Greenland Supermarket"**
3. Navigate to **Business Settings** (⚙️ gear icon)

### 1.2 What to Copy
- **Business ID** (numeric, e.g., `123456789012345`)
- This maps to `StoreWhatsAppConfig.business_account_id` in GrocerOS

### 1.3 Success State
- You see "Greenland Supermarket" in the top-left of Business Manager
- Business Settings shows your Business Portfolio ID

---

## Step 2: Meta Commerce Manager Catalog

**Purpose**: Store product information that appears in WhatsApp.

### 2.1 Create/Verify Catalog
1. Navigate to [business.facebook.com/commerce](https://business.facebook.com/commerce)
2. You should see catalog **"Catalogue_Products"**
3. Click on the catalog to open it

### 2.2 What to Copy
- **Catalog ID**: `2056406215238982` (from catalog URL)
- This maps to `StoreWhatsAppConfig.catalog_id` in GrocerOS

### 2.3 Connect to Facebook Page
1. In catalog settings, connect it to the **Greenland Supermarket** Facebook Page
2. This is required for WhatsApp commerce features

### 2.4 Success State
- Catalog shows connected to your Facebook Page
- Catalog ID `2056406215238982` is visible

---

## Step 3: WhatsApp Business Account (WABA)

**Purpose**: Manages your WhatsApp Business phone number.

### 3.1 Verify WhatsApp Business Account
1. Navigate to [business.facebook.com/wa/manage](https://business.facebook.com/wa/manage)
2. Confirm your phone number **+91 88912 27883** is registered
3. Confirm your phone number ID

### 3.2 What to Copy
- **WABA ID** (WhatsApp Business Account ID)
- **Phone Number ID** (numeric, e.g., `1301005069758010`)

These map to `StoreWhatsAppConfig.phone_number_id` and related fields.

### 3.3 Success State
- Phone number +91 88912 27883 is active in the WABA
- Display name "Greenland Supermarket" is approved

---

## Step 4: Connect Catalog to WhatsApp

**Purpose**: Link your product catalog to your WhatsApp Business number.

### 4.1 Connect Catalog
1. Navigate to **WhatsApp Manager** → **Account Tools** → **Catalog**
2. Click **Choose a Catalog**
3. Select **Catalogue_Products**
4. Click **Connect Catalog**

### 4.2 Enable Shopping Cart
1. After connecting the catalog, look for **Shopping Cart** settings
2. Toggle **Enable Shopping Cart** to **ON**
3. Toggle **Enable Catalog** to **ON**

### 4.3 Success State
- Catalog is connected to WhatsApp
- Cart icon appears on the WhatsApp business profile
- Customers can view the catalog by tapping the catalog icon

---

## Step 5: Meta Developer App

**Purpose**: Create a Meta App to get API credentials and configure webhooks.

### 5.1 Create App
1. Navigate to [developers.facebook.com](https://developers.facebook.com)
2. Click **My Apps** → **Create App**
3. Select **Business** as app type
4. Name: **GrocerOS WhatsApp Integration**
5. Connect it to the **Greenland Supermarket** Business Portfolio

### 5.2 Add WhatsApp Product
1. In the app dashboard, click **Add Product**
2. Select **WhatsApp**
3. Connect the **Greenland Supermarket** WABA

### 5.3 What to Copy
- **App ID** (numeric) → maps to `META_APP_ID` in GrocerOS env
- **App Secret** (alphanumeric) → maps to `META_APP_SECRET` in GrocerOS env

### 5.4 Success State
- App is created
- WhatsApp product is added
- App ID and App Secret are available

---

## Step 6: System User & Access Token

**Purpose**: Create a server-side access token for API calls.

### 6.1 Create System User
1. Navigate to **Business Settings** → **Users** → **System Users**
2. Click **Add**
3. Name: `GrocerOS Backend`
4. Role: **Admin** (full access)
5. Click **Create**

### 6.2 Assign Assets
1. Select the system user
2. Click **Add Assets**
3. Add:
   - **Business Portfolio**: Greenland Supermarket (Admin)
   - **WhatsApp Business Account**: (Full control)
   - **Apps**: GrocerOS WhatsApp Integration
   - **Catalog**: Catalogue_Products

### 6.3 Generate Token
1. Select the system user
2. Click **Generate New Token**
3. Select the **GrocerOS WhatsApp Integration** app
4. Set expiry (recommend: **Never expires** for production)
5. Copy the token → this is the `access_token` for `StoreWhatsAppConfig`

### 6.4 Success State
- System user exists with Admin role
- Token is generated and saved securely
- **NEVER share this token** - store it in GrocerOS database

---

## Step 7: Configure Webhook

**Purpose**: Receive order/message events from WhatsApp.

### 7.1 Find Webhook Settings
1. Navigate to **Meta Developer Dashboard** → Your App
2. Click **WhatsApp** → **Configuration**
3. Scroll to **Webhook** section
4. Click **Edit**

### 7.2 Configure Webhook
| Field | Value |
|-------|-------|
| **Callback URL** | `https://YOUR-DOMAIN/api/v1/whatsapp/webhook` |
| **Verify Token** | (The `verify_token` from `StoreWhatsAppConfig`) |

### 7.3 Subscribe to Fields
After verification, subscribe to:
- ✅ `messages` (required for order webhooks)

### 7.4 Success State
- Webhook shows "Verified" status
- Green checkmark next to Callback URL
- `messages` field is subscribed

### Common Errors
| Error | Cause | Fix |
|-------|-------|-----|
| 404 | Wrong URL path | Ensure full path `/api/v1/whatsapp/webhook` |
| 403 | Verify token mismatch | Ensure token matches `StoreWhatsAppConfig.verify_token` |
| Timeout | Server not running | Ensure backend is running and accessible via HTTPS |

---

## Step 8: Required Permissions

**Purpose**: Ensure the access token has the right permissions for catalog + WhatsApp operations.

### 8.1 Review App Permissions
1. Go to **Meta Developer Dashboard** → App
2. Click **App Review** → **Permissions and Features**
3. Ensure these permissions are granted:
   - `catalog_management` - Read/write product catalog
   - `whatsapp_business_messaging` - Send/receive messages
   - `whatsapp_business_management` - Manage WhatsApp settings
   - `pages_read_engagement` - Read page data
   - `pages_manage_metadata` - Manage page metadata

### 8.2 Success State
- All required permissions show as **"Granted"**

---

## Step 9: Verify End-to-End Setup

### 9.1 Checklist
- [ ] Business Portfolio "Greenland Supermarket" exists
- [ ] Catalog "Catalogue_Products" exists with ID `2056406215238982`
- [ ] Catalog connected to WhatsApp Business number
- [ ] Shopping Cart enabled
- [ ] WhatsApp Business number +91 88912 27883 active
- [ ] Meta App created
- [ ] System user token generated
- [ ] Webhook configured and verified
- [ ] `messages` field subscribed
- [ ] Required permissions granted

### 9.2 Test Flow
1. Open WhatsApp on your phone
2. Open the chat with **Greenland Supermarket** business number
3. Tap the **catalog icon** (🏪) at the bottom
4. Verify products are visible (if you've added any)
5. Add multiple products to cart
6. Verify cart shows multiple items with +/- controls
7. Submit order
8. Check that your webhook receives the order

---

## Credentials Summary

### Values Already Stored in GrocerOS Database
| Credential | Value | Where Stored |
|------------|-------|--------------|
| Phone Number ID | `1301005069758010` | `StoreWhatsAppConfig.phone_number_id` |
| Business Account ID | (your WABA ID) | `StoreWhatsAppConfig.business_account_id` |
| Access Token | (system user token) | `StoreWhatsAppConfig.access_token` (encrypted) |
| Verify Token | (random string) | `StoreWhatsAppConfig.verify_token` |
| Catalog ID | `2056406215238982` | `StoreWhatsAppConfig.catalog_id` |

### Values Needed in GrocerOS Environment
| Credential | Where to Find | Env Variable |
|------------|---------------|--------------|
| App ID | Meta Developer Dashboard | `META_APP_ID` |
| App Secret | Meta Developer Dashboard | `META_APP_SECRET` |

---

## Troubleshooting

### Catalog not showing in WhatsApp
- Ensure catalog is connected to WhatsApp in **WhatsApp Manager** → **Account Tools** → **Catalog**
- Ensure catalog has at least one product
- Wait 5-10 minutes for changes to propagate

### Shopping cart not appearing
- Ensure **Shopping Cart** is enabled in WhatsApp Manager
- Ensure catalog is connected
- Ensure phone number is verified

### Webhook verification fails
- Ensure full URL path: `/api/v1/whatsapp/webhook`
- Ensure verify token matches `StoreWhatsAppConfig.verify_token`
- Ensure server is accessible via HTTPS (not HTTP)

### Order webhook not received
- Ensure `messages` field is subscribed
- Check webhook logs in Meta Developer Dashboard
- Ensure backend is running

---

**Document Version**: 1.0  
**Last Updated**: 2026-08-11  
**Business**: Greenland Supermarket  
**Catalog ID**: `2056406215238982`
