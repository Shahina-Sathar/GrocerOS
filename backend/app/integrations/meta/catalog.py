"""Product → Meta catalog payload mapping.

Maps GrocerOS Product/Inventory/Store models to the field structure that
Meta's Commerce Manager catalog expects.
"""

from __future__ import annotations

from decimal import Decimal

from app.models.inventory import Inventory
from app.models.product import Product
from app.models.store import Store


def _retailer_id(product: Product) -> str:
    """Stable external identifier for a product in the Meta catalog."""
    if product.whatsapp_retailer_id:
        return product.whatsapp_retailer_id
    return f"PROD-{product.id}"


def availability(stock: Decimal) -> str:
    """Map current stock to Meta's availability enum."""
    return "in stock" if stock > 0 else "out of stock"


def price_in_paise(price: Decimal) -> int:
    """Convert a Decimal price in rupees to Meta's integer smallest-unit price."""
    return int(round(float(price) * 100))


def map_product_to_meta(
    product: Product,
    inventory: Inventory,
    store: Store,
    base_url: str | None = None,
) -> dict:
    """Map a GrocerOS product to Meta catalog payload.

    The product ``link`` points at the tenant's own storefront
    (``Store.storefront_url``) so every store's catalog links to its own shop.
    No domain is hardcoded: if a store has no storefront URL configured the
    ``link`` field is omitted.
    """
    stock = inventory.current_stock if inventory else Decimal("0")
    category = product.category.name if product.category else "Grocery"
    storefront_url = (base_url or (store.storefront_url if store else "") or "").rstrip("/")

    payload = {
        "retailer_id": _retailer_id(product),
        "name": product.name[:150],
        "description": (product.clearance_description or product.name)[:5000],
        "availability": availability(stock),
        "condition": "new",
        "price": price_in_paise(product.selling_price),
        "currency": "INR",
        "image_url": product.image_url
        or product.clearance_image_url
        or "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a5/Glass_of_Milk_%2833657535532%29.jpg/330px-Glass_of_Milk_%2833657535532%29.jpg",
        "brand": store.name[:120],
        "category": category[:80],
        "quantity_to_sell_on_facebook": int(float(stock)),
    }
    if storefront_url:
        payload["link"] = f"{storefront_url}/products/{product.id}"
    return payload


def map_inventory_update(product: Product, inventory: Inventory) -> dict:
    """Map current inventory to a lightweight Batch API update payload.

    The Batch API identifies the item via `id` (the retailer_id) inside `data`.
    """
    stock = inventory.current_stock if inventory else Decimal("0")
    return {
        "method": "UPDATE",
        "data": {
            "id": _retailer_id(product),
            "quantity_to_sell_on_facebook": int(float(stock)),
            "availability": availability(stock),
        },
    }
