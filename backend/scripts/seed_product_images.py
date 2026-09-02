"""Seed real product image URLs for the Meta/WhatsApp catalog.

WhatsApp rejects placeholder images (e.g. via.placeholder.com), so products
need real, publicly-hosted images before they pass review and can be shared
via catalog/product messages. This script sets stable Wikimedia Commons image
URLs per product name, then re-syncs the store's products to Meta.

Usage:
    cd backend
    .venv/bin/python scripts/seed_product_images.py            # store 12 / Greenland
    .venv/bin/python scripts/seed_product_images.py --store 4  # prod 'Greenland' store
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.integrations.meta.catalog_sync import sync_all_products
from app.models.product import Product
from app.models.store import Store

logger = logging.getLogger(__name__)

DEFAULT_STORE_NAME = "Greenland Supermarket"

# product name (lowercased, matched by containment) -> stable image URL
IMAGE_MAP: dict[str, str] = {
    "rice": "https://upload.wikimedia.org/wikipedia/commons/thumb/c/ce/Plain_white_rice-min-min.jpg/960px-Plain_white_rice-min-min.jpg",
    "wheat flour": "https://upload.wikimedia.org/wikipedia/commons/1/11/Wheat-flour.jpg",
    "sugar": "https://upload.wikimedia.org/wikipedia/commons/thumb/5/57/W%C3%BCrfelzucker_--_2018_--_3564.jpg/960px-W%C3%BCrfelzucker_--_2018_--_3564.jpg",
    "toor dal": "https://upload.wikimedia.org/wikipedia/commons/thumb/0/02/Pigeon_Pea_%28Toor_Dal%29_%2849683602388%29.jpg/960px-Pigeon_Pea_%28Toor_Dal%29_%2849683602388%29.jpg",
    "milk": "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a5/Glass_of_Milk_%2833657535532%29.jpg/960px-Glass_of_Milk_%2833657535532%29.jpg",
    "curd": "https://upload.wikimedia.org/wikipedia/commons/thumb/d/d4/Curd_in_steel_bowl.jpg/960px-Curd_in_steel_bowl.jpg",
    "parle-g": "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a1/Parle-G_Biscuit.jpg/960px-Parle-G_Biscuit.jpg",
    "lays": "https://upload.wikimedia.org/wikipedia/commons/thumb/3/3e/Monkey_eating_a_packet_of_chips.jpg/960px-Monkey_eating_a_packet_of_chips.jpg",
    "surf excel": "https://upload.wikimedia.org/wikipedia/commons/thumb/1/16/FEWA_washing_powder_pic2.JPG/960px-FEWA_washing_powder_pic2.JPG",
    "dettol": "https://upload.wikimedia.org/wikipedia/commons/a/a6/Bottle_of_Healing_Oil_Made_by_Paris_Medicine_Company.jpg",
}


def _match_image(name: str) -> str | None:
    lowered = name.lower()
    for key, url in IMAGE_MAP.items():
        if key in lowered:
            return url
    return None


async def _find_store(session: AsyncSession, store_id: int | None) -> Store | None:
    if store_id is not None:
        return await session.get(Store, store_id)
    result = await session.execute(select(Store).where(Store.name == DEFAULT_STORE_NAME))
    return result.scalar_one_or_none()


async def main(store_id: int | None, sync: bool) -> None:
    async with AsyncSessionLocal() as session:
        store = await _find_store(session, store_id)
        if store is None:
            logger.error("Store not found (store_id=%s, name=%r).", store_id, DEFAULT_STORE_NAME)
            raise SystemExit(1)

        products = (
            (await session.execute(select(Product).where(Product.store_id == store.id))).scalars().all()
        )
        updated = 0
        for p in products:
            url = _match_image(p.name)
            if url and p.image_url != url:
                p.image_url = url
                updated += 1
        await session.commit()
        logger.info("Store %s (%s): set image_url on %d/%d products", store.id, store.name, updated, len(products))

        if sync:
            result = await sync_all_products(session, store.id)
            logger.info("Re-sync result: %s", {k: result[k] for k in ("success", "total", "synced") if k in result})
            if result.get("errors"):
                for e in result["errors"]:
                    logger.warning("  sync error: %s", e)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=int, default=None, help="Target store_id (default: Greenland Supermarket by name)")
    parser.add_argument("--no-sync", action="store_true", help="Only set image_url, do not re-sync to Meta")
    args = parser.parse_args()
    asyncio.run(main(args.store, sync=not args.no_sync))
