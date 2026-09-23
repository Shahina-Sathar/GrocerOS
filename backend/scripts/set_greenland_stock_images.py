"""Give Greenland's remaining commodity products a stock photo.

These are generic commodities (onion, tomato, dal, spices), not the owner's own
photographs. They are served from gs://greenland-logo/stock/ — a separate path
from /products/, which holds the shop's own photos — so the website can tell
the two apart and never presents stock imagery as a picture of these shelves.

Sources are Wikimedia Commons. Licences and attribution are listed below and
must stay credited wherever these images are shown:

#      8  Parippu            Tur Dal.JPG                                    Public domain
#     11  Sugar              Granulated White Sugar with Large Crystals, Br CC BY-SA 4.0
#     13  Mulaku             Dried Capsicum annuum-Red Chilli Pepper on Nan CC BY-SA 4.0
#     15  Muthira            Sa-horsegram.jpg                               CC BY-SA 3.0
#     21  Puli               Tamarind pulp.jpg                              CC BY-SA 2.0
#     26  Soya               Aesthetic meal maker of Salem.jpg              CC BY-SA 4.0
#     27  Uzhunnu            Black gram with skin.jpg                       CC BY-SA 4.0
#     28  Uluva              Fenugreek seeds(মেথি).JPG                      CC BY-SA 4.0
#     33  Thina              Setaria italica MHNT.BOT.2015.34.19.jpg        CC BY-SA 4.0
#     37  Muthari            Eleusine coracana MHNT.BOT.2015.34.17.jpg      CC BY-SA 4.0
#     43  Nadan moru         Buttermilk-(right)-and-Milk-(left).jpg         CC BY-SA 3.0
#     51  Pineapple          Pineapple fruit 2.jpg                          CC0
#     52  Onion              Red onion bulb.jpg                             CC BY-SA 4.0
#     53  Tomato             Fresh tomatoes 2024.jpg                        CC0
#     56  Venda              Okra, Abelmoschus esculentus, known in many En CC BY-SA 4.0
#     59  Payar              Long Bean.JPG                                  Public domain
#     60  Vellari            Ryerson Market cucumbers on sale.jpg           CC BY-SA 3.0
#     73  Roasted peanut     Roasted peanuts or Nzungu dzakakangiwa.jpg     CC BY-SA 4.0
#    102  Roast kadala       Leblebi.jpg                                    Public domain

Products are matched by id and the current name is checked too, so a stale id
never overwrites the wrong product. Products not listed here keep their image.

Usage (needs DATABASE_URL pointing at the production database):
    cd backend
    .venv/bin/python scripts/set_greenland_stock_images.py            # dry run
    .venv/bin/python scripts/set_greenland_stock_images.py --apply    # write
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
from app.models.product import Product
from app.models.store import Store

logger = logging.getLogger(__name__)

STORE_SLUG = "greenland"
BASE_URL = "https://storage.googleapis.com/greenland-logo/stock"

# product id -> (expected current name, image file in gs://greenland-logo/stock/)
IMAGES: dict[int, tuple[str, str]] = {
    8: ('Parippu', '8-parippu-toordal.webp'),
    11: ('Sugar', '11-sugar.webp'),
    13: ('Mulaku', '13-mulaku-chilli.webp'),
    15: ('Muthira', '15-muthira-horsegram.webp'),
    21: ('Puli', '21-puli-tamarind.webp'),
    26: ('Soya', '26-soya-chunks.webp'),
    27: ('Uzhunnu', '27-uzhunnu-urad.webp'),
    28: ('Uluva', '28-uluva-fenugreek.webp'),
    33: ('Thina', '33-thina-foxtail.webp'),
    37: ('Muthari', '37-muthari-ragi.webp'),
    43: ('Nadan moru', '43-nadanmoru-buttermilk.webp'),
    51: ('Pineapple', '51-pineapple.webp'),
    52: ('Onion', '52-onion.webp'),
    53: ('Tomato', '53-tomato.webp'),
    56: ('Venda', '56-venda-okra.webp'),
    59: ('Payar', '59-payar-longbean.webp'),
    60: ('Vellari', '60-vellari-cucumber.webp'),
    73: ('Roasted peanut', '73-roastedpeanut.webp'),
    102: ('Roast kadala', '102-roastkadala.webp'),
}


def _norm(name: str) -> str:
    return " ".join(name.lower().split())


async def main(apply: bool) -> None:
    async with AsyncSessionLocal() as session:
        store = (await session.execute(select(Store).where(Store.slug == STORE_SLUG))).scalar_one_or_none()
        if store is None:
            logger.error("Store with slug %r not found.", STORE_SLUG)
            raise SystemExit(1)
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
            logger.info("%s id=%-4s %-24s -> %s", "SET " if apply else "WOULD SET", pid, product.name, file)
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


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="Write changes (default is a dry run)")
    args = parser.parse_args()
    asyncio.run(main(apply=args.apply))
