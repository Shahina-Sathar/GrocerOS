"""Point Greenland products at their real product photos.

The owner's original photos live in the private bucket
gs://greenland_products_img. Web-optimized copies (≤800px WebP) were uploaded
to the public bucket gs://greenland-logo/products/, and this script sets
``Product.image_url`` to those copies.

Products are matched by id (production ids for the 'greenland' store) and the
current name is checked too, so a stale id never overwrites the wrong product.
Products not listed here keep their existing image.

Usage (needs DATABASE_URL pointing at the production database):
    cd backend
    .venv/bin/python scripts/set_greenland_product_images.py            # dry run
    .venv/bin/python scripts/set_greenland_product_images.py --apply    # write
    .venv/bin/python scripts/set_greenland_product_images.py --apply --sync-meta
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.integrations.meta.catalog_sync import sync_all_products
from app.models.product import Product
from app.models.store import Store

logger = logging.getLogger(__name__)

STORE_SLUG = "greenland"
BASE_URL = "https://storage.googleapis.com/greenland-logo/products"

# product id -> (expected current name, image file in gs://greenland-logo/products/)
IMAGES: dict[int, tuple[str, str]] = {
    46: ("Apple", "apple.webp"),
    92: ("Ariel liquid 900g", "ariel-liquid-detergent.webp"),
    19: ("Avil", "avil-flattened-rice.webp"),
    45: ("Banana", "banana-nendran.webp"),
    58: ("Beans", "beans.webp"),
    65: ("Beetroot", "beetroot.webp"),
    119: ("Biscuit Horlicks plain 300g", "biscuit-horlicks-plain-300g.webp"),
    31: ("C jeerakam", "c-jeerakam.webp"),
    54: ("Capsicum", "capsicum.webp"),
    64: ("Carrot", "carrot.webp"),
    66: ("Flower", "cauliflower-flower.webp"),
    63: ("Chena", "chena-elephant-foot-yam.webp"),
    9: ("Cherupayar", "cherupayar-green-gram.webp"),
    48: ("Citrus", "citrus-fruit.webp"),
    105: ("Disposable glass 210ml", "disposable-cup-210-ml.webp"),
    57: ("Muringa", "drumstick-muringa.webp"),
    36: ("Egg", "eggs.webp"),
    25: ("Egg", "eggs.webp"),
    62: ("Elavan", "elavan-ash-gourd.webp"),
    114: ("Exo bar ₹30", "exo-dishwash-bar.webp"),
    113: ("Exobar₹5", "exo-dishwash-bar.webp"),
    50: ("Mango", "fresh-mango.webp"),
    99: ("Ghati", "ghati-masala.webp"),
    82: ("Gillet guard  carts", "gillette-guard-cartridges.webp"),
    83: ("Gillet match 3cart2s", "gillette-mach3-cartridges-2s.webp"),
    55: ("Greenchilly", "green-chillies.webp"),
    47: ("Guava", "guava-fruit.webp"),
    23: ("Kola rice India gate", "india-gate-kolam-rice.webp"),
    16: ("Kadala", "kadala-black-chickpeas.webp"),
    44: ("Kadamutta", "kadamutta-quail-eggs.webp"),
    29: ("Kaduk", "kaduk-mustard-seeds.webp"),
    7: ("Kayama", "kayama-kaima-rice.webp"),
    120: ("Kisan Peanut 100g", "kissan-peanut-butter-100g.webp"),
    121: ("Kisan peanut 350 gram", "kissan-peanut-butter-350g.webp"),
    17: ("Maida", "maida-refined-flour.webp"),
    12: ("Malli", "malli-coriander-seeds.webp"),
    40: ("Milma curd", "milma-curd.webp"),
    126: ("Milma curd sp500g", "milma-curd.webp"),
    122: ("Milma ghee 50g", "milma-ghee.webp"),
    69: ("Milmaghee 100g", "milma-ghee.webp"),
    68: ("Milmaghee 200g", "milma-ghee.webp"),
    67: ("Milmaghee 500g", "milma-ghee.webp"),
    123: ("Milmaghee 500g", "milma-ghee.webp"),
    14: ("Sharkara", "sharkara-jaggery.webp"),
    90: ("Is per choice Ultra 10s", "whisper-choice-ultra-10s.webp"),
    22: ("Atta", "whole-wheat-flour.webp"),
}


def _norm(name: str) -> str:
    return " ".join(name.lower().split())


async def main(apply: bool, sync_meta: bool) -> None:
    async with AsyncSessionLocal() as session:
        store = (await session.execute(select(Store).where(Store.slug == STORE_SLUG))).scalar_one_or_none()
        if store is None:
            logger.error("Store with slug %r not found.", STORE_SLUG)
            raise SystemExit(1)
        # Read these now: rollback() expires loaded objects, and a lazy reload
        # outside the async context would fail.
        store_id, store_name = store.id, store.name

        products = {
            p.id: p
            for p in (
                await session.execute(
                    select(Product).where(Product.store_id == store_id, Product.id.in_(IMAGES))
                )
            ).scalars()
        }

        changed = skipped = 0
        for pid, (expected_name, file) in IMAGES.items():
            product = products.get(pid)
            if product is None:
                logger.warning("SKIP id=%s (%s): not found in store %s", pid, expected_name, store_id)
                skipped += 1
                continue
            if _norm(product.name) != _norm(expected_name):
                logger.warning("SKIP id=%s: name is %r, expected %r", pid, product.name, expected_name)
                skipped += 1
                continue
            url = f"{BASE_URL}/{file}"
            if product.image_url == url:
                continue
            logger.info("%s id=%-4s %-30s -> %s", "SET " if apply else "WOULD SET", pid, product.name, file)
            product.image_url = url
            changed += 1

        if apply:
            await session.commit()
        else:
            await session.rollback()
        logger.info(
            "%s %d product images (%d skipped) for store %s (%s).",
            "Updated" if apply else "Dry run: would update",
            changed,
            skipped,
            store_id,
            store_name,
        )

        if apply and sync_meta:
            result = await sync_all_products(session, store_id)
            logger.info("Meta re-sync: %s", {k: result[k] for k in ("success", "total", "synced") if k in result})


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="Write changes (default is a dry run)")
    parser.add_argument("--sync-meta", action="store_true", help="After --apply, re-sync products to the WhatsApp catalog")
    args = parser.parse_args()
    asyncio.run(main(apply=args.apply, sync_meta=args.sync_meta))
