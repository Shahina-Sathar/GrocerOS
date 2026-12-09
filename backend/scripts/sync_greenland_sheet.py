"""Load the shop's product sheet into the catalogue: update what exists, add what is new.

Source: the owner's Google Sheet (tab gid=61898499), fetched as CSV, or a local
CSV passed with --csv. Only columns A-F are read (name, purchase price, selling
price, category, loose/packet, size). Columns G-I ("Generic", "Clean name",
"Notes") drifted out of line with the rows when rows were inserted in October
2026, so they are ignored.

What it does (decisions made 2026-10-18):
- A row whose name matches a product in the store (ignoring case and spacing),
  or an alias below, updates that product's purchase and selling price. Name,
  category, unit and image are left alone. An inactive product that now has a
  selling price is made live (stock stays as counted, so it shows "Out of
  stock" until stock is entered).
- Any other row creates a product, live when it has a selling price, with stock
  0 and a stock row, like the app's own create.
- No duplicates: rows that repeat an earlier row are collapsed, and rows that are
  a second entry for an existing product (DUPLICATE_OF) are skipped and reported.
- One name listed at several sizes or prices (DAIRY MILK x8, KITKAT ₹10/₹30)
  becomes one product per size, named "<name> <size>" (or "<name> ₹<price>"
  when the sheet gives no size), grouped as sizes of one product.
- Categories for new products come from NEW_CATEGORY, not from the sheet's
  category column, which still files Kabani and Maggi under "Fruits &
  Vegetables" and Colgate under "Stationary".
- A price that cannot be read as one number ("Rs 70₹90") is not written and is
  reported instead.

Safe to re-run: a second run finds everything in place and changes nothing.

Usage (DATABASE_URL picks the database):
    cd backend
    .venv/bin/python scripts/sync_greenland_sheet.py            # dry run
    .venv/bin/python scripts/sync_greenland_sheet.py --apply    # write
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import io
import logging
import re
import sys
import urllib.request
from collections import OrderedDict
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

import app.db.base  # noqa: F401  (registers every model)
from app.db.session import AsyncSessionLocal
from app.models.category import Category
from app.models.inventory import Inventory
from app.models.product import Product, ProductType
from app.models.store import Store
from app.models.unit import Unit

logger = logging.getLogger(__name__)

STORE_SLUG = "greenland"
SHEET_CSV_URL = (
    "https://docs.google.com/spreadsheets/d/1nmeNnbw4RTGL4QR75K8zuIjpj7Zc_ZXAwgGAuhOrxOA"
    "/export?format=csv&gid=61898499"
)
BUCKET_URL = "https://storage.googleapis.com/greenland-logo"

# Sheet name -> the existing product it now refers to (the row was renamed in
# the sheet; the old name no longer appears there). Keys are _key() form.
ALIASES: dict[str, str] = {
    "3roses tea": "3Roses",
    "c jeerakam/kg": "C jeerakam",
    "kadamutta (18pces)": "Kadamutta",
    "pampers s": "Pampers M 2s",  # "Pampers  s" at Rs 21, the M 2s price
    "silver cover8*10 100pieces": "Silver cover8*10",
    "gava glass": "Guava glass",
    "banana nendran": "Banana",
    "boost 10g *": "Boost 10g * 720 Sachet",
    "marriegold": "MARIE GOLD 74GM 96PK",  # the Rs 10 pack
    "milkybikies cream": "MILK BIKIS MILK CREAM 113GM 100PK",
}

# Second entries for a product that has its own row in the sheet as well: skipped.
DUPLICATE_OF: dict[str, str] = {
    "nescafe": "NESCAFE 24G",
    "bru coffee": "BRU 40G",
    "goodday cadhew": "GD CASHEW 200GM 20PK",
    "rusk britania": "RUSK BAKE PREMIUM 200GM 32PK",
    "horlicks plain biscuit 300g": "Biscuit Horlicks plain 300g",
    "bun|2pces": "BUN 2PCES",
    "bun|8pces": "Bun 8pces pkt",
    "munh family pack": "MUNCH FAMILY",
    "atta ashirwad": "Aashirvaad Superior MP Atta 1kg",  # both 1kg at Rs 75
}

# One sheet row holding two sizes ("100g, 350g" / "Rs 50, 175"): split by hand.
SPLIT_ROWS: dict[str, list[tuple[str, str, str]]] = {
    # key -> [(product name, purchase, selling)]
    "kisan peanut": [("Kisan peanut 100g", "42", "50"), ("Kisan peanut 350 gram", "157", "175")],
}

# Category for every product this sheet adds (keyed by the created name, _key() form).
NEW_CATEGORY: dict[str, str] = {}


def _cat(category: str, *names: str) -> None:
    for name in names:
        NEW_CATEGORY[_key(name)] = category


def _key(name: str) -> str:
    return " ".join(name.lower().split())


_cat("Fruits", "Banana")
_cat("Vegetables")
_cat("Pulses (Dals)", "curry kadala Bolt")
_cat("Grains & Cereals", "Saboonari Small/kg", "ASHIRWAD SOOJI RAVA ROASTED", "PUTTUPODI AJMI 500g",
     "PUTTUPODI AJMI 1kg", "PATHRI PODIAJMI", "RAGGI POEDER", "ATTA ASHIRWAD", "kuruva Panchamrithm",
     "Sona Kuruva", "BADAM /100G", "CHIYA SEEDS/100G", "GREEN PEAS ROASTED")
_cat("Spices & Condiments", "AYAMODAKAM/100G", "MAGGI CUBE", "HAPPY PICKLE GP", "HAPPY PICKLE PRAWNS 200G",
     "HAPPY PICKLE DATES 200G", "HAPPY MIXED PICKLE 200")
_cat("Oils", "RICEBRAN OIL500ML", "RICEBRAN OIL 1LITRE", "OIL LIBERTY", "COCONUT OIL PRAKRITHI 500ML",
     "COCONUT OIL PRAKRITHI 1Litre", "RKG GHEE 50g", "RKG GHEE100g", "RKG GHEE 200g", "RKG GHEE 500g",
     "RKG GHEE 1kg", "DALDA 100g", "DALDA 200g", "DALDA 500g", "DALDA 1kg")
_cat("Tea & Coffee", "TEA MONIKA /kg")
_cat("Beverages", "GLUCOSE 100g", "GLUCOSE 250g", "TANG POWDER LEMON", "HORLICKS 200g", "HORLICKS 500g",
     "WINKIN BADAM MILKSHAKE", "WINKIN COW CHOCO")
_cat("Biscuits & Cookies", "50*50BISCUIT", "50*50", "CHASKAMASKA BISCUIT", "GOODDAY BUTTER B",
     "CHOCOCHIPS 127GM", "BARCAKE GOBBLES", "MAFINS CUPCAKE", "CHOCOPIE")
_cat("Chocolates & Candies", "KITKAT ₹10", "KITKAT ₹30", "KITKAT FAMILY", "SNICKERS ₹10", "SNICKERS ₹20",
     "GALAXY", "MILKYBAR ₹5", "MILKYBAR ₹10", "MILKYBAR FAMILY", "MUNCH", "MUNCH FAMILY",
     "ISLAND COCONUT DESSERT", "COCONUT BURFI", "BATOOK MINT CHEWING GUM", "DOUBLE MINT SUGARFREE", "ORBIT",
     "ALPENLIEBE STICK", "MENTOS STICK", "SAFARI CARAMEL CRUNCH", "HONEY BALL", "KADALA MITAI ₹5",
     "KADALA MITAI ₹10", "KADALA MITAI ₹20", "KADALA MITAI ₹50", "DAIRY MILK ₹5", "DAIRY MILK ₹10",
     "DAIRY MILK ₹20", "DAIRY MILK ₹36", "DAIRY MILK ₹45", "DAIRY MILK ₹55", "DAIRY MILK ₹58",
     "DAIRY MILK ₹100", "DAIRY MILK Silk", "BOOMER JEL", "NABATI", "LACTO 1 RS PKT")
_cat("Snacks & Mixtures", "BANANA CHIPS ROUND", "BANANA CHIPS LONG", "WAFEESWAFERS")
_cat("Eggs, Meat & Fish")
_cat("Cleaning & Laundry", "Exo Bar BE Ging 45g (+20g)", "Exo Bar BE Ging Rs10 (100g+50g)",
     "Exo Bar BE Ging 90g (3+1 BP)", "Exo BactoScrb Small B1G1", "MOTOMAX SELF SHINE", "SILKY SCRUB VESSALS",
     "CHAMA SCRUB PLASTIC")
_cat("Personal Care & Baby", "whisper choice Ultra 10s", "COLGATE 100G", "KIDS BRUSH COLGATE", "CIBACA",
     "GILLET PRESTO RAZER", "TOPAS RAZOR", "SWISH BLADE", "LAZER RAZOR CONTROL", "SCISSORS AIKA HAIR CUTTING",
     "NAVARATNA OIL", "HERBAL PASTE", "MIRROR 7*5")
_cat("Bath & Body Wash", "CUTEE SOAP", "MEDIMIX GLYCERIN GREEN")
_cat("Household & Vessels", "LIGTER", "LIGHTER SLIM", "MATCHES", "STEEL KNIFE WOODEN HAND",
     "STEEL KNIFE PLASTIC HAND", "STEEL KNIFE", "CHINA TORCH", "MULTI PIN", "TWO PIN", "FISH CUTTER",
     "CAN 10LITRE", "SHIRT HANGER CLASSIC", "SHIRT HANGER PAVAN", "SHIRT HANGER SWAPNA",
     "SCISSORS AIKA 140STEEL SQUARE HANDLE", "SCISSORS PLASTIC HANDLE")
_cat("Stationary", "PAPER CHART", "FLEXQUICK", "A 4 INDEX")

# Sheet category -> catalogue category, used only for a new product missing from
# NEW_CATEGORY (e.g. on a local database that lacks the live catalogue).
SHEET_CATEGORY = {
    "fruits & v egetables": "Vegetables",
    "dairy product": "Dairy Products",
    "skin care & baby": "Personal Care & Baby",
    "sugar, salt, tea, coffee": "Sugar, Salt & Jaggery",
}

# Photos already in the bucket for products this sheet adds (see
# set_greenland_stock_images.py for credits). Keyed by created name, _key() form.
NEW_IMAGES: dict[str, str] = {
    **{_key(f"RKG GHEE {s}"): "stock/off-8901745100012-rkg-ghee.webp" for s in ("50g", "1kg", "200g", "500g")},
    _key("RKG GHEE100g"): "stock/off-8901745100012-rkg-ghee.webp",
    **{_key(f"DALDA {s}"): "stock/off-8901030000812-dalda.webp" for s in ("100g", "200g", "500g", "1kg")},
    _key("TANG POWDER LEMON"): "stock/off-7622201763381-tang-lemon.webp",
    _key("HORLICKS 200g"): "brand/off-8909106052185.webp",
    _key("HORLICKS 500g"): "brand/off-8909106052185.webp",
    _key("KITKAT ₹10"): "brand/off-8901058904741.webp",
    _key("KITKAT ₹30"): "brand/off-8901058904741.webp",
    _key("KITKAT FAMILY"): "brand/off-8901058904741.webp",
    _key("GALAXY"): "stock/off-8902433003677-galaxy.webp",
    _key("MILKYBAR ₹5"): "stock/off-8901058875577-milkybar.webp",
    _key("MILKYBAR ₹10"): "stock/off-8901058875577-milkybar.webp",
    _key("MILKYBAR FAMILY"): "stock/off-8901058875577-milkybar.webp",
    _key("MUNCH"): "brand/off-8901058022162.webp",
    _key("MUNCH FAMILY"): "brand/off-8901058022162.webp",
    _key("DOUBLE MINT SUGARFREE"): "stock/off-8906002488551-doublemint.webp",
    **{_key(f"DAIRY MILK ₹{p}"): "stock/off-7622202346385-dairy-milk.webp"
       for p in ("5", "10", "20", "36", "45", "55", "58", "100")},
    _key("COCONUT BURFI"): "stock/coconut-burfi.webp",
    _key("BANANA CHIPS ROUND"): "stock/banana-chips.webp",
    _key("BANANA CHIPS LONG"): "stock/banana-chips.webp",
    _key("PUTTUPODI AJMI 500g"): "stock/off-8908006779000-ajmi-puttupodi.webp",
    _key("PUTTUPODI AJMI 1kg"): "stock/off-8908006779000-ajmi-puttupodi.webp",
    _key("RAGGI POEDER"): "stock/ragi-flour.webp",
    _key("ATTA ASHIRWAD"): "brand/off-8901725121747.webp",
    _key("MAFINS CUPCAKE"): "stock/muffin.webp",
    _key("Saboonari Small/kg"): "stock/32-saboonari-sago.webp",
}


@dataclass
class Row:
    name: str
    purchase: Decimal | None
    selling: Decimal | None
    sheet_category: str
    loose: bool
    size: str
    line: int
    variant_group: str | None = None
    variant_label: str | None = None


def _price(raw: str) -> tuple[Decimal | None, bool]:
    """Return (price, readable). Blank -> (None, True); two different numbers -> (None, False)."""
    numbers = {Decimal(n) for n in re.findall(r"\d+(?:\.\d+)?", raw.replace(",", " "))}
    if not numbers:
        return None, True
    if len(numbers) > 1:
        return None, False
    return numbers.pop(), True


def read_sheet(text: str) -> tuple[list[Row], list[str]]:
    problems: list[str] = []
    rows: list[Row] = []
    for line, cols in enumerate(csv.reader(io.StringIO(text)), start=1):
        if line == 1 or not cols or not cols[0].strip():
            continue
        cols += [""] * (6 - len(cols))
        name = " ".join(cols[0].split())
        key = _key(name)
        if key in SPLIT_ROWS:
            for split_name, purchase, selling in SPLIT_ROWS[key]:
                rows.append(Row(split_name, Decimal(purchase), Decimal(selling), cols[3], cols[4].strip().lower() == "loose", "", line))
            continue
        purchase, ok_p = _price(cols[1])
        selling, ok_s = _price(cols[2])
        if not ok_p:
            problems.append(f"line {line} {name!r}: purchase price {cols[1]!r} unclear, not written")
        if not ok_s:
            problems.append(f"line {line} {name!r}: selling price {cols[2]!r} unclear, not written")
        rows.append(Row(name, purchase, selling, cols[3].strip(), cols[4].strip().lower() == "loose",
                        cols[5].strip(), line))
    return rows, problems


def resolve_sizes(rows: list[Row]) -> tuple[list[Row], list[str]]:
    """Collapse repeated rows; give one name listed at several sizes a name per size."""
    notes: list[str] = []
    groups: OrderedDict[str, list[Row]] = OrderedDict()
    for row in rows:
        groups.setdefault(_key(row.name), []).append(row)
    out: list[Row] = []
    for key, group in groups.items():
        distinct: list[Row] = []
        for row in group:
            # Same price, and the same size or one left blank ("kaduk /Kg" and "Kaduk").
            same = next((d for d in distinct if d.selling == row.selling
                         and (_key(d.size) == _key(row.size) or not d.size or not row.size)), None)
            if same:
                notes.append(f"line {row.line} {row.name!r}: repeats line {same.line}, collapsed")
            else:
                distinct.append(row)
        if len(distinct) == 1:
            out.append(distinct[0])
            continue
        for row in distinct:
            label = row.size or (f"₹{row.selling.normalize():f}" if row.selling is not None else f"line {row.line}")
            dup_key = f"{key}|{_key(label)}"
            if dup_key in DUPLICATE_OF:
                row.name = f"{row.name}|{label}"  # resolved against DUPLICATE_OF below
            else:
                row.variant_group, row.variant_label = row.name, label
                row.name = f"{row.name} {label}"
            out.append(row)
    return out, notes


# New products the sheet marks "Loose" that are sold one at a time, not weighed.
SOLD_PER_PIECE = {_key(n) for n in ("KIDS BRUSH COLGATE", "LIGTER", "PAPER CHART")}


def _unit_for(row: Row) -> tuple[str, ProductType]:
    size = row.size.lower().replace(" ", "")
    name = row.name.lower().replace(" ", "")
    if size.startswith("/1") or re.search(r"/10+g$", name):  # /100g, /10g: a weighed packet
        return "pkt", ProductType.LOOSE
    if _key(row.name) in SOLD_PER_PIECE:
        return "pcs", ProductType.PACKAGED
    if size == "/kg" or row.loose:
        return "kg", ProductType.LOOSE
    return "pcs", ProductType.PACKAGED


async def main(apply: bool, csv_path: str | None) -> None:
    if csv_path:
        text = Path(csv_path).read_text(encoding="utf-8")
    else:
        with urllib.request.urlopen(SHEET_CSV_URL, timeout=60) as resp:  # noqa: S310 (fixed https URL)
            text = resp.read().decode("utf-8")
    rows, problems = read_sheet(text)
    rows, notes = resolve_sizes(rows)

    async with AsyncSessionLocal() as session:
        store = (await session.execute(select(Store).where(Store.slug == STORE_SLUG))).scalar_one_or_none()
        if store is None:
            logger.error("Store %r not found", STORE_SLUG)
            raise SystemExit(1)
        store_id, store_name = store.id, store.name

        units = {u.symbol: u.id for u in (await session.execute(select(Unit).where(Unit.store_id == store_id))).scalars()}
        categories = {c.name: c.id for c in (await session.execute(select(Category).where(Category.store_id == store_id))).scalars()}
        # Where a name is on several rows, the live one wins: the others are
        # duplicates retired by set_product_variant_groups.py (Egg id 25,
        # Milmaghee 500g id 123) and must stay retired.
        existing: dict[str, Product] = {}
        for p in (await session.execute(select(Product).where(Product.store_id == store_id).order_by(Product.id))).scalars():
            current = existing.get(_key(p.name))
            if current is None or (p.is_active and not current.is_active):
                existing[_key(p.name)] = p

        created = updated = activated = skipped = 0
        new_categories: list[str] = []
        for row in rows:
            key = _key(row.name)
            if row.purchase and row.selling and row.purchase > row.selling:
                problems.append(f"line {row.line} {row.name.split('|')[0]!r}: costs {row.purchase} "
                                f"but sells for {row.selling} - check the sheet")
            if key in DUPLICATE_OF:
                notes.append(f"line {row.line} {row.name.split('|')[0]!r}: second entry for "
                             f"{DUPLICATE_OF[key]!r}, skipped")
                skipped += 1
                continue
            target = ALIASES.get(key)
            product = existing.get(_key(target)) if target else existing.get(key)

            if product is not None:
                changes = []
                if row.purchase is not None and product.purchase_price != row.purchase:
                    changes.append(f"cost {product.purchase_price} -> {row.purchase}")
                    product.purchase_price = row.purchase
                if row.selling is not None and product.selling_price != row.selling:
                    changes.append(f"price {product.selling_price} -> {row.selling}")
                    product.selling_price = row.selling
                if not product.is_active and product.selling_price > 0:
                    changes.append("made live")
                    product.is_active = True
                    activated += 1
                if changes:
                    updated += 1
                    logger.info("%s id=%-4s %-34s %s", "UPDATE" if apply else "WOULD UPDATE",
                                product.id, product.name[:34], "; ".join(changes))
                continue

            name = target or row.name
            category = NEW_CATEGORY.get(_key(name)) or SHEET_CATEGORY.get(_key(row.sheet_category), row.sheet_category.strip())
            if category not in categories:
                cat = Category(store_id=store_id, name=category)
                session.add(cat)
                await session.flush()
                categories[category] = cat.id
                new_categories.append(category)
            unit, ptype = _unit_for(row)
            image = NEW_IMAGES.get(_key(name))
            product = Product(
                store_id=store_id,
                category_id=categories[category],
                unit_id=units[unit],
                name=name,
                product_type=ptype,
                purchase_price=row.purchase or Decimal("0"),
                selling_price=row.selling or Decimal("0"),
                low_stock_threshold=Decimal("0"),
                is_active=bool(row.selling),
                image_url=f"{BUCKET_URL}/{image}" if image else None,
                variant_group=row.variant_group,
                variant_label=row.variant_label,
            )
            session.add(product)
            await session.flush()
            session.add(Inventory(store_id=store_id, product_id=product.id, current_stock=Decimal("0")))
            existing[_key(name)] = product
            created += 1
            if _key(name) not in NEW_CATEGORY and target is None:
                notes.append(f"line {row.line} {name!r}: no category set in NEW_CATEGORY, used {category!r}")
            logger.info("%s %-40s %-22s %-3s cost %-7s price %-7s %-6s %s",
                        "CREATE" if apply else "WOULD CREATE", name[:40], category[:22], unit,
                        row.purchase, row.selling, "live" if row.selling else "hidden", "image" if image else "-")

        for line in problems + notes:
            logger.warning("%s", line)
        logger.info(
            "%s: %d products created, %d updated (%d made live), %d second entries skipped, "
            "%d new categories %s, for store %s (%s).",
            "Applying" if apply else "Dry run", created, updated, activated, skipped,
            len(new_categories), new_categories, store_id, store_name,
        )
        if apply:
            await session.commit()
            logger.info("Committed.")
        else:
            await session.rollback()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="Write changes (default is a dry run)")
    parser.add_argument("--csv", help="Read this CSV instead of fetching the sheet")
    args = parser.parse_args()
    asyncio.run(main(apply=args.apply, csv_path=args.csv))
