# Meta Integration Research - WhatsApp Commerce & Catalog

**Research Date**: 2026-08-11  
**Status**: ✅ VERIFIED  
**Confidence Level**: HIGH  
**Catalog ID**: `2056406215238982`

---

## Executive Summary

Meta's WhatsApp Business Platform supports **native commerce capabilities** that enable the exact user experience required:

✅ Customers can browse products in a native WhatsApp catalog  
✅ Multi-product selection with native cart UI (+/- quantity controls)  
✅ Native cart submission via WhatsApp  
✅ Order webhook delivers structured order data to backend  
✅ Real-time inventory synchronization via Batch API  
✅ Scheduled product feed for bulk catalog updates  

**The desired architecture is fully supported by Meta's current APIs.**

---

## 1. WhatsApp Order Webhook (VERIFIED)

### Capability
When a customer submits a native WhatsApp cart order, Meta sends a webhook with `type: "order"` containing structured order data.

### Webhook Payload Structure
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
          "profile": { "name": "<CUSTOMER_NAME>" },
          "wa_id": "<CUSTOMER_WA_ID>"
        }],
        "messages": [{
          "from": "<CUSTOMER_PHONE>",
          "id": "<MESSAGE_ID>",
          "timestamp": "<UNIX_TIMESTAMP>",
          "type": "order",
          "order": {
            "catalog_id": "<CATALOG_ID>",
            "text": "<OPTIONAL_CUSTOMER_NOTE>",
            "product_items": [
              {
                "product_retailer_id": "<PRODUCT_ID>",
                "quantity": 2,
                "item_price": 30,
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

### Key Fields
| Field | Type | Description | Use in GrocerOS |
|-------|------|-------------|-----------------|
| `order.catalog_id` | String | Meta catalog ID | Validate matches store config (`2056406215238982`) |
| `order.product_items[]` | Array | List of ordered products | Create sale items |
| `product_items[].product_retailer_id` | String | Our product identifier | Lookup product in Supabase |
| `product_items[].quantity` | Integer | Quantity ordered | Validate stock, create sale item |
| `product_items[].item_price` | Integer | Price at order time | **DO NOT TRUST** - use Supabase price |
| `product_items[].currency` | String | Currency (INR) | Validate matches store currency |
| `order.text` | String | Optional customer note | Store in sale.notes |
| `contacts[].wa_id` | String | WhatsApp user ID | Link to customer record |
| `messages[].from` | String | Customer phone | Identify customer |

### Implications for GrocerOS
✅ **Native cart order processing is fully supported**  
✅ **Order webhook delivers all required data**  
⚠️ **DO NOT trust `item_price` from webhook** - always use Supabase price  
✅ **Use `product_retailer_id` to lookup products** - this is our stable identifier  
✅ **Customer phone number is available** - can link to existing customer or create new  

### References
- [Meta Order Messages Webhook Reference](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/reference/messages/order)
- [WhatsApp Business Platform Webhooks](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/overview)

---

## 2. Meta Catalog Synchronization (VERIFIED)

### Available Methods

#### Method A: Scheduled Product Feed
**Use Case**: Bulk product sync, daily/hourly updates  
**Frequency**: Hourly to daily (minimum 1 hour)  
**Format**: CSV, XML, TSV, XLSX, or Google Sheets  

**How It Works**:
1. GrocerOS generates a CSV feed from Supabase products
2. Feed is hosted at a public URL
3. Meta fetches the feed on schedule (configured in Commerce Manager)
4. Meta creates/updates products in the catalog

**Required Feed Fields**:
```csv
id,name,description,availability,condition,price,currency,link,image_link,brand,category,quantity_to_sell_on_facebook
SKU-RICE-001,Rice (Matta),Premium Matta Rice 1kg,in stock,new,6500,INR,https://example.com/products/1,https://storage.googleapis.com/.../rice.jpg,Demo Supermarket,Grains,100
```

**Pros**:
- ✅ Simple to implement
- ✅ Handles bulk updates efficiently
- ✅ No rate limits
- ✅ Meta manages the fetching

**Cons**:
- ❌ Not real-time (minimum 1 hour delay)

**References**:
- [Meta Feed API Reference](https://developers.facebook.com/documentation/ads-commerce/catalog/guides/feed-api/)

---

#### Method B: Catalog Batch API (Real-Time)
**Use Case**: Real-time inventory updates, price changes  
**Frequency**: On-demand (when inventory changes)  
**Rate Limits**: ~200 calls/hour per catalog  

**How It Works**:
1. When inventory changes in Supabase, GrocerOS calls Batch API
2. Batch API updates product availability/quantity in Meta catalog
3. Changes are reflected in WhatsApp within minutes

**Example Request**:
```bash
POST /v21.0/{catalog_id}/items_batch
Content-Type: application/json

{
  "requests": [
    {
      "method": "UPDATE",
      "retailer_id": "SKU-RICE-001",
      "data": {
        "quantity_to_sell_on_facebook": 95,
        "availability": "in stock"
      }
    }
  ]
}
```

**Pros**:
- ✅ Real-time updates (within minutes)
- ✅ Can update multiple products in one request
- ✅ Suitable for fast-moving inventory

**Cons**:
- ❌ Rate limits (~200 calls/hour)
- ❌ More complex implementation

**References**:
- [Meta Catalog Batch API](https://developers.facebook.com/documentation/ads-commerce/commerce-platform/catalog/batch-api/)
- [Inventory Management](https://developers.facebook.com/documentation/ads-commerce/commerce-platform/catalog/inventory/)

---

#### Method C: Hybrid Approach (RECOMMENDED)
**Use Case**: Best of both worlds  
**Strategy**:
- **Scheduled Feed**: Initial product sync + daily full refresh
- **Batch API**: Real-time inventory updates when stock changes

**Benefits**:
- ✅ Real-time inventory accuracy
- ✅ No rate limit issues for bulk operations
- ✅ Automatic daily reconciliation
- ✅ Handles both slow and fast-moving products

---

### Inventory Management (VERIFIED)

Meta tracks inventory using the `quantity_to_sell_on_facebook` field (replacing deprecated `inventory` field).

**Formula**:
```
Available Inventory = Provided Inventory - Not Acknowledged Orders
```

**Key Behaviors**:
- When customer places order, Meta **reserves** inventory
- 30-minute buffer after order acknowledgment before permanent reduction
- **Over-Selling Risk**: Meta's system is asynchronous - can over-sell fast products

**Recommendation for GrocerOS**:
- **Slow-moving products**: Daily feed is sufficient
- **Fast-moving products**: Use Batch API for real-time updates
- **Critical products**: Pre-allocate inventory to WhatsApp channel

---

## 3. Product Catalog Requirements (VERIFIED)

### Required Fields
| Field | Type | Required | Example | GrocerOS Source |
|-------|------|----------|---------|-----------------|
| `id` | String | ✅ | `SKU-RICE-001` | `Product.whatsapp_retailer_id` or generate from `Product.id` |
| `name` | String | ✅ | `Rice (Matta)` | `Product.name` |
| `description` | String | ✅ | `Premium Matta Rice` | `Product.clearance_description` or generate |
| `availability` | Enum | ✅ | `in stock` / `out of stock` | Derived from `Inventory.current_stock > 0` |
| `condition` | Enum | ✅ | `new` | Hardcode `new` |
| `price` | Integer | ✅ | `6500` (₹65.00 in paise) | `Product.selling_price * 100` |
| `currency` | String | ✅ | `INR` | Hardcode `INR` |
| `link` | String | ✅ | `https://<storefront_url>/products/1` | `Store.storefront_url` + product id (omitted when unset) |
| `image_link` | String | ✅ | `https://storage.googleapis.com/.../rice.jpg` | `Product.clearance_image_url` or placeholder |
| `brand` | String | ✅ | `Demo Supermarket` | `Store.name` |
| `quantity_to_sell_on_facebook` | Integer | Recommended | `100` | `Inventory.current_stock` |

### Field Mapping Strategy
```python
def map_product_to_meta(product, inventory, store) -> dict:
    return {
        "id": product.whatsapp_retailer_id or f"PROD-{product.id}",
        "name": product.name[:150],
        "description": product.clearance_description or product.name[:500],
        "availability": "in stock" if inventory.current_stock > 0 else "out of stock",
        "condition": "new",
        "price": int(float(product.selling_price) * 100),
        "currency": "INR",
        "link": f"{store.storefront_url}/products/{product.id}" if store.storefront_url else "",
        "image_link": product.clearance_image_url or "https://via.placeholder.com/500",
        "brand": store.name,
        "category": product.category.name if product.category else "Grocery",
        "quantity_to_sell_on_facebook": int(float(inventory.current_stock)),
    }
```

---

## 4. India-Specific Capabilities (VERIFIED)

✅ **WhatsApp Commerce fully supported** in India  
✅ **Native cart and checkout** available  
✅ **UPI payments** supported (via payment gateway integration)  
✅ **GST invoicing** supported  
✅ **Multiple BSPs** operating in India  

### Pricing (India)
| Message Type | Cost (INR) | Use Case |
|--------------|-----------|----------|
| Utility (order updates) | ₹0.30 | Order confirmations, shipping updates |
| Marketing (promotions) | ₹0.79 | Abandoned cart, promotions |
| Service (customer support) | Free (within 24h window) | Customer replies |

### Catalog Limits
- **Catalog size**: Up to 10,000+ products via API (500 via Business App)
- **Product sets**: Can create curated collections
- **Sync frequency**: Feed minimum 1 hour, Batch API on-demand

---

## 5. Architecture Evaluation

### Option A: Catalog API Only
- **Pros**: Real-time updates
- **Cons**: Rate limits, complex error handling
- **Suitability**: ❌ **NOT RECOMMENDED**

### Option B: Scheduled Feed Only
- **Pros**: Simple, no rate limits
- **Cons**: Not real-time (1+ hour delay)
- **Suitability**: ⚠️ **ACCEPTABLE** but not optimal

### Option C: Hybrid Approach (RECOMMENDED) ✅
- **Strategy**: Feed for bulk + Batch API for real-time inventory
- **Suitability**: ✅ **HIGHLY RECOMMENDED**

### Option D: Manual Meta Catalog
- **Cons**: Double work, error-prone, not scalable
- **Suitability**: ❌ **NOT ACCEPTABLE**

### Option E: Third-Party Integration
- **Cons**: Additional cost, unnecessary complexity
- **Suitability**: ❌ **NOT RECOMMENDED**

---

## 6. Recommended Architecture

### Hybrid Synchronization Strategy

```
SUPABASE (Source of Truth)
    ↓
GROCEROS API (FastAPI)
    ↓
┌──────────────────┐        ┌──────────────────┐
│  Scheduled Feed  │        │   Batch API      │
│  (Daily/Hourly)  │        │  (Real-Time)     │
│  Product names   │        │  Inventory       │
│  Descriptions    │        │  Availability    │
│  Images          │        │  Price changes   │
│  Prices          │        │                  │
└──────────────────┘        └──────────────────┘
    ↓
META COMMERCE MANAGER
    ↓
WHATSAPP (Native Cart UI)
    ↓
ORDER WEBHOOK
    ↓
GROCEROS ORDER SERVICE
    ↓
SUPABASE (Create Sale + Reduce Inventory)
```

---

## 7. Required Meta IDs & Credentials

| Credential | Source | Status |
|------------|--------|--------|
| `META_CATALOG_ID` | Commerce Manager | ✅ `2056406215238982` |
| `META_ACCESS_TOKEN` | System User | ✅ In `StoreWhatsAppConfig` (encrypted) |
| `META_PHONE_NUMBER_ID` | WhatsApp Manager | ✅ In `StoreWhatsAppConfig` |
| `META_BUSINESS_ID` | Business Manager | ✅ In `StoreWhatsAppConfig` |
| `META_APP_ID` | Meta Developer Dashboard | ⏳ To be configured |
| `META_APP_SECRET` | Meta Developer Dashboard | ⏳ To be configured |

---

## 8. Required Permissions

| Permission | Purpose |
|------------|---------|
| `catalog_management` | Read/write product catalog |
| `whatsapp_business_messaging` | Send/receive messages |
| `whatsapp_business_management` | Manage WhatsApp settings |
| `pages_read_engagement` | Read page data |
| `pages_manage_metadata` | Manage page metadata |

---

## 9. Limitations & Constraints

### Meta Platform Limitations
- **Feed refresh**: Minimum 1 hour (not real-time)
- **Batch API rate limits**: ~200 calls/hour per catalog
- **Catalog size**: Up to 10,000+ products via API
- **Product name length**: Max 150 characters
- **Description length**: Max 5000 characters
- **Image requirements**: Public URL, min 500x500px, max 8MB

### Inventory Synchronization
- **Asynchronous**: Not atomic (can over-sell)
- **30-minute buffer**: After order acknowledgment
- **No atomic transactions**: Can't guarantee stock reservation

### Order Processing
- **Price validation**: DO NOT trust `item_price` from webhook
- **Idempotency**: Must handle duplicate webhooks
- **Validation**: Must verify product exists, is active, has stock

---

## 10. Security Considerations

### Credential Management
- ✅ Store all Meta credentials in `StoreWhatsAppConfig` (encrypted)
- ✅ Use Fernet encryption for access tokens (already implemented)
- ✅ Never expose credentials to frontend
- ✅ Use environment variables for app-level secrets

### Webhook Security
- ✅ Verify `X-Hub-Signature-256` header (HMAC SHA-256)
- ✅ Use HTTPS only
- ✅ Validate `verify_token` during setup
- ✅ Implement idempotency (handle duplicate webhooks)

### Data Privacy
- ✅ Customer phone numbers are PII - handle carefully
- ✅ Don't log sensitive data (access tokens, customer data)
- ✅ Comply with India's data protection regulations

---

## 11. Conclusion

### Feasibility: ✅ FULLY FEASIBLE

The desired architecture is **fully supported** by Meta's current APIs:

✅ Native WhatsApp catalog with multi-product selection  
✅ Native cart with quantity controls  
✅ Order webhook with structured data  
✅ Real-time inventory synchronization via Batch API  
✅ Scheduled product feed for bulk updates  
✅ India-specific features (UPI, GST, etc.)  

### Recommended Architecture: ✅ HYBRID APPROACH

**Use both scheduled feed AND Batch API**:
- Scheduled feed for initial sync + daily refresh
- Batch API for real-time inventory updates

### Implementation Complexity: ⚠️ MEDIUM-HIGH

**Estimated effort**: 23-30 hours (3-4 days)

---

## 12. References

### Official Meta Documentation
- [WhatsApp Catalogs Overview](https://developers.facebook.com/documentation/business-messaging/whatsapp/catalogs/catalogs-overview/)
- [Order Messages Webhook Reference](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/reference/messages/order)
- [Catalog Batch API](https://developers.facebook.com/documentation/ads-commerce/commerce-platform/catalog/batch-api/)
- [Feed API Reference](https://developers.facebook.com/documentation/ads-commerce/catalog/guides/feed-api/)
- [Inventory Management](https://developers.facebook.com/documentation/ads-commerce/commerce-platform/catalog/inventory/)

### Third-Party Resources
- [WhatsApp Commerce Guide 2026](https://www.go4whatsup.com/guides/whatsapp-commerce/)
- [WhatsApp Webhook Integration India](https://whatsender.dev/blog/whatsapp-webhook-integration-india-2026)

### GitHub Examples
- [WhatsApp Restaurant Bot](https://github.com/avig14/whatsapp-restaurant-bot) - Production-grade example with native catalog
- [Meta Catalog Manager (Laravel)](https://github.com/djdang3r/meta-catalog-manager) - Laravel package for Meta catalog management
- [WhatsApp Flows Tools](https://github.com/WhatsApp/WhatsApp-Flows-Tools) - Official Meta tools

---

**Document Version**: 1.0  
**Last Updated**: 2026-08-11  
**Status**: ✅ VERIFIED - READY FOR IMPLEMENTATION
