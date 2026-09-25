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

Added 2026-09-25, with authors (CC BY and CC BY-SA require crediting them):
#     id  product        Commons file                               licence       author
#     18  Rava           Sa semolina far.jpg                        CC BY-SA 3.0  Sanjay ach
#     30  V jeerakam     Fennel seeds 01.jpg                        CC BY-SA 4.0  NanaYawBotar
#     35  Salt           Comparison of Table Salt with Kitchen Salt CC BY-SA 4.0  Lexlex
#     38  Milk           Glass_of_Milk_(33657535532).jpg            CC BY 2.0     NIAID
#     49  Robest         Cavendish Banana DS.jpg                    CC BY-SA 3.0  Augustus Binu : flickr
#     61  Mathan         Pumpkin in farmers' market in Chandigarh.j CC BY-SA 4.0  Sarbjit Bahga
#    104  Yellow mixture Bombaymix.jpg                              Public domain No machine-readable author provided. J.P
#    111  Waste cover    Black garbage bag.jpg                      Public domain Wiki Farazi

Products are matched by id and the current name is checked too, so a stale id
never overwrites the wrong product. Products not listed here keep their image.

Usage (needs DATABASE_URL pointing at the production database):
    cd backend
    .venv/bin/python scripts/set_greenland_stock_images.py            # dry run
    .venv/bin/python scripts/set_greenland_stock_images.py --apply    # write

  Added 2026-09-25 (second batch). Open Food Facts photos are of real packs,
  contributed under CC BY-SA 3.0; credit "Open Food Facts contributors" with the
  product page (world.openfoodfacts.org/product/<barcode>). The olavada photo is
  cropped to remove its photographer's shop logo, which CC BY-SA permits.
      id  product    source                                       licence       author
      32  Saboonari  Big sago pearls.jpg                          CC0           Fumikas Sagisavas
      76  Olavada    Corn Ribbon Pakoda The Grand Sweets And Snac CC BY-SA 4.0  The Grand Sweets And Snacks
      98  Polo       Open Food Facts 89007976                     CC BY-SA 3.0  Open Food Facts contributors
     118  3Roses     Open Food Facts 8901030985812                CC BY-SA 3.0  Open Food Facts contributors
      24  Kola Jocker Mushqbudji rice grains close-up.jpg          CC0           Zahoor Ahmad Reshi
          (Joker-brand Kolam rice is sold loose; a generic short-grain raw rice.)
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
BUCKET_URL = "https://storage.googleapis.com/greenland-logo"
BASE_URL = f"{BUCKET_URL}/stock"

# product id -> (expected current name, image file in gs://greenland-logo/stock/)
# A file with a folder in it ("brand/98-polo.webp") is taken from the bucket
# root instead. brand/ holds photos of manufacturers' own packs (Polo, 3 Roses):
# kept apart from stock/ (generic commodities) and from products/ (the shop's own
# photographs), so the brand website, which features only products/, never
# presents another company's pack shot as a photo of these shelves.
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
    18: ('Rava', '18-rava-semolina.webp'),
    30: ('V jeerakam', '30-vjeerakam-fennel.webp'),
    35: ('Salt', '35-salt.webp'),
    38: ('Milk', '38-milk.webp'),
    49: ('Robest', '49-robest-banana.webp'),
    61: ('Mathan', '61-mathan-pumpkin.webp'),
    104: ('Yellow mixture', '104-yellow-mixture.webp'),
    111: ('Waste cover', '111-waste-cover.webp'),
    32: ('Saboonari', '32-saboonari-sago.webp'),
    76: ('Olavada', '76-olavada-ribbon-pakoda.webp'),
    98: ('Polo', 'brand/98-polo.webp'),
    118: ('3Roses', 'brand/118-3roses.webp'),
    24: ('Kola Jocker', '24-kola-rice.webp'),
}


# Products still showing a Wikimedia image hotlinked by an older seeding script.
# Reviewed one by one on 2026-09-25 and every one was wrong: fourteen products
# shared one photo of a supermarket shelf, Whisper and Pampers showed a
# vegetable stall, Tide and More Light showed a box of a different detergent
# brand, and "Olavada" showed a monkey. A wrong photo misleads a shopper more
# than the placeholder does, so these are cleared until a correct image exists.
# Only a Wikimedia URL is ever cleared — never a photo in our own buckets.
# product id -> expected current name
CLEAR: dict[int, str] = {
    10: 'Vanpayar',
    20: 'Pinnak',
    24: 'Kola Jocker',
    32: 'Saboonari',
    34: 'Layermash',
    39: 'Richmilk',
    41: 'Sambaram',
    42: 'Milma kattimoru',
    70: 'Milma palada',
    71: 'Kantarikarum (bakery',
    72: 'Poolakolly',
    74: 'Nicering',
    75: 'Masal biscuit',
    76: 'Olavada',
    77: 'Mulla soap powderkg',
    78: 'Mullasoap powder',
    79: 'Mulla lightbar',
    80: 'Mulla bar 200g',
    81: 'Sunwheel1.4 kg',
    84: 'Seven o clocksterling razer',
    85: 'Whisper choice xl 18',
    86: 'Whisper choice xl 6s',
    87: 'Whisper Choice Ultra6s',
    88: 'Whisper Choice ONXXL 6S',
    91: 'TideIR₹10',
    93: 'Pampers xl',
    94: 'Pampers M 2s',
    95: 'Pampers 2s MD',
    96: 'Pampers LG2s',
    97: 'Thakkalinurukk',
    98: 'Polo',
    100: '6 number',
    101: 'Varavu kadala',
    103: 'Poola round',
    106: 'Dispossible glass 150ml',
    107: 'SAS Leaf',
    108: 'Newsprint',
    109: 'Silver cover8*10',
    110: 'Guava glass',
    112: 'Blue cover30*40',
    115: 'Exo Safai Steel',
    116: 'More light bar',
    117: 'More light detergent 4KG',
    118: '3Roses',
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
                    select(Product).where(Product.store_id == store_id, Product.id.in_(set(IMAGES) | set(CLEAR)))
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
            url = f"{BUCKET_URL}/{file}" if "/" in file else f"{BASE_URL}/{file}"
            if product.image_url == url:
                continue
            logger.info("%s id=%-4s %-24s -> %s", "SET " if apply else "WOULD SET", pid, product.name, file)
            product.image_url = url
            changed += 1

        cleared = 0
        for pid, expected_name in CLEAR.items():
            product = products.get(pid)
            if product is None or _norm(product.name) != _norm(expected_name):
                logger.warning("SKIP clear id=%s: found %r, expected %r",
                               pid, product.name if product else None, expected_name)
                continue
            url = product.image_url or ""
            if "wikimedia.org" not in url and "wikipedia.org" not in url:
                continue  # already cleared, or now a real photo: leave it alone
            logger.info("%s id=%-4s %-24s (wrong Wikimedia image)",
                        "CLEAR" if apply else "WOULD CLEAR", pid, product.name)
            product.image_url = None
            cleared += 1

        if apply:
            await session.commit()
        else:
            await session.rollback()
        logger.info("%s %d wrong Wikimedia images.", "Cleared" if apply else "Dry run: would clear", cleared)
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
