"""Push all active products for a store to the Meta catalog.

Idempotent: re-running updates existing items (stable retailer_id) instead of
duplicating them. Requires the store's WhatsApp config to have a valid
catalog_id and an access token with catalog_management permission.

Usage:
    cd backend
    .venv/bin/python scripts/sync_meta_catalog.py            # store 12 / Greenland
    .venv/bin/python scripts/sync_meta_catalog.py --store 5  # specific store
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
from app.integrations.meta.catalog_sync import sync_all_products
from app.models.store import Store

logger = logging.getLogger(__name__)

DEFAULT_STORE_NAME = "Greenland Supermarket"


async def _find_store(session: AsyncSession, store_id: int | None) -> Store | None:
    if store_id is not None:
        return await session.get(Store, store_id)
    result = await session.execute(select(Store).where(Store.name == DEFAULT_STORE_NAME))
    return result.scalar_one_or_none()


async def main(store_id: int | None) -> None:
    async with AsyncSessionLocal() as session:
        store = await _find_store(session, store_id)
        if store is None:
            logger.error("Store not found (store_id=%s, name=%r). Aborting.", store_id, DEFAULT_STORE_NAME)
            raise SystemExit(1)

        result = await sync_all_products(session, store.id)
        if not result.get("success"):
            logger.error("Sync failed for store %s: %s", store.id, result.get("error"))
            raise SystemExit(1)

        logger.info(
            "Sync complete for store %s (%s): total=%s synced=%s errors=%s",
            store.id,
            store.name,
            result.get("total"),
            result.get("synced"),
            len(result.get("errors", [])),
        )
        for err in result.get("errors", []):
            logger.warning("  error: %s", err)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=int, default=None, help="Target store_id (default: Greenland Supermarket by name)")
    args = parser.parse_args()
    asyncio.run(main(args.store))