"""Categorize products for a store into a fixed category scheme.

Idempotent: creates categories if missing, then (re)assigns each product's
category_id by name. Safe to re-run.

Usage (inside the backend container):
    python /tmp/categorize_products.py --store 4
"""

from __future__ import annotations

import argparse
import asyncio
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.models.category import Category
from app.models.product import Product
from app.models.store import Store

logger = logging.getLogger(__name__)

# Category name -> list of product-name substrings (lowercased, containment match).
CATEGORIES: dict[str, list[str]] = {
    "Dairy Products": [
        "milk", "richmilk", "curd", "sambaram", "moru", "kattimoru", "ghee", "palada",
    ],
    "Eggs, Meat & Fish": ["egg", "kadamutta"],
    "Fruits": ["banana", "apple", "guava", "citrus", "robest", "mango", "pineapple"],
    "Vegetables": [
        "onion", "tomato", "capsicum", "greenchilly", "chilly", "venda", "muringa",
        "beans", "payar", "vellari", "mathan", "elavan", "chena", "carrot", "beetroot", "flower",
    ],
    "Grains & Cereals": [
        "rice", "jocker", "maida", "atta", "rava", "avil", "pinnak", "thina", "muthari", "layermash",
        "kayama", "saboonari",
    ],
    "Pulses (Dals)": ["parippu", "cherupayar", "vanpayar", "muthira", "soya", "uzhunnu", "kadala"],
    "Spices & Condiments": [
        "malli", "mulaku", "uluva", "kaduk", "jeerakam", "puli",
    ],
    "Sugar, Salt & Jaggery": ["sugar", "salt", "sharkara"],
    "Snacks & Mixtures": [
        "thakkalinurukk", "ghati", "6 number", "varavu kadala", "roast kadala",
        "poola round", "yellow mixture", "kantarikarum", "poolakolly", "nicering", "olavada", "peanut",
    ],
    "Biscuits & Cookies": ["biscuit"],
    "Chocolates & Candies": ["exobar", "exo bar", "polo", "chocolate", "candy"],
    "Beverages": ["3roses", "tea", "coffee", "powder drink"],
    "Personal Care & Baby": [
        "gillet", "seven o clock", "razer", "whisper", "is per choice", "choice", "pampers", "diaper",
    ],
    "Bath & Body Wash": ["soap", "mulla", "body wash", "shampoo"],
    "Cleaning & Laundry": [
        "detergent", "tide", "ariel", "sunwheel", "safai", "scouring",
        "more light bar", "more light detergent",
    ],
    "Household & Vessels": [
        "glass", "cover", "vessel", "disposable", "guava glass",
    ],
    "Stationary": ["sas leaf", "newsprint", "stationary", "leaf"],
}

# Ordered (most specific first) so "exo bar" matches Chocolates before "bar" matches Clean.
NAME_TO_CATEGORY: dict[str, str] = {}

for _cat, _names in CATEGORIES.items():
    for _n in _names:
        NAME_TO_CATEGORY[_n.lower()] = _cat


def _match_category(name: str) -> str:
    lowered = name.lower().strip()
    # Longest-match wins (more specific substrings take precedence).
    best = None
    best_len = -1
    for key, cat in NAME_TO_CATEGORY.items():
        if key in lowered and len(key) > best_len:
            best = cat
            best_len = len(key)
    return best or "Others"


CATEGORY_ORDER = list(CATEGORIES.keys()) + ["Others"]


async def main(store_id: int) -> None:
    async with AsyncSessionLocal() as session:
        store = await session.get(Store, store_id)
        if store is None:
            logger.error("Store %s not found", store_id)
            return

        # Ensure all categories exist.
        cat_map: dict[str, int] = {}
        for cname in CATEGORY_ORDER:
            row = (await session.execute(
                select(Category).where(Category.store_id == store_id, Category.name == cname)
            )).scalar_one_or_none()
            if row is None:
                row = Category(store_id=store_id, name=cname)
                session.add(row)
                await session.flush()
                logger.info("Created category '%s'", cname)
            cat_map[cname] = row.id

        await session.commit()

        # Assign products.
        products = (
            (await session.execute(
                select(Product).where(Product.store_id == store_id).order_by(Product.id)
            )).scalars().all()
        )

        changed = 0
        orphan_products: list[int] = []
        for p in products:
            target = _match_category(p.name)
            cat_id = cat_map[target]
            if p.category_id != cat_id:
                p.category_id = cat_id
                changed += 1
            # Track products not assigned to any of the 17 named categories.
            if target == "Others":
                orphan_products.append(p.id)

        await session.commit()
        logger.info("Re-categorized %d/%d products for store %s", changed, len(products), store.id)

        if orphan_products:
            logger.warning("%d products fell into 'Others' (ids %s)", len(orphan_products), orphan_products)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--store", type=int, required=True)
    args = parser.parse_args()
    asyncio.run(main(args.store))
