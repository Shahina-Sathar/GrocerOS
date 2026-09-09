"""Meta Catalog synchronization service.

Orchestrates pushing GrocerOS product data to the Meta catalog using the
MetaCatalogClient. Handles initial full sync and real-time inventory updates.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.encryption import decrypt_value
from app.integrations.meta.catalog import map_inventory_update, map_product_to_meta
from app.integrations.meta.client import MetaCatalogClient, MetaCatalogError
from app.models.category import Category
from app.models.inventory import Inventory
from app.models.product import Product
from app.models.store import Store
from app.models.store_whatsapp_config import StoreWhatsAppConfig

logger = logging.getLogger(__name__)


async def _get_client(session: AsyncSession, store_id: int) -> MetaCatalogClient | None:
    """Build a MetaCatalogClient for a store, or None if not configured."""
    result = await session.execute(
        select(StoreWhatsAppConfig).where(StoreWhatsAppConfig.store_id == store_id)
    )
    config = result.scalar_one_or_none()
    if not config or not config.catalog_id or not config.is_whatsapp_enabled:
        logger.info("Store %s not configured for Meta catalog sync", store_id)
        return None

    try:
        access_token = decrypt_value(config.access_token)
    except Exception:
        logger.exception("Failed to decrypt access token for store %s", store_id)
        return None

    return MetaCatalogClient(
        access_token=access_token,
        catalog_id=config.catalog_id,
    )


async def sync_all_products(session: AsyncSession, store_id: int) -> dict[str, Any]:
    """Sync all active products for a store to the Meta catalog.

    Idempotent: re-running creates/updates items without duplicating catalog
    entries (retailer_id is stable and used as the external key).
    """
    client = await _get_client(session, store_id)
    if client is None:
        return {"success": False, "error": "Store not configured for Meta catalog sync"}

    store_result = await session.execute(select(Store).where(Store.id == store_id))
    store = store_result.scalar_one_or_none()
    if store is None:
        return {"success": False, "error": "Store not found"}

    # Fetch all active products with their inventory eager-loaded.
    products_result = await session.execute(
        select(Product)
        .options(
            selectinload(Product.inventory),
            selectinload(Product.category),
        )
        .where(Product.store_id == store_id, Product.is_active.is_(True))
    )
    products = list(products_result.scalars().all())

    synced = 0
    errors: list[str] = []
    for product in products:
        inventory = product.inventory
        try:
            payload = map_product_to_meta(product, inventory, store)
            if product.synced_to_whatsapp and product.whatsapp_retailer_id:
                # Update existing item.
                await client.update_item(payload["retailer_id"], payload)
            else:
                # Create new item.
                await client.create_item(payload)
                product.whatsapp_retailer_id = payload["retailer_id"]
                product.synced_to_whatsapp = True
            synced += 1
        except MetaCatalogError as e:
            logger.error("Meta sync failed for product %s: %s", product.id, e)
            errors.append(f"Product {product.id}: {e}")

    await session.commit()
    logger.info("Meta catalog sync for store %s: %s synced, %s errors", store_id, synced, len(errors))
    return {
        "success": True,
        "total": len(products),
        "synced": synced,
        "errors": errors,
    }


async def sync_inventory(session: AsyncSession, store_id: int, product_ids: list[int] | None = None) -> dict[str, Any]:
    """Push current inventory levels for products to the Meta catalog via Batch API.

    Used for real-time inventory synchronization. `product_ids` limits the scope;
    if None, all synced products for the store are updated.
    """
    client = await _get_client(session, store_id)
    if client is None:
        return {"success": False, "error": "Store not configured for Meta catalog sync"}

    query = (
        select(Product)
        .options(
            selectinload(Product.inventory),
        )
        .where(
            Product.store_id == store_id,
            Product.is_active.is_(True),
            Product.synced_to_whatsapp.is_(True),
        )
    )
    if product_ids:
        query = query.where(Product.id.in_(product_ids))
    products = list((await session.execute(query)).scalars().all())

    if not products:
        return {"success": True, "total": 0, "synced": 0, "errors": []}

    updates = [map_inventory_update(p, p.inventory) for p in products]

    try:
        # Batch API accepts a maximum number of requests per call; chunk if needed.
        chunk_size = 50
        errors: list[str] = []
        for i in range(0, len(updates), chunk_size):
            chunk = updates[i : i + chunk_size]
            try:
                await client.batch_update(chunk)
            except MetaCatalogError as e:
                logger.error("Meta inventory batch update failed: %s", e)
                errors.append(str(e))
        return {
            "success": not errors,
            "total": len(products),
            "synced": len(products) - len(errors),
            "errors": errors,
        }
    except MetaCatalogError as e:
        logger.error("Meta inventory sync failed for store %s: %s", store_id, e)
        return {"success": False, "total": len(products), "synced": 0, "errors": [str(e)]}


# The default product set Meta creates for every catalog. Never created or
# deleted by us — it is the "All Products" collection.
DEFAULT_PRODUCT_SET_NAME = "All Products"


async def sync_product_sets(
    session: AsyncSession,
    store_id: int,
    remove_stale: bool = False,
) -> dict[str, Any]:
    """Sync GrocerOS categories to Meta product sets (native-catalog collections).

    Creates one product set per GrocerOS category using a ``category`` filter,
    so products auto-group into collections inside the native WhatsApp
    storefront. Meta keys product sets by their filter, so re-running is
    idempotent (existing sets are matched by name and skipped).

    ``remove_stale`` deletes product sets that no longer correspond to a
    GrocerOS category. It is off by default (deletion is destructive) and the
    default "All Products" set is always preserved.
    """
    client = await _get_client(session, store_id)
    if client is None:
        return {"success": False, "error": "Store not configured for Meta catalog sync"}

    categories_result = await session.execute(
        select(Category).where(Category.store_id == store_id).order_by(Category.name)
    )
    categories = list(categories_result.scalars().all())
    category_names = {c.name for c in categories}

    try:
        existing = await client.list_product_sets()
    except MetaCatalogError as e:
        logger.error("Failed to list product sets for store %s: %s", store_id, e)
        return {"success": False, "error": str(e)}

    existing_by_name = {ps.get("name"): ps for ps in existing}

    created: list[str] = []
    errors: list[str] = []
    for cat in categories:
        if cat.name in existing_by_name:
            continue
        try:
            result = await client.create_product_set(
                name=cat.name,
                filters={"category": {"eq": cat.name}},
            )
            created.append(cat.name)
            logger.info("Created product set '%s' (id=%s)", cat.name, result.get("id"))
        except MetaCatalogError as e:
            logger.error("Failed to create product set '%s': %s", cat.name, e)
            errors.append(f"{cat.name}: {e}")

    removed: list[str] = []
    if remove_stale:
        for name, ps in existing_by_name.items():
            if name == DEFAULT_PRODUCT_SET_NAME:
                continue
            if name in category_names:
                continue
            try:
                await client.delete_product_set(ps["id"])
                removed.append(name)
                logger.info("Deleted stale product set '%s' (id=%s)", name, ps.get("id"))
            except MetaCatalogError as e:
                logger.error("Failed to delete stale product set '%s': %s", name, e)
                errors.append(f"{name}: {e}")

    return {
        "success": not errors,
        "total_categories": len(categories),
        "created": created,
        "removed": removed,
        "existing": len(existing),
        "errors": errors,
    }
