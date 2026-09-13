"""Set the storefront (shopping app) base URL for a store.

Idempotent: safe to run repeatedly. Only touches ``stores.storefront_url``.
No store name or domain is hardcoded — both are provided as arguments so the
same script works for any tenant.

Usage:
    cd backend
    .venv/bin/python scripts/set_storefront_url.py --store 4 --url https://example.com
    .venv/bin/python scripts/set_storefront_url.py --name "My Store" --url https://example.com
    .venv/bin/python scripts/set_storefront_url.py --store 4 --url https://example.com --dry-run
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
from app.models.store import Store

logger = logging.getLogger(__name__)


async def _find_store(session: AsyncSession, store_id: int | None, store_name: str | None) -> Store | None:
    if store_id is not None:
        return await session.get(Store, store_id)
    result = await session.execute(select(Store).where(Store.name == store_name))
    return result.scalar_one_or_none()


async def main(store_id: int | None, store_name: str | None, url: str, dry_run: bool) -> None:
    async with AsyncSessionLocal() as session:
        store = await _find_store(session, store_id, store_name)
        if store is None:
            logger.error("Store not found (store_id=%s, name=%r). Aborting.", store_id, store_name)
            raise SystemExit(1)

        if dry_run:
            logger.info(
                "DRY-RUN: would set storefront_url=%s for store %s (%s)",
                url,
                store.id,
                store.name,
            )
            return

        store.storefront_url = url
        await session.commit()
        logger.info("Set storefront_url=%s for store %s (%s)", store.storefront_url, store.id, store.name)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=int, default=None, help="Target store_id")
    parser.add_argument("--name", type=str, default=None, help="Target store name (used when --store is omitted)")
    parser.add_argument("--url", type=str, required=True, help="Storefront base URL, e.g. https://example.com")
    parser.add_argument("--dry-run", action="store_true", help="Report without writing to the database")
    args = parser.parse_args()

    if args.store is None and not args.name:
        logger.error("Provide --store <id> or --name <store name>.")
        raise SystemExit(1)

    asyncio.run(main(args.store, args.name, args.url.rstrip("/"), args.dry_run))