"""Group Greenland's existing SKUs into shopper-facing products.

The shop lists every size as its own product, which is right for stock and
billing but wrong for a shopper: "Milmaghee 100g", "Milmaghee 200g" and
"Milmaghee 500g" are three cards to scroll past when they are one product in
three sizes. Setting `variant_group` + `variant_label` collapses them into one
card with sizes to pick, while each size stays a real product.

It first retires duplicate rows (RETIRE) — the same product entered more than
once — so a leftover copy does not sit as its own card beside its group.

This is a one-off pass over the catalogue as it stands. Products added later get
grouped from the admin product form, which offers the group names already in use.

WHY THIS IS A HAND-WRITTEN TABLE, NOT A PARSER. Reading the sizes out of the
names was measured against the real 131-product catalogue and does not work: it
found 5 candidate groups, 3 of which were duplicate rows rather than sizes, and
missed most real families because the names disagree with each other —
"Milmaghee 100g" next to "Milma ghee 50g", "Disposable glass 210ml" next to
"Dispossible glass 150ml", "Kisan Peanut 100g" next to "Kisan peanut 350 gram".
Pampers and Whisper sizes ("M 2s", "LG2s", "xl", "Ultra6s") follow no pattern at
all. A parser would also regroup the shop silently whenever a name was corrected.

Each entry is matched by id AND checked against the current name, so a stale id
can never relabel the wrong product. Anything not listed is left alone.

Usage (needs DATABASE_URL pointing at the production database):
    cd backend
    .venv/bin/python scripts/set_product_variant_groups.py            # dry run
    .venv/bin/python scripts/set_product_variant_groups.py --apply    # write
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db.session import AsyncSessionLocal
from app.models.product import Product
from app.models.store import Store

logger = logging.getLogger(__name__)

STORE_SLUG = "greenland"

# product id -> (expected current name, group shown to shoppers, size on the button)
#
# Only families that are genuinely one product in different sizes. Deliberately
# NOT grouped: the four brooms (coco 5D / Gala / Indonesia / Sarfars Gold) and
# the Milma dairy line (butter / curd / palada / kattimoru) are separate
# products that merely share a word, and "Mulla" covers both bars and soap
# powder. Grouping those would hide real products behind a size button.
GROUPS: dict[int, tuple[str, str, str]] = {
    # Milma ghee — note 122 is spelled differently from the rest, which is
    # exactly why this is a table and not a parser.
    122: ("Milma ghee 50g", "Milma Ghee", "50g"),
    69: ("Milmaghee 100g", "Milma Ghee", "100g"),
    68: ("Milmaghee 200g", "Milma Ghee", "200g"),
    67: ("Milmaghee 500g", "Milma Ghee", "500g"),
    # Kisan peanut
    120: ("Kisan Peanut 100g", "Kisan Peanut", "100g"),
    121: ("Kisan peanut 350 gram", "Kisan Peanut", "350g"),
    # ARK mop
    133: ("ARK MOP 300G", "ARK Mop", "300g"),
    130: ("ARK Mop 400g", "ARK Mop", "400g"),
    # Disposable glasses — 106's name is misspelled in the catalogue; the group
    # name is what shoppers see, so the typo stops being visible.
    106: ("Dispossible glass 150ml", "Disposable Glass", "150ml"),
    105: ("Disposable glass 210ml", "Disposable Glass", "210ml"),
    # Exo bar, sold by price point rather than weight.
    113: ("Exobar₹5", "Exo Bar", "₹5"),
    114: ("Exo bar ₹30", "Exo Bar", "₹30"),
    # ── Added 2026-09-25, from the batch imported by import_greenland_new_items.py.
    # Several are still inactive (no price yet); grouping them now means each
    # joins its card the moment it is switched on.
    # Britannia Marie Gold
    425: ('MARIE GOLD 74GM 96PK', 'Britannia Marie Gold', '74g'),
    422: ('MARIE GOLD 152.5GM 48PK', 'Britannia Marie Gold', '152.5g'),
    423: ('MARIE GOLD 200GM 30PK', 'Britannia Marie Gold', '200g'),
    424: ('MARIE GOLD 250GM 36PK', 'Britannia Marie Gold', '250g'),
    # Maggi Masala Noodles
    400: ('MAGGI RS 15', 'Maggi Masala Noodles', '₹15'),
    399: ('MAGGI RS 30', 'Maggi Masala Noodles', '₹30'),
    401: ('MAGGI 24PC RS 60', 'Maggi Masala Noodles', '₹60'),
    # 7UP
    412: ('SEVEN UP 250 ML', '7UP', '250ml'),
    394: ('400ML 7UP RS 20', '7UP', '400ml'),
    411: ('7UP 1.25L PET 15*R', '7UP', '1.25L'),
    # Comfort Fabric Conditioner
    298: ('Comfort Blue 18ml South Ed', 'Comfort Fabric Conditioner', 'Blue 18ml'),
    301: ('Comfort Fab Conditioner Pink 210ml New', 'Comfort Fabric Conditioner', 'Pink 210ml'),
    299: ('Comfort Fab Con Blue 430ml South', 'Comfort Fabric Conditioner', 'Blue 430ml'),
    300: ('Comfort Fab Con Green 860ml New', 'Comfort Fabric Conditioner', 'Green 860ml'),
    # Slice Mango
    415: ('SLICE 250ML PET', 'Slice Mango', '250ml'),
    414: ('SLICE MANGO 600ML', 'Slice Mango', '600ml'),
    # Sunfeast Glucose Biscuits
    372: ('Sunfeast Glucose Biscuits 88g', 'Sunfeast Glucose Biscuits', '88g'),
    374: ('Sunfeast Glucose Biscuits 256g', 'Sunfeast Glucose Biscuits', '256g'),
    # Horlicks Biscuits
    383: ('Horlicks Plain Biscuit 35g', 'Horlicks Biscuits', '35g'),
    382: ('Horlicks Plain Biscuit 150g', 'Horlicks Biscuits', '150g'),
    119: ('Biscuit Horlicks plain 300g', 'Horlicks Biscuits', '300g'),
    # Dove Serum Bar
    303: ('Dove Serum Beauty Bar 50g', 'Dove Serum Bar', '50g'),
    302: ('Dove Serum Bar 100g', 'Dove Serum Bar', '100g'),
    # Vim Dishwash Gel
    318: ('Vim Drp DW Lmn Act Gel 115ml CP', 'Vim Dishwash Gel', '115ml'),
    320: ('Vim Liquid 190ml Pouch', 'Vim Dishwash Gel', '190ml pouch'),
    319: ('Vim Drp Ylw DW Btl 250ml Atvgel CP', 'Vim Dishwash Gel', '250ml'),
    317: ('Vim Drp Dishwash Active Gel Yellow 500ml', 'Vim Dishwash Gel', '500ml'),
    # LG Kayam
    343: ('LG Kayam 60gm', 'LG Kayam', '60g'),
    322: ('LG Kayam 100gm', 'LG Kayam', '100g'),
    # Yippee Magic Masala Noodles
    377: ('Yippee Magic Msl Noodles 70g Sprinkpr', 'Yippee Magic Masala Noodles', '70g'),
    378: ('Yippee Magic Masala Noodles 140g', 'Yippee Magic Masala Noodles', '140g'),
    # Vim Bar
    315: ('Vim 145g (Up to 30% Free)', 'Vim Bar', '145g'),
    316: ('Vim Bar FW 275g', 'Vim Bar', '275g'),
    # Surf Excel Easy Wash
    314: ('Surf XL EW 70g 6T', 'Surf Excel Easy Wash', '70g'),
    310: ('SFXL EW 1kg Cntrs S BVI', 'Surf Excel Easy Wash', '1kg'),
    # Dettol Antiseptic Liquid
    345: ('Dettol 60ml MRP-45.63 New', 'Dettol Antiseptic Liquid', '60ml'),
    346: ('Dettol 125ml MRP-91.33', 'Dettol Antiseptic Liquid', '125ml'),
    # NutriChoice Thin Arrowroot
    429: ('NC THIN ARROWROOT 139GM 60PK', 'NutriChoice Thin Arrowroot', '139g'),
    430: ('NC THIN ARROWROOT 300GM 16PK', 'NutriChoice Thin Arrowroot', '300g'),
    # Pepsi
    413: ('PEPSI COLA 250 ml', 'Pepsi', '250ml'),
    417: ('PEPSI CAN 300ML', 'Pepsi', '300ml can'),
}

# Decided by the shop on 2026-09-25: these are DIFFERENT PRODUCTS, not sizes of
# one product, so they stay as separate cards and are deliberately absent from
# GROUPS above. Listed so nobody "helpfully" groups them later.
#   Whisper Choice: Ultra 6s / XL 6s / XL 18 / ON XXL 6s   (ids 87, 86, 85, 88)
#   Pampers:        M 2s / 2s MD / LG 2s / XL                (ids 94, 95, 96, 93)
#   Mulla:          bar 200g / light bar / soap powders       (ids 80, 79, 78, 77)

# Duplicate rows: the same product entered more than once. The shop said to keep
# any one; the one kept is chosen so nothing is lost that matters.
# id retired -> (expected current name, id kept)
#
# Retiring = is_active false, exactly what the admin's delete button does. The
# row and its sales history stay; it just leaves the shop and the admin lists.
# Stock on a retired row is NOT moved to the kept row: whether three mop rows
# with 2 each means 6 mops or 2 mops entered three times can only be answered by
# counting the shelf, and overstating stock would let the shop sell what it
# does not have. The script prints how much stock leaves the shop so it can be
# corrected in admin if the shelf says otherwise.
RETIRE: dict[int, tuple[str, int]] = {
    # Identical rows; 130 is the one GROUPS uses.
    131: ("ARK Mop 400g", 130),
    132: ("ARK Mop 400g", 130),
    # 36 holds the stock (775); 25 has none.
    25: ("Egg", 36),
    # 85 has more stock (3 vs 2).
    89: ("Whisper Choice XL 18", 85),
    # 67 (Rs 377, sold per piece) matches its 100g/200g siblings. 123 (Rs 390)
    # is set up in grams, which lets the shop sell half a jar. 67's price stays.
    123: ("Milmaghee 500g", 67),
}


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def _report_duplicates(products: list[Product]) -> None:
    """Name rows that look like the same product entered more than once.

    These matter before grouping, not after: stock is split across the rows, so
    a shopper sees "Only 2 left" on each of three identical mop entries, and two
    Milmaghee 500g rows sell at different prices depending on which card the
    shopper lands on. Inside a group they would show as repeated identical
    buttons. Reported only — deciding which row to keep is the shop's call.
    """
    by_name: dict[str, list[Product]] = defaultdict(list)
    for product in products:
        if product.is_active:
            by_name[_norm(product.name)].append(product)

    duplicates = {k: v for k, v in by_name.items() if len(v) > 1}
    if not duplicates:
        logger.info("No duplicate product names found.")
        return

    logger.warning("")
    logger.warning("DUPLICATE ROWS STILL ACTIVE — add them to RETIRE:")
    for rows in duplicates.values():
        prices = {str(p.selling_price) for p in rows}
        for p in rows:
            stock = p.inventory.current_stock if p.inventory else 0
            logger.warning(
                "   id=%-4s %-26s Rs %-8s stock=%s", p.id, p.name, p.selling_price, stock
            )
        if len(prices) > 1:
            logger.warning("      ^ these sell at DIFFERENT PRICES: %s", ", ".join(sorted(prices)))
        logger.warning("")


async def main(apply: bool) -> None:
    async with AsyncSessionLocal() as session:
        store = (
            await session.execute(select(Store).where(Store.slug == STORE_SLUG))
        ).scalar_one_or_none()
        if store is None:
            logger.error("Store %r not found", STORE_SLUG)
            return

        all_products = list(
            (
                await session.execute(
                    select(Product)
                    .options(selectinload(Product.inventory))
                    .where(Product.store_id == store.id)
                )
            ).scalars()
        )
        by_id = {p.id: p for p in all_products}

        # ── 1. Retire duplicate rows, before grouping ─────────────────────────
        retired = 0
        stock_leaving: list[str] = []
        for pid, (expected_name, keep_id) in RETIRE.items():
            product, kept = by_id.get(pid), by_id.get(keep_id)
            if product is None or _norm(product.name) != _norm(expected_name):
                logger.warning(
                    "SKIP retire id=%s: found %r, expected %r",
                    pid, product.name if product else None, expected_name,
                )
                continue
            if kept is None or not kept.is_active or _norm(kept.name) != _norm(expected_name):
                # Never retire a duplicate unless its twin is really there.
                logger.warning("SKIP retire id=%s: the row to keep (id=%s) is not active", pid, keep_id)
                continue
            if not product.is_active:
                continue  # already retired on an earlier run
            stock = product.inventory.current_stock if product.inventory else 0
            logger.info(
                "%s id=%-4s %-26s Rs %-7s stock=%-6s (keeping id=%s, Rs %s, stock=%s)",
                "RETIRE" if apply else "WOULD RETIRE",
                pid, product.name, product.selling_price, stock,
                keep_id, kept.selling_price,
                kept.inventory.current_stock if kept.inventory else 0,
            )
            if stock:
                stock_leaving.append(f"{product.name} (id={pid}): {stock}")
            product.is_active = False
            retired += 1

        # ── 2. Group sizes of the same product ────────────────────────────────
        changed = skipped = 0
        for pid, (expected_name, group, label) in GROUPS.items():
            product = by_id.get(pid)
            # Inactive is fine: a group only shows its live sizes, and a size that
            # is switched on later joins its card by itself.
            if product is None:
                logger.warning("SKIP id=%s (%s): not found in store %s", pid, expected_name, store.id)
                skipped += 1
                continue
            if _norm(product.name) != _norm(expected_name):
                logger.warning("SKIP id=%s: name is %r, expected %r", pid, product.name, expected_name)
                skipped += 1
                continue
            if product.variant_group == group and product.variant_label == label:
                continue
            logger.info(
                "%s id=%-4s %-26s -> %s / %s",
                "SET " if apply else "WOULD SET",
                pid,
                product.name,
                group,
                label,
            )
            product.variant_group = group
            product.variant_label = label
            changed += 1

        # Report before commit/rollback: both expire every loaded row, and
        # reading an expired attribute afterwards makes async SQLAlchemy try a
        # lazy reload it cannot do (MissingGreenlet).
        logger.info(
            "%s %d duplicate rows.", "Retiring" if apply else "Dry run: would retire", retired
        )
        if stock_leaving:
            logger.info("Stock on retired rows leaves the shop (not added to the kept row):")
            for line in stock_leaving:
                logger.info("   %s", line)
        logger.info(
            "%s %d products (%d skipped) for store %s (%s).",
            "Grouping" if apply else "Dry run: would group",
            changed,
            skipped,
            store.id,
            store.name,
        )
        _report_duplicates(all_products)

        if apply:
            await session.commit()
            logger.info("Committed.")
        else:
            await session.rollback()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--apply", action="store_true", help="Write changes (default is a dry run)")
    args = parser.parse_args()
    asyncio.run(main(apply=args.apply))
