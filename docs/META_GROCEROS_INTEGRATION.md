# Meta & GrocerOS Integration - Technical Documentation

**Last Updated**: 2026-08-11  
**Business**: Greenland Supermarket  
**Catalog ID**: `2056406215238982`

---

## 1. Architecture

### Data Flow

```
STORE OWNER
    │
    ▼
GROCEROS (Operational System)
    │
    ▼
SUPABASE (Database - Source of Truth)
    │
    ▼
META COMMERCE MANAGER (Catalog - Distribution Layer)
    │
    ▼
WHATSAPP (Customer Shopping Interface)
    │
    ▼
CUSTOMER ORDER (Native Cart)
    │
    ▼
ORDER WEBHOOK
    │
    ▼
GROCEROS (Validate + Create Order)
    │
    ▼
SUPABASE (Sale + Reduced Inventory)
```

### Responsibility Matrix

| System | Responsibility |
|--------|---------------|
| **GrocerOS** | Operational system - manage products, inventory, prices, orders |
| **Supabase** | Source of truth - products, inventory, prices, orders, customers |
| **Meta Commerce Manager** | Distribution layer - product catalog, inventory mirror |
| **WhatsApp** | Customer interface - native catalog, cart, order submission |

---

## 2. Product Synchronization

### 2.1 Field Mapping

| Meta Field | GrocerOS Source | Notes |
|------------|----------------|-------|
| `id` | `Product.whatsapp_retailer_id` or `f"PROD-{Product.id}"` | Stable external identifier |
| `name` | `Product.name` | Truncate to 150 chars |
| `description` | `Product.clearance_description` or `Product.name` | Truncate to 5000 chars |
| `availability` | `"in stock"` if `Inventory.current_stock > 0` else `"out of stock"` | |
| `condition` | `"new"` (hardcoded) | Grocery products always new |
| `price` | `int(Product.selling_price * 100)` | Convert to paise (smallest unit) |
| `currency` | `"INR"` (hardcoded) | India |
| `link` | `f"{Store.storefront_url}/products/{Product.id}"` (omitted when unset) | Per-tenant storefront |
| `image_link` | `Product.clearance_image_url` or placeholder | Must be public URL |
| `brand` | `Store.name` | |
| `category` | `Category.name` | |
| `quantity_to_sell_on_facebook` | `int(Inventory.current_stock)` | |

### 2.2 Sync Strategy

**Recommended**: Hybrid approach

| Sync Type | Frequency | Method | Fields |
|-----------|-----------|--------|--------|
| **Initial Sync** | Once | Batch API / Feed upload | All fields |
| **Daily Refresh** | Daily | Scheduled feed | Static fields (name, desc, image, price) |
| **Real-Time Inventory** | On stock change | Batch API | `availability`, `quantity_to_sell_on_facebook` |
| **Real-Time Price** | On price change | Batch API | `price` |

---

## 3. Inventory Synchronization

### 3.1 How It Works

**Source of Truth**: `Inventory.current_stock` in Supabase

**Meta Mirror**: `quantity_to_sell_on_facebook` in Meta catalog

**When GrocerOS inventory changes** (via `stock_service.py`):
1. `record_stock_movement()` updates `Inventory.current_stock`
2. If product is synced to Meta (`synced_to_whatsapp=True`), trigger Batch API update
3. Batch API updates `quantity_to_sell_on_facebook` and `availability`

### 3.2 Availability Rules

| Inventory State | Meta `availability` | Meta `quantity_to_sell_on_facebook` |
|----------------|---------------------|-------------------------------------|
| `current_stock > 0` | `in stock` | `current_stock` |
| `current_stock <= 0` | `out of stock` | `0` |

### 3.3 Over-Selling Prevention

Meta's inventory system is asynchronous (not atomic). To prevent over-selling:

1. **Real-time sync** on every stock change (Batch API)
2. **Validate stock** in GrocerOS before creating order (never trust Meta)
3. **Reserve inventory** if needed for fast-moving products

---

## 4. Order Flow

### 4.1 Customer Journey

```
1. Customer opens WhatsApp
2. Opens Greenland Supermarket chat
3. Taps catalog icon (🏪)
4. Browses products (native WhatsApp catalog UI)
5. Taps product → views details
6. Taps "Add to Cart" (+/- quantity controls)
7. Adds multiple products to cart
8. Taps "Send to Business" (submit order)
9. WhatsApp sends order webhook to GrocerOS
10. GrocerOS processes order
```

### 4.2 Webhook Payload

Meta sends an order webhook with `type: "order"`:

```json
{
  "object": "whatsapp_business_account",
  "entry": [{
    "id": "<WABA_ID>",
    "changes": [{
      "value": {
        "messaging_product": "whatsapp",
        "metadata": {
          "display_phone_number": "<BUSINESS_PHONE>",
          "phone_number_id": "<PHONE_NUMBER_ID>"
        },
        "contacts": [{
          "profile": { "name": "Sheena Nelson" },
          "wa_id": "16505551234"
        }],
        "messages": [{
          "from": "16505551234",
          "id": "<MESSAGE_ID>",
          "timestamp": "1750096325",
          "type": "order",
          "order": {
            "catalog_id": "2056406215238982",
            "text": "Optional customer note",
            "product_items": [
              {
                "product_retailer_id": "PROD-4",
                "quantity": 2,
                "item_price": 6500,
                "currency": "INR"
              },
              {
                "product_retailer_id": "PROD-9",
                "quantity": 1,
                "item_price": 4200,
                "currency": "INR"
              }
            ]
          }
        }]
      },
      "field": "messages"
    }]
  }]
}
```

### 4.3 Order Processing Steps

When GrocerOS receives an order webhook:

1. **Verify catalog_id** matches `StoreWhatsAppConfig.catalog_id` (`2056406215238982`)
2. **Identify customer** from `messages[].from` (phone) and `contacts[].profile.name`
3. **For each product_item**:
   - Lookup product by `product_retailer_id` (= `whatsapp_retailer_id`)
   - Verify product is active (`is_active=True`)
   - Verify stock (`Inventory.current_stock >= quantity`)
   - **Use Supabase price** (NOT webhook `item_price`)
4. **Calculate total** from Supabase prices
5. **Create sale** transactionally (sale + sale_items)
6. **Reduce inventory** transactionally
7. **Record Meta order reference** (message ID) for idempotency
8. **Send confirmation** to customer via WhatsApp
9. **Notify store** via WhatsApp notification phone

### 4.4 Idempotency

To prevent duplicate order processing from Meta webhook retries:

1. Store the `messages[].id` (unique WhatsApp message ID) 
2. Before processing, check if this message ID was already processed
3. If yes, return success without creating a duplicate order

**Implementation**: Add `meta_order_reference` (unique) field to `sales` table.

---

## 5. Webhook Design

### 5.1 Existing Webhook

GrocerOS already has a webhook at:
```
POST /api/v1/whatsapp/webhook
```

This handles:
- `GET` - Meta verification handshake (verify_token → store lookup)
- `POST` - Incoming messages (route by phone_number_id)

### 5.2 Enhancements Needed

The existing webhook handler needs to be extended to handle `type: "order"`:

```python
# In whatsapp_webhook_service.py
for msg in messages:
    msg_type = msg.get("type")
    
    if msg_type == "order":
        # NEW: Handle native cart order
        await handle_meta_order(session, store_id, msg)
        continue
    
    # ... existing message handling ...
```

### 5.3 Signature Verification

Meta signs webhook requests with `X-Hub-Signature-256` header (HMAC-SHA256 of request body using App Secret).

**Implementation**: Verify this header before processing webhooks.

---

## 6. Configuration

### 6.1 Environment Variables

Add to `.env.example` and `.env.production.example`:

```env
# Meta Integration
META_APP_ID=your_meta_app_id
META_APP_SECRET=your_meta_app_secret
```

### 6.2 Database Fields (already in StoreWhatsAppConfig)

| Field | Status |
|-------|--------|
| `phone_number_id` | ✅ Exists |
| `access_token` (encrypted) | ✅ Exists |
| `business_account_id` | ✅ Exists |
| `verify_token` | ✅ Exists |
| `catalog_id` | ➕ **Need to add** |

### 6.3 Product Fields

| Field | Status |
|-------|--------|
| `whatsapp_retailer_id` | ✅ Exists |
| `synced_to_whatsapp` | ✅ Exists |

---

## 7. API Endpoints

### 7.1 Catalog Management

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/meta/catalog/sync` | Trigger full product sync to Meta |
| `GET` | `/api/v1/meta/catalog/status` | Get sync status |
| `GET` | `/api/v1/meta/catalog/feed` | Generate CSV feed URL |

### 7.2 Webhook

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/whatsapp/webhook` | Meta verification (existing) |
| `POST` | `/api/v1/whatsapp/webhook` | Receive orders/messages (existing, enhanced) |

---

## 8. Troubleshooting

### Catalog products not appearing in WhatsApp
- Check `synced_to_whatsapp` status in GrocerOS
- Check `whatsapp_retailer_id` is set for products
- Ensure catalog is connected to WhatsApp in Meta
- Wait 5-10 minutes for sync to propagate

### Inventory not updating in Meta
- Check if product has `synced_to_whatsapp=True`
- Check GrocerOS logs for Batch API errors
- Verify access token has `catalog_management` permission

### Order webhook not received
- Check Meta Developer Dashboard webhook logs
- Ensure `messages` field is subscribed
- Verify backend is running and accessible

### Duplicate orders
- Check `meta_order_reference` field is set
- Verify idempotency logic is working

---

## 9. Security

### 9.1 Credentials
- ✅ Access token encrypted at rest (Fernet)
- ✅ Never exposed to frontend
- ✅ Stored per-store in database

### 9.2 Webhook Security
- ✅ Verify `X-Hub-Signature-256` header
- ✅ HTTPS required
- ✅ Validate verify_token

### 9.3 Data Protection
- ✅ Customer phone numbers treated as PII
- ✅ No sensitive data in logs
- ✅ Compliant with India's data protection regulations

---

## 10. Testing

### 10.1 Unit Tests
- Product → Meta payload transformation
- Price conversion (₹65 → 6500 paise)
- Availability transformation
- Idempotency (duplicate webhook)
- Stock validation

### 10.2 Integration Tests
- Full sync (Supabase → Meta)
- Inventory update (stock change → Batch API)
- Order webhook → sale creation
- Duplicate webhook handling

### 10.3 End-to-End Tests
- Browse catalog in WhatsApp
- Add multiple products to cart
- Submit order
- Verify sale created in GrocerOS
- Verify inventory reduced
- Verify confirmation sent

---

## 11. Implementation Phases

| Phase | Task | Effort |
|-------|------|--------|
| 1 | Database schema updates (add `catalog_id`) | 1 hour |
| 2 | Meta catalog API client | 3-4 hours |
| 3 | Catalog sync service | 4-5 hours |
| 4 | Order webhook handler | 3-4 hours |
| 5 | Admin API + feed generation | 3-4 hours |
| 6 | Testing | 4-6 hours |
| **Total** | | **18-24 hours** |

---

**Document Version**: 1.0  
**Last Updated**: 2026-08-11  
**Business**: Greenland Supermarket  
**Catalog ID**: `2056406215238982`
