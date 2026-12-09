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

  Added 2026-09-30 (third batch, from the shop's cleaned-up product sheet). Files
  are in stock/ under the product id; bun.webp and honey.webp are shared by every
  size. Open Food Facts photos are real Indian packs (CC BY-SA 3.0, "Open Food
  Facts contributors", world.openfoodfacts.org/product/<barcode>, or
  world.openbeautyfacts.org for the soaps); a pack of the same product line in
  another size or edition stands in until the owner photographs the shelf.
      id   product          source                                     licence       author
      10   Vanpayar         Sea Island red peas.jpg                    CC BY-SA 4.0  Roemj9999
      41   Sambaram         Sambaram picture.JPG                       CC BY-SA 4.0  Nithyasrm
     106   Disposable glass Vasos desechables y sus tapas.jpg          CC BY-SA 4.0  Daniel Jim Carballido
     108   Newsprint        Vecteezy stack-of-newspaper 1961329.jpg    CC BY 4.0     Bernerlover
     332   Corn Flour       Cornstarch mixed with water.jpg            CC BY-SA 3.0  kalaya (Picasa)
     437   Coconut bun      Coconut bun.jpg                            CC BY-SA 4.0  Thamizhpparithi Maari
     439+  Bun              HK SSP ... Honey Bakery January 2022 Px3   CC BY-SA 4.0  ADEUCKLWAIHOI 20M62
     404+  Honey            Jar and honey stick.jpg                    CC BY-SA 4.0  Tasmanianbeekeepers
      70   Milma palada     Open Food Facts 8906137051637              CC BY-SA 3.0  Open Food Facts contributors
     445   BRU 40G          Open Food Facts 8901030625381              CC BY-SA 3.0  Open Food Facts contributors
     417   Pepsi can        Open Food Facts 8902080105021 (250ml can)  CC BY-SA 3.0  Open Food Facts contributors
     305   Lux Jasmine      Open Beauty Facts 8901030948237            CC BY-SA 3.0  Open Beauty Facts contributors
     306   Lux Rose         Open Beauty Facts 8901030653926            CC BY-SA 3.0  Open Beauty Facts contributors
     298   Comfort Blue     brand/off-8901030803642.webp (already credited in import_greenland_new_items.py)

  Also uploaded 2026-09-30 for sheet rows not yet in the catalogue (see
  docs/greenland_image_status.csv for which row gets which file); off-<barcode>-*
  files are Open Food Facts (CC BY-SA 3.0, "Open Food Facts contributors"):
      kaduk-mustard.webp         Brown Mustard Seed (Close).jpg            CC BY-SA 4.0  Dsaikia2015
      kadamutta-quail-eggs.webp  Quail eggs, Rostov-on-Don, Russia.jpg     CC BY 4.0     Vyacheslav Argenberg
      muffin.webp                Muffin NIH.jpg                            Public domain National Cancer Institute, Renee Comet
      banana-chips.webp          Kerala banana chips Upperi varuthath.jpg  CC BY-SA 2.0  Ramesh NG
      coconut-burfi.webp         Coconut Burfi Sweet.jpg                   CC BY-SA 4.0  Nitinshrinivas
      ragi-flour.webp            Ragi millet flour.jpg                     CC BY-SA 4.0  Medhi jyoti

  Added 2026-10-18 (fourth batch, products created by sync_greenland_sheet.py),
  Wikimedia Commons, generic photos of the kind of item sold:
      ajwain.webp           Trachyspermum ammi-1-xavier cottage-yercaud-salem-India.jpg  CC BY-SA 4.0  Yercaud-elango
      coconut-oil.webp      Coconut oil bottle ... from Kaleeswari Farm.jpg              CC BY-SA 4.0  deadrat
      fish-scaler.webp      Fish scaling knife-102.jpg                                   CC BY-SA 3.0  Jwh
      led-torch.webp        Fenix P1D LED flashlight (2739718566).jpg                    CC BY 2.0     Darron Birgenheier
      loose-tea.webp        Assam-hajua.jpg                                              CC BY-SA 4.0  Oraola
      plastic-can.webp      Jerrycan type cheap fermentationVessel.JPG                   Public domain KVDP
      razor-blade.webp      Razor blade (358309802).jpg                                  CC BY 2.0     scott feldstein
      scissors.webp         Pair of scissors with black handle, 2015-06-07.jpg           CC BY-SA 4.0  Crisco 1492
      scrub-pads.webp       Haushaltsschwaemme.jpg                                       CC BY-SA 3.0  Moebius1
      clothes-hangers.webp  Clothes hanger.jpg                                           CC BY-SA 4.0  Yuvaldei
  and Open Food / Beauty / Products Facts (CC BY-SA 3.0, "Open Food Facts
  contributors", barcode in the file name): Medimix Transparent, Navratna oil,
  Boost Rs 5 sachet, Good Day Butter, Sunlight Liquid (an 800ml bottle standing
  in for the shop's 1kg pouch).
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
    # 2026-09-30
    10: ('Vanpayar', '10-vanpayar-red-cowpea.webp'),
    41: ('Sambaram', '41-sambaram.webp'),
    70: ('Milma palada', '70-milma-palada.webp'),
    106: ('Dispossible glass 150ml', '106-disposable-cups.webp'),
    108: ('Newsprint', '108-newsprint.webp'),
    298: ('Comfort Blue 18ml South Ed', 'brand/off-8901030803642.webp'),
    305: ('Lux Jasmine Dew 100g', '305-lux-jasmine.webp'),
    306: ('Lux Rose Ritual 100g', '306-lux-rose.webp'),
    332: ('Corn Flour /kg', '332-corn-flour.webp'),
    404: ('HONEY 50 GM', 'honey.webp'),
    405: ('HONEY 100 GM@62', 'honey.webp'),
    417: ('PEPSI CAN 300ML', '417-pepsi-can.webp'),
    437: ('COCONUT BUN', '437-coconut-bun.webp'),
    439: ('Bun 8pces pkt', 'bun.webp'),
    440: ('BUN 2PCES', 'bun.webp'),
    442: ('Honey 25g', 'honey.webp'),
    443: ('HONEY 250G+100g free', 'honey.webp'),
    445: ('BRU 40G', '445-bru.webp'),
    # 2026-10-18
    739: ('AYAMODAKAM/100G', 'ajwain.webp'),
    799: ('COCONUT OIL PRAKRITHI 500ML', 'coconut-oil.webp'),
    800: ('COCONUT OIL PRAKRITHI 1Litre', 'coconut-oil.webp'),
    814: ('FISH CUTTER', 'fish-scaler.webp'),
    808: ('CHINA TORCH', 'led-torch.webp'),
    736: ('TEA MONIKA /kg', 'loose-tea.webp'),
    818: ('CAN 10LITRE', 'plastic-can.webp'),
    810: ('SWISH BLADE', 'razor-blade.webp'),
    817: ('SCISSORS PLASTIC HANDLE', 'scissors.webp'),
    822: ('SILKY SCRUB VESSALS', 'scrub-pads.webp'),
    823: ('CHAMA SCRUB PLASTIC', 'scrub-pads.webp'),
    819: ('SHIRT HANGER CLASSIC', 'clothes-hangers.webp'),
    820: ('SHIRT HANGER PAVAN', 'clothes-hangers.webp'),
    821: ('SHIRT HANGER SWAPNA', 'clothes-hangers.webp'),
    828: ('MEDIMIX GLYCERIN GREEN', 'off-8906057531004-medimix-transparent.webp'),
    724: ('NAVARATNA OIL', 'off-8901248104906-navratna-oil.webp'),
    381: ('Boost 10g * 720 Sachet', 'off-8909106018327-boost-sachet.webp'),
    731: ('GOODDAY BUTTER B', 'off-8901063092822-goodday-butter.webp'),
    311: ('Sunlight Liquid 1kg Pouch', 'off-8901030888847-sunlight-liquid.webp'),
}


# Products saved inactive by import_greenland_new_items.py (no price yet), so
# their ids are not known here: matched by exact name in the store, and only
# given an image while they have none. All are Open Food Facts photos of real
# Indian packs (CC BY-SA 3.0, "Open Food Facts contributors", barcode in the file
# name); the 250ml Vim bottle stands in for the 115ml and 190ml packs.
# name -> image file in gs://greenland-logo/stock/
IMAGES_BY_NAME: dict[str, str] = {
    'Vim Drp Dishwash Active Gel Yellow 500ml': 'off-8909106018006-vim-gel-500ml.webp',
    'Vim Drp Ylw DW Btl 250ml Atvgel CP': 'off-8909106017993-vim-gel-250ml.webp',
    'Vim Drp DW Lmn Act Gel 115ml CP': 'off-8909106017993-vim-gel-250ml.webp',
    'Vim Liquid 190ml Pouch': 'off-8909106017993-vim-gel-250ml.webp',
    'BNC Cream Elaichi Delight 50g': 'off-8909081001178-bounce-elaichi.webp',
    'BNC Crm Pineapple Zing 50g': 'off-8909081001192-bounce-pineapple.webp',
    'GD CHOCOCHIPS 200GM 30PK': 'off-8901063004207-goodday-chocochip.webp',
    'CROISSANT COCOA 45GM 45PK': 'off-8901063032446-treat-croissant-cocoa.webp',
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

        by_name = {
            _norm(p.name): p
            for p in (
                await session.execute(
                    select(Product).where(
                        Product.store_id == store_id, Product.name.in_(list(IMAGES_BY_NAME))
                    )
                )
            ).scalars()
        }
        for name, file in IMAGES_BY_NAME.items():
            product = by_name.get(_norm(name))
            if product is None:
                logger.warning("SKIP %r: not found in store %s", name, store_id)
                skipped += 1
                continue
            if product.image_url:
                continue  # never replace an image someone has already set
            logger.info("%s id=%-4s %-24s -> %s", "SET " if apply else "WOULD SET", product.id, product.name, file)
            product.image_url = f"{BASE_URL}/{file}"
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
