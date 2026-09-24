"""Group Greenland's existing SKUs into shopper-facing products.

The shop lists every size as its own product, which is right for stock and
billing but wrong for a shopper: "Milmaghee 100g", "Milmaghee 200g" and
"Milmaghee 500g" are three cards to scroll past when they are one product in
three sizes. Setting `variant_group` + `variant_label` collapses them into one
card with sizes to pick, while each size stays a real product.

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
}

# Listed for the owner's judgement rather than applied. These look like families
# but may be genuinely different products, and two of the Pampers rows look like
# the same size at different prices.
NEEDS_A_DECISION: dict[str, list[tuple[int, str]]] = {
    "Whisper Choice (different absorbency as well as count?)": [
        (86, "Whisper choice xl 6s"),
        (87, "Whisper Choice Ultra6s"),
        (88, "Whisper Choice ONXXL 6S"),
        (85, "Whisper choice xl 18"),
    ],
    "Pampers (94 and 95 both look like medium, at ₹21 and ₹27)": [
        (94, "Pampers M 2s"),
        (95, "Pampers 2s MD"),
        (96, "Pampers LG2s"),
        (93, "Pampers xl"),
    ],
    "Mulla (bars and soap powder are different products)": [
        (80, "Mulla bar 200g"),
        (79, "Mulla lightbar"),
        (78, "Mullasoap powder"),
        (77, "Mulla soap powderkg"),
    ],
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
        by_name[_norm(product.name)].append(product)

    duplicates = {k: v for k, v in by_name.items() if len(v) > 1}
    if not duplicates:
        logger.info("No duplicate product names found.")
        return

    logger.warning("")
    logger.warning("DUPLICATE ROWS — decide which to keep before grouping:")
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


def _report_undecided() -> None:
    logger.info("")
    logger.info("NOT GROUPED — these need your judgement, tell me and I'll add them:")
    for heading, rows in NEEDS_A_DECISION.items():
        logger.info("   %s", heading)
        for pid, name in rows:
            logger.info("      id=%-4s %s", pid, name)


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
                    .where(Product.store_id == store.id, Product.is_active.is_(True))
                )
            ).scalars()
        )
        by_id = {p.id: p for p in all_products}

        changed = skipped = 0
        for pid, (expected_name, group, label) in GROUPS.items():
            product = by_id.get(pid)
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
            "%s %d products (%d skipped) for store %s (%s).",
            "Grouping" if apply else "Dry run: would group",
            changed,
            skipped,
            store.id,
            store.name,
        )
        _report_undecided()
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
