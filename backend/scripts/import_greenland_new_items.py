"""Add the shop's next batch of products, and update prices on ones it already has.

The shop sent a list of about 160 items it stocks but had not entered yet, with
names, selling prices where known, a category and an item type. Purchase price,
stock and barcodes were not collected yet. This saves what is known so the
catalogue and images exist, and the rest is filled in from admin.

Decisions the shop made (2026-09-25):
- Items WITH a selling price go live; items without one are saved inactive.
  Purchase price is stored as 0 until entered. Stock starts at 0, so live
  items show "Out of stock" until stock is counted in; nothing can be ordered
  that the shop has not counted.
- Categories come from the item-type column, not the sheet's category column
  (which filed Dettol and Maggi under "Fruits & V egetables"). Four new
  categories are created where nothing fitted: Ice Creams, Oils, Instant Food,
  Tea & Coffee.
- Items the shop already sells update that product's selling price instead of
  creating a duplicate.

Two items with a price are nevertheless saved inactive, because the price
looks wrong: Dettol 125ml at Rs 33 (its MRP is Rs 91.33, and the 60ml is Rs 45),
and the coconut scraper listed as "430/380". A duplicate row ("Morelight LD 1L
Refill Pouch (Item 2)") is created once.

Safe to re-run: an item whose name already exists in the store is skipped, and a
price already at the new value is left alone. Nothing outside these lists is
touched. Image credits for the files referenced below are in
set_greenland_stock_images.py and in the gcs object paths (stock/ = generic
licensed photos, brand/ = Open Food Facts photos of real packs).

Image credits (both licences require them):

stock/ - Wikimedia Commons:
    new-basmatiricegrains.webp       CC BY 2.0     cookbookman17                      Basmati Rice India, raw.jpg
    new-blackpeppercorns.webp        CC0           Misterneedlemouse                  Tellicherry Black Peppercorns.jpg
    new-carawayseeds.webp            CC BY-SA 3.0  OttawaAC                           Caraway Seed.jpg
    new-cashewnuts.webp              CC0           Ranjithkumar Murugesan             CASHEW NUTS.jpg
    new-clovesspice.webp             CC BY-SA 4.0  Jacek Halicki                      2023 Goździki.jpg
    new-creambun.webp                CC BY 2.0 kr  최손                                 Cream bread 2.jpg
    new-driedgreenpeas.webp          CC BY-SA 4.0  Gaurav Dhwaj Khadka                Dried Green Peas.jpg
    new-driedredchillies.webp        CC BY 2.0     Richard Mortel                     Dried chillies 4.jpg
    new-greencardamompods.webp       CC0           Misterneedlemouse                  Green Cardamom Pods.jpg
    new-macespice.webp               CC BY-SA 3.0  Rainer Z ...                       Macis-1.jpg
    new-plasticwaterbottle.webp      CC0           Jiafei Slay Queen                  Bottle of Water.jpg
    new-ponnirice.webp               CC BY-SA 3.0  Thamizhpparithi Maari              A closeup of Ponni Rice.JPG
    new-rocksugarcrystals.webp       CC BY-SA 4.0  Dietmar Rabich                     Kandiszucker -- 2018 -- 3588.jpg
    new-rusktoast.webp               CC BY-SA 3.0  No machine-readable author provide Zwieback-1.jpg
    new-splitmungdal.webp            CC BY-SA 3.0  Sudeshna Banerjee                  Moong Dal.jpg
    new-turmericpowder.webp          CC BY-SA 3.0  Simon A. Eugster                   Curcuma longa roots.jpg
    new-watermelon.webp              CC BY-SA 3.0  فارس البلغم                        البطيخ الأحمر.JPG
    new-whitebreadloafslic.webp      CC BY 2.0     Mike Finn                          Tin Loaf - one slash in the crust.jpg
    new-wholewheatbreadloa.webp      CC BY-SA 2.0  Veganbaking.net                    Vegan no-knead whole wheat bread loaf, sliced, Septembe

brand/ - Open Food Facts, CC BY-SA 3.0, "Open Food Facts contributors";
the source page is world.openfoodfacts.org/product/<barcode in the file name>:
    off-0840222000149.webp   LG Hing Powder (asafoetida)
    off-50158980.webp        Dettol antibacterial soap Original
    off-89009949.webp        Nescafe Classic Instant coffee
    off-8901030535697.webp   Maha Bar
    off-8901030718953.webp   Horlick biscuit
    off-8901030803642.webp   Fabric Conditioner
    off-8901030930942.webp   comfort fabric conditioner
    off-8901058022162.webp   Nestle Munch Pouch 160 g
    off-8901058023800.webp   Maggi 2-minute noodles Masala
    off-8901058904741.webp   Nestle kit Kat (Ind)
    off-8901063016606.webp   50-50 sweet and salt
    off-8901063017481.webp   50-50 Maska Chaska
    off-8901063023901.webp   Marie Gold
    off-8901063032484.webp   Britannia treat Croissant Mixed Fruit
    off-8901063035232.webp   Milk Bikis - Milk Sandwich
    off-8901063035256.webp   milk bikis
    off-8901063093287.webp   Good Day Cashew Cookies
    off-8901063155442.webp   Tiger Krunch ChocoChips
    off-8901396354604.webp   DETTOL 550ML
    off-8901725005863.webp   Magic Masala Noodles
    off-8901725007508.webp   Bingo! Potato Chips Chilli Sprinkled
    off-8901725012953.webp   sunfeast Marie light 10 MRP
    off-8901725015275.webp   Dark Fantasy Choco fills
    off-8901725113551.webp   Sunfeast Glucose Biscuits
    off-8901725121747.webp   Superior MP Atta
    off-8902080000852.webp   Litchi delight
    off-8902080002283.webp   7up
    off-8902080104581.webp   Pepsi
    off-8902080404575.webp   Mango Slice 1.75ltr
    off-8902080495023.webp   Sting Energy Drink
    off-8902080504046.webp   Aquafina
    off-8902080704057.webp   Lehar Soda 750ml pet
    off-8904057303539.webp   Butterscotch Ice cream
    off-8909106026346.webp   Surf Excel Easy Wash Blue
    off-8909106050426.webp   Surf Excel Matic Front Load Liquid Deter
    off-8909106052185.webp   Classic Malt
    (moong dal photo cropped to remove a watermark, which CC BY-SA permits)

Usage (needs DATABASE_URL pointing at the production database):
    cd backend
    .venv/bin/python scripts/import_greenland_new_items.py            # dry run
    .venv/bin/python scripts/import_greenland_new_items.py --apply    # write
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import re
import sys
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
BUCKET_URL = "https://storage.googleapis.com/greenland-logo"

# ── DATA (generated from the shop's list; edit with care) ─────────────────────
# name, category, unit symbol, product type, selling price, live?, image path or None
NEW: list[tuple[str, str, str, str, str, bool, str | None]] = [
    ('Morelight LD 1L Refill Pouch', 'Cleaning & Laundry', 'pcs', 'packaged', '99.00', True, None),
    ('Ujala C&S Floral Fusion 100gm', 'Cleaning & Laundry', 'pcs', 'packaged', '36.00', True, None),
    ('Ujala Y&F (Aura) 900ml BTL', 'Cleaning & Laundry', 'pcs', 'packaged', '235.00', True, None),
    ('Turmeric Powder x 100g Pouch', 'Spices & Condiments', 'pcs', 'packaged', '38.00', True, 'stock/new-turmericpowder.webp'),
    ('Cumin Powder 100g Pouch', 'Spices & Condiments', 'pcs', 'packaged', '65.00', True, None),
    ('Comfort Blue 18ml South Ed', 'Cleaning & Laundry', 'pcs', 'packaged', '4.00', True, None),
    ('Comfort Fab Con Blue 430ml South', 'Cleaning & Laundry', 'pcs', 'packaged', '125.00', True, 'brand/off-8901030803642.webp'),
    ('Comfort Fab Con Green 860ml New', 'Cleaning & Laundry', 'pcs', 'packaged', '245.00', True, 'brand/off-8901030930942.webp'),
    ('Comfort Fab Conditioner Pink 210ml New', 'Cleaning & Laundry', 'pcs', 'packaged', '62.00', True, None),
    ('Dove Serum Bar 100g', 'Bath & Body Wash', 'pcs', 'packaged', '62.00', True, None),
    ('Dove Serum Beauty Bar 50g', 'Bath & Body Wash', 'pcs', 'packaged', '32.00', True, None),
    ('LB Neem & Aloe Soap 40g - L', 'Bath & Body Wash', 'pcs', 'packaged', '10.00', True, None),
    ('Lux Jasmine Dew 100g', 'Bath & Body Wash', 'pcs', 'packaged', '40.00', True, None),
    ('Lux Rose Ritual 100g', 'Bath & Body Wash', 'pcs', 'packaged', '40.00', True, None),
    ('Moti Chandan Luxury Soap 75g', 'Bath & Body Wash', 'pcs', 'packaged', '41.00', True, None),
    ('Rexona Bathing Bar Soap 100g', 'Bath & Body Wash', 'pcs', 'packaged', '44.00', True, None),
    ('Rin Bar Catapult FW 130g+10g', 'Cleaning & Laundry', 'pcs', 'packaged', '10.00', True, None),
    ('SFXL EW 1kg Cntrs S BVI', 'Cleaning & Laundry', 'pcs', 'packaged', '189.00', True, 'brand/off-8909106026346.webp'),
    ('Sunlight Liquid 1kg Pouch', 'Cleaning & Laundry', 'pcs', 'packaged', '99.00', True, None),
    ('Sunlight NTR Powder 105g', 'Cleaning & Laundry', 'pcs', 'packaged', '10.00', True, None),
    ('Surf XL Mtc Liq FL 1kg Pouch', 'Cleaning & Laundry', 'pcs', 'packaged', '0.00', False, 'brand/off-8909106050426.webp'),
    ('Surf XL EW 70g 6T', 'Cleaning & Laundry', 'pcs', 'packaged', '0.00', False, 'brand/off-8909106026346.webp'),
    ('Vim 145g (Up to 30% Free)', 'Cleaning & Laundry', 'pcs', 'packaged', '0.00', False, 'brand/off-8901030535697.webp'),
    ('Vim Bar FW 275g', 'Cleaning & Laundry', 'pcs', 'packaged', '0.00', False, 'brand/off-8901030535697.webp'),
    ('Vim Drp Dishwash Active Gel Yellow 500ml', 'Cleaning & Laundry', 'pcs', 'packaged', '0.00', False, None),
    ('Vim Drp DW Lmn Act Gel 115ml CP', 'Cleaning & Laundry', 'pcs', 'packaged', '0.00', False, None),
    ('Vim Drp Ylw DW Btl 250ml Atvgel CP', 'Cleaning & Laundry', 'pcs', 'packaged', '0.00', False, None),
    ('Vim Liquid 190ml Pouch', 'Cleaning & Laundry', 'pcs', 'packaged', '0.00', False, None),
    ('Paripp Doller', 'Pulses (Dals)', 'kg', 'loose', '140.00', True, 'stock/8-parippu-toordal.webp'),
    ('LG Kayam 100gm', 'Spices & Condiments', 'pcs', 'packaged', '180.00', True, 'brand/off-0840222000149.webp'),
    ('Cherupayar Paripp 30kg', 'Pulses (Dals)', 'kg', 'loose', '150.00', True, 'stock/new-splitmungdal.webp'),
    ('Greenpeas Natural', 'Pulses (Dals)', 'kg', 'loose', '80.00', True, 'stock/new-driedgreenpeas.webp'),
    ('Indiagate White /kg', 'Grains & Cereals', 'kg', 'loose', '140.00', True, 'stock/new-basmatiricegrains.webp'),
    ('Soyabeen Small', 'Grains & Cereals', 'kg', 'loose', '130.00', True, 'stock/26-soya-chunks.webp'),
    ('Tiger Red Colour 100gm', 'Spices & Condiments', 'pcs', 'packaged', '70.00', True, None),
    ('Bush Yellow Colour 100gm', 'Spices & Condiments', 'pcs', 'packaged', '70.00', True, None),
    ('Ponni Five Star,/kg', 'Grains & Cereals', 'kg', 'loose', '64.00', True, 'stock/new-ponnirice.webp'),
    ('Oil Liberty 1Ltr', 'Oils', 'pcs', 'packaged', '160.00', True, None),
    ('Sun Liberty 500ml', 'Oils', 'pcs', 'packaged', '95.00', True, None),
    ('Corn Flour /kg', 'Grains & Cereals', 'kg', 'loose', '70.00', True, None),
    ('Kurumulak/100g', 'Spices & Condiments', 'pkt', 'loose', '90.00', True, 'stock/new-blackpeppercorns.webp'),
    ('Elam/10g', 'Spices & Condiments', 'pkt', 'loose', '50.00', True, 'stock/new-greencardamompods.webp'),
    ('Grambu/10g', 'Spices & Condiments', 'pkt', 'loose', '15.00', True, 'stock/new-clovesspice.webp'),
    ('Jathipathri/10g', 'Spices & Condiments', 'pkt', 'loose', '35.00', True, 'stock/new-macespice.webp'),
    ('Sajeerakam/10g', 'Spices & Condiments', 'pkt', 'loose', '8.00', True, 'stock/new-carawayseeds.webp'),
    ('Ajna Red Pkt 500g', 'Spices & Condiments', 'pkt', 'packaged', '100.00', True, None),
    ('Cashew KW/100g', 'Grains & Cereals', 'pkt', 'loose', '120.00', True, 'stock/new-cashewnuts.webp'),
    ('Kalkandam/kg', 'Sugar, Salt & Jaggery', 'kg', 'loose', '100.00', True, 'stock/new-rocksugarcrystals.webp'),
    ('Bodhana riceNoorijahan /kg', 'Grains & Cereals', 'kg', 'loose', '43.00', True, None),
    ('Chandrika White kuruva/kg', 'Grains & Cereals', 'kg', 'loose', '50.00', True, 'stock/24-kola-rice.webp'),
    ('LG Kayam 60gm', 'Spices & Condiments', 'pcs', 'packaged', '90.00', True, 'brand/off-0840222000149.webp'),
    ('Kashmiri Mulak', 'Spices & Condiments', 'kg', 'loose', '420.00', True, 'stock/new-driedredchillies.webp'),
    ('Dettol 60ml MRP-45.63 New', 'Personal Care & Baby', 'pcs', 'packaged', '45.00', True, 'brand/off-8901396354604.webp'),
    ('Dettol 125ml MRP-91.33', 'Personal Care & Baby', 'pcs', 'packaged', '33.00', False, 'brand/off-8901396354604.webp'),
    ('Dettol Soap Cool 45g MRP-10', 'Bath & Body Wash', 'pcs', 'packaged', '10.00', True, None),
    ('Dettol Soap Original 45g MRP-10', 'Bath & Body Wash', 'pcs', 'packaged', '10.00', True, 'brand/off-50158980.webp'),
    ('DF Totem blue,Black pen /MRP-4', 'Stationary', 'pcs', 'packaged', '4.00', True, None),
    ('DF Totem pen Blue MRP-4*20 box', 'Stationary', 'pcs', 'packaged', '65.00', True, None),
    ('Win Pyramis penBlack MRP-10', 'Stationary', 'pcs', 'packaged', '10.00', True, None),
    ('Win Pyramis Blue penMRP-10', 'Stationary', 'pcs', 'packaged', '10.00', True, None),
    ('Win Pyramis Red pen MRP-10', 'Stationary', 'pcs', 'packaged', '10.00', True, None),
    ('Bites Choco Toffee 11ML (48Nos)', 'Ice Creams', 'pcs', 'packaged', '5.00', True, None),
    ('Bites Cotton Candy 11ML (48Nos)', 'Ice Creams', 'pcs', 'packaged', '5.00', True, None),
    ('Popitos Kacha Mango 22ML (20Nos)', 'Ice Creams', 'pcs', 'packaged', '5.00', True, None),
    ('Vanilla iCone 50 ML (20 Nos) CMP', 'Ice Creams', 'pcs', 'packaged', '0.00', False, None),
    ('Lickstick Grape Bar 50ML (12Nos)', 'Ice Creams', 'pcs', 'packaged', '0.00', False, None),
    ('Lickstick Mango 50ml (12 Nos)', 'Ice Creams', 'pcs', 'packaged', '0.00', False, None),
    ('Neapolitan 60ML (S.Berry Vanilla & Choco) (10Nos)', 'Ice Creams', 'pcs', 'packaged', '0.00', False, None),
    ('Vanilla Tub 1000 ML', 'Ice Creams', 'pcs', 'packaged', '0.00', False, None),
    ('Butterscotch Tub 1000 ML', 'Ice Creams', 'pcs', 'packaged', '0.00', False, 'brand/off-8904057303539.webp'),
    ('Belgian Chocolate IC Sandwich 45 ML (20 Nos)', 'Ice Creams', 'pcs', 'packaged', '0.00', False, None),
    ('Rectangle BScotch ICSW 30ML (20Nos)', 'Ice Creams', 'pcs', 'packaged', '0.00', False, None),
    ('Arun IC Shake Chocolate 90ML (8Nos)', 'Ice Creams', 'pcs', 'packaged', '0.00', False, None),
    ('Arun IC Shake CCandy 90ML (8Nos)', 'Ice Creams', 'pcs', 'packaged', '0.00', False, None),
    ('ButterScotch Cup 125ML (7Nos)', 'Ice Creams', 'pcs', 'packaged', '0.00', False, None),
    ('Italian Delight Cup 125 ML (7Nos)', 'Ice Creams', 'pcs', 'packaged', '0.00', False, None),
    ('Mango Cup 125ML (7Nos)', 'Ice Creams', 'pcs', 'packaged', '0.00', False, None),
    ('BNC Cream Elaichi Delight 50g', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, None),
    ('BNC Crm Pineapple Zing 50g', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, None),
    ('Sunfeast Glucose Biscuits 88g', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, 'brand/off-8901725113551.webp'),
    ('Sunfeast Marie Lgt Active 162g', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, 'brand/off-8901725012953.webp'),
    ('Sunfeast Glucose Biscuits 256g', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, 'brand/off-8901725113551.webp'),
    ('Dark Fantasy Chocofills 69g RS35', 'Biscuits & Cookies', 'pcs', 'packaged', '35.00', True, 'brand/off-8901725015275.webp'),
    ('Sunfeast Fantastik Chocomeltz 380g', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, None),
    ('Yippee Magic Msl Noodles 70g Sprinkpr', 'Instant Food', 'pcs', 'packaged', '15.00', True, 'brand/off-8901725005863.webp'),
    ('Yippee Magic Masala Noodles 140g', 'Instant Food', 'pcs', 'packaged', '30.00', True, 'brand/off-8901725005863.webp'),
    ('Aashirvaad Superior MP Atta 1kg', 'Grains & Cereals', 'pcs', 'packaged', '75.00', True, 'brand/off-8901725121747.webp'),
    ('Bingo! OS Rs.10 Chilli Sprinkled', 'Snacks & Mixtures', 'pcs', 'packaged', '10.00', True, 'brand/off-8901725007508.webp'),
    ('Boost 10g * 720 Sachet', 'Beverages', 'pcs', 'packaged', '10.00', True, None),
    ('Horlicks Plain Biscuit 150g', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, 'brand/off-8901030718953.webp'),
    ('Horlicks Plain Biscuit 35g', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, 'brand/off-8901030718953.webp'),
    ('Std HLX 17g Sachet PL+SF Strp', 'Beverages', 'pcs', 'packaged', '5.00', True, 'brand/off-8909106052185.webp'),
    ('KABANI RINSE LD 1.5KG X 20 BTL MRP 189', 'Cleaning & Laundry', 'pcs', 'packaged', '189.00', True, None),
    ('KABANI XL 900 GM X 24 BAR MRP 120', 'Cleaning & Laundry', 'pcs', 'packaged', '110.00', True, None),
    ('KABANI 600GM X 20 BAR MRP 68', 'Cleaning & Laundry', 'pcs', 'packaged', '65.00', True, None),
    ('COCONUT SCRAPER (PARA) B', 'Household & Vessels', 'pcs', 'packaged', '0.00', False, None),
    ('RUBBER BUCKET (S)', 'Household & Vessels', 'pcs', 'packaged', '110.00', True, None),
    ('200ML TILO CLEAR LEMON RS 10', 'Beverages', 'pcs', 'packaged', '10.00', True, None),
    ('200ML TILO COLA RS 10', 'Beverages', 'pcs', 'packaged', '10.00', True, None),
    ('MASALA MORRU RS 20', 'Beverages', 'pcs', 'packaged', '20.00', True, 'stock/43-nadanmoru-buttermilk.webp'),
    ('FRUITOGEN RS 20', 'Beverages', 'pcs', 'packaged', '20.00', True, None),
    ('400ML 7UP RS 20', 'Beverages', 'pcs', 'packaged', '20.00', True, 'brand/off-8902080002283.webp'),
    ('1LTR WATER V', 'Beverages', 'pcs', 'packaged', '20.00', True, 'stock/new-plasticwaterbottle.webp'),
    ('S MANGO RS 10', 'Beverages', 'pcs', 'packaged', '10.00', True, None),
    ('500 ML WATER 24 PC', 'Beverages', 'pcs', 'packaged', '10.00', True, 'stock/new-plasticwaterbottle.webp'),
    ('2LTR WATER 6 PC', 'Beverages', 'pcs', 'packaged', '30.00', True, 'stock/new-plasticwaterbottle.webp'),
    ('MAGGI RS 30', 'Instant Food', 'pcs', 'packaged', '30.00', True, 'brand/off-8901058023800.webp'),
    ('MAGGI RS 15', 'Instant Food', 'pcs', 'packaged', '15.00', True, 'brand/off-8901058023800.webp'),
    ('MAGGI 24PC RS 60', 'Instant Food', 'pcs', 'packaged', '60.00', True, 'brand/off-8901058023800.webp'),
    ('200ML TILO ORANGE RS 10', 'Beverages', 'pcs', 'packaged', '10.00', True, None),
    ('RED PASTE 50@20', 'Spices & Condiments', 'pcs', 'packaged', '20.00', True, None),
    ('HONEY 50 GM', 'Sugar, Salt & Jaggery', 'pcs', 'packaged', '45.00', True, None),
    ('HONEY 100 GM@62', 'Sugar, Salt & Jaggery', 'pcs', 'packaged', '70.00', True, None),
    ('ROSE WATER 120 ML@45', 'Spices & Condiments', 'pcs', 'packaged', '0.00', False, None),
    ('LACTO 1 RS PKT', 'Chocolates & Candies', 'pkt', 'packaged', '0.00', False, None),
    ('AQUAFINA 1.0L PET', 'Beverages', 'pcs', 'packaged', '20.00', True, 'brand/off-8902080504046.webp'),
    ('LEHAR SODA 750ML', 'Beverages', 'pcs', 'packaged', '20.00', True, 'brand/off-8902080704057.webp'),
    ('STING ENERGY 250ML', 'Beverages', 'pcs', 'packaged', '20.00', True, 'brand/off-8902080495023.webp'),
    ('7UP 1.25L PET 15*R', 'Beverages', 'pcs', 'packaged', '50.00', True, 'brand/off-8902080002283.webp'),
    ('SEVEN UP 250 ML', 'Beverages', 'pcs', 'packaged', '20.00', True, 'brand/off-8902080002283.webp'),
    ('PEPSI COLA 250 ml', 'Beverages', 'pcs', 'packaged', '20.00', True, 'brand/off-8902080104581.webp'),
    ('SLICE MANGO 600ML', 'Beverages', 'pcs', 'packaged', '38.00', True, 'brand/off-8902080404575.webp'),
    ('SLICE 250ML PET', 'Beverages', 'pcs', 'packaged', '20.00', True, 'brand/off-8902080404575.webp'),
    ('TROP PET LITCHI 180ML', 'Beverages', 'pcs', 'packaged', '10.00', True, 'brand/off-8902080000852.webp'),
    ('PEPSI CAN 300ML', 'Beverages', 'pcs', 'packaged', '40.00', True, None),
    ('50-50 141GM 40PK', 'Biscuits & Cookies', 'pcs', 'packaged', '10.00', True, 'brand/off-8901063016606.webp'),
    ('50-50 MASKA CHASKA 41GM 96PK', 'Biscuits & Cookies', 'pcs', 'packaged', '10.00', True, 'brand/off-8901063017481.webp'),
    ('GD CASHEW 200GM 20PK', 'Biscuits & Cookies', 'pcs', 'packaged', '45.00', True, 'brand/off-8901063093287.webp'),
    ('GD CHOCOCHIPS 200GM 30PK', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, None),
    ('MARIE GOLD 152.5GM 48PK', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, 'brand/off-8901063023901.webp'),
    ('MARIE GOLD 200GM 30PK', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, 'brand/off-8901063023901.webp'),
    ('MARIE GOLD 250GM 36PK', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, 'brand/off-8901063023901.webp'),
    ('MARIE GOLD 74GM 96PK', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, 'brand/off-8901063023901.webp'),
    ('MILK BIKIS 150GM 56PK', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, 'brand/off-8901063035256.webp'),
    ('MILK BIKIS MILK CREAM 113GM 100PK', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, 'brand/off-8901063035232.webp'),
    ('NC CREAM CRACKER LITE 295GM 24PK', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, None),
    ('NC THIN ARROWROOT 139GM 60PK', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, None),
    ('NC THIN ARROWROOT 300GM 16PK', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, None),
    ('TIGER KRUNCH CHOCO 64GM 108PK', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, 'brand/off-8901063155442.webp'),
    ('RUSK BAKE PREMIUM 200GM 32PK', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, 'stock/new-rusktoast.webp'),
    ('CROISSANT COCOA 45GM 45PK', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, None),
    ('CROISSANT FRUIT 47GM', 'Biscuits & Cookies', 'pcs', 'packaged', '0.00', False, 'brand/off-8901063032484.webp'),
    ('BREAD', 'Biscuits & Cookies', 'pcs', 'packaged', '50.00', True, 'stock/new-whitebreadloafslic.webp'),
    ('CREAM BUN', 'Biscuits & Cookies', 'pcs', 'packaged', '45.00', True, 'stock/new-creambun.webp'),
    ('COCONUT BUN', 'Biscuits & Cookies', 'pcs', 'packaged', '50.00', True, None),
    ('WHEAT BREAD', 'Biscuits & Cookies', 'pcs', 'packaged', '45.00', True, 'stock/new-wholewheatbreadloa.webp'),
    ('Bun 8pces pkt', 'Biscuits & Cookies', 'pkt', 'packaged', '45.00', True, None),
    ('BUN 2PCES', 'Biscuits & Cookies', 'pcs', 'packaged', '20.00', True, None),
    ('WATERMELON /kg', 'Fruits', 'kg', 'loose', '35.00', True, 'stock/new-watermelon.webp'),
    ('Honey 25g', 'Sugar, Salt & Jaggery', 'pcs', 'packaged', '24.00', True, None),
    ('HONEY 250G+100g free', 'Sugar, Salt & Jaggery', 'pcs', 'packaged', '125.00', True, None),
    ('NESCAFE 24G', 'Tea & Coffee', 'pcs', 'packaged', '124.00', True, 'brand/off-89009949.webp'),
    ('BRU 40G', 'Tea & Coffee', 'pcs', 'packaged', '140.00', True, None),
    ('kitkat family pack', 'Chocolates & Candies', 'pcs', 'packaged', '50.00', True, 'brand/off-8901058904741.webp'),
    ('munh family pack', 'Chocolates & Candies', 'pcs', 'packaged', '60.00', True, 'brand/off-8901058022162.webp'),
]
PRICE_UPDATES: dict[int, tuple[str, str]] = {
    11: ('Sugar', '58.00'),  # listed as 'Sugar'
    9: ('Cherupayar', '130.00'),  # listed as 'Cherupayar'
    16: ('Kadala', '120.00'),  # listed as 'curry kadala Bolt'
    29: ('Kaduk', '120.00'),  # listed as 'Kaduk/kg'
    32: ('Saboonari', '100.00'),  # listed as 'Saboonari Small/kg'
}
# ── END DATA ──────────────────────────────────────────────────────────────────


def _norm(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


async def main(apply: bool) -> None:
    async with AsyncSessionLocal() as session:
        store = (await session.execute(select(Store).where(Store.slug == STORE_SLUG))).scalar_one_or_none()
        if store is None:
            logger.error("Store %r not found", STORE_SLUG)
            raise SystemExit(1)
        store_id, store_name = store.id, store.name

        units = {u.symbol: u.id for u in (await session.execute(select(Unit).where(Unit.store_id == store_id))).scalars()}
        categories = {c.name: c.id for c in (await session.execute(select(Category).where(Category.store_id == store_id))).scalars()}
        existing = {
            _norm(p.name): p
            for p in (await session.execute(select(Product).where(Product.store_id == store_id))).scalars()
        }

        # Categories that do not exist yet.
        new_categories = sorted({c for _, c, *_ in NEW} - set(categories))
        for name in new_categories:
            category = Category(store_id=store_id, name=name)
            session.add(category)
            await session.flush()
            categories[name] = category.id
            logger.info("%s category %r", "CREATE" if apply else "WOULD CREATE", name)

        created = live = hidden = skipped = 0
        for name, category, unit, ptype, price, active, image in NEW:
            if _norm(name) in existing:
                logger.info("SKIP %-40s already exists (id=%s)", name, existing[_norm(name)].id)
                skipped += 1
                continue
            product = Product(
                store_id=store_id,
                category_id=categories[category],
                unit_id=units[unit],
                name=name,
                product_type=ProductType(ptype),
                purchase_price=Decimal("0"),
                selling_price=Decimal(price),
                low_stock_threshold=Decimal("0"),
                is_active=active,
                image_url=f"{BUCKET_URL}/{image}" if image else None,
            )
            session.add(product)
            await session.flush()
            # Every product carries a stock row; the app's own create does the same.
            session.add(Inventory(store_id=store_id, product_id=product.id, current_stock=Decimal("0")))
            existing[_norm(name)] = product
            created += 1
            live += active
            hidden += not active
            logger.info(
                "%s %-40s %-22s %-3s Rs %-7s %-6s %s",
                "CREATE" if apply else "WOULD CREATE", name[:40], category, unit, price,
                "live" if active else "hidden", "image" if image else "-",
            )

        updated = 0
        for pid, (expected, price) in PRICE_UPDATES.items():
            product = next((p for p in existing.values() if p.id == pid), None)
            if product is None or _norm(product.name) != _norm(expected):
                logger.warning("SKIP price update id=%s: found %r, expected %r",
                               pid, product.name if product else None, expected)
                continue
            if product.selling_price == Decimal(price):
                continue
            logger.info("%s id=%-4s %-24s Rs %s -> Rs %s", "PRICE" if apply else "WOULD PRICE",
                        pid, product.name, product.selling_price, price)
            product.selling_price = Decimal(price)
            updated += 1

        # Summaries use plain ints captured above: after commit/rollback every
        # ORM row is expired, and async SQLAlchemy cannot lazily reload it.
        logger.info(
            "%s: %d new categories, %d products (%d live, %d hidden), %d already existed, %d price updates "
            "for store %s (%s).",
            "Applying" if apply else "Dry run", len(new_categories), created, live, hidden, skipped, updated,
            store_id, store_name,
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
    args = parser.parse_args()
    asyncio.run(main(apply=args.apply))
