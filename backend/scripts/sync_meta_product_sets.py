"""Sync GrocerOS categories to Meta catalog product sets (collections).

Creates one Meta product set per GrocerOS category using a ``category`` filter,
so products auto-group into collections inside the native WhatsApp storefront
("View catalog" → collections). Idempotent: existing sets are matched by name.

Usage:
    cd backend
    .venv/bin/python scripts/sync_meta_product_sets.py                # Greenland Supermarket
    .venv/bin/python scripts/sync_meta_product_sets.py --store 4       # specific store
    .venv/bin/python scripts/sync_meta_product_sets.py --remove-stale  # also prune removed categories
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

# Ensure the backend root is importable when run as a plain script.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.integrations.meta.catalog_sync import sync_product_sets
from app.models.store import Store

logger = logging.getLogger(__name__)

DEFAULT_STORE_NAME = "Greenland Supermarket"


async def _find_store(session: AsyncSession, store_id: int | None) -> Store | None:
    if store_id is not None:
        return await session.get(Store, store_id)
    result = await session.execute(select(Store).where(Store.name == DEFAULT_STORE_NAME))
    return result.scalar_one_or_none()


async def main(store_id: int | None, remove_stale: bool) -> None:
    async with AsyncSessionLocal() as session:
        store = await _find_store(session, store_id)
        if store is None:
            logger.error(
                "Store not found (store_id=%s, name=%r). Aborting.",
                store_id,
                DEFAULT_STORE_NAME,
            )
            raise SystemExit(1)

        result = await sync_product_sets(session, store.id, remove_stale=remove_stale)
        if not result.get("success"):
            logger.error("Product set sync failed for store %s: %s", store.id, result.get("error"))
            raise SystemExit(1)

        logger.info(
            "Product set sync complete for store %s (%s): categories=%s existing=%s created=%s removed=%s",
            store.id,
            store.name,
            result.get("total_categories"),
            result.get("existing"),
            len(result.get("created", [])),
            len(result.get("removed", [])),
        )
        for name in result.get("created", []):
            logger.info("  created: %s", name)
        for name in result.get("removed", []):
            logger.info("  removed: %s", name)
        for err in result.get("errors", []):
            logger.warning("  error: %s", err)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--store",
        type=int,
        default=None,
        help="Target store_id (default: Greenland Supermarket by name)",
    )
    parser.add_argument(
        "--remove-stale",
        action="store_true",
        help="Delete product sets that no longer match a GrocerOS category",
    )
    args = parser.parse_args()
    asyncio.run(main(args.store, args.remove_stale))
