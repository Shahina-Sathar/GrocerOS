"""WhatsApp message responder for non-order messages.

Native cart orders are handled separately by
``app.integrations.meta.whatsapp.process_meta_order`` (which reads the
``type: "order"`` webhook).

This module gives customers category-based browsing: on greeting it sends a
category menu (interactive list), and on selecting a category it sends a
``product_list`` message (native catalog sections) with that category's
products. Items are added to the native cart and quantities are adjusted there.

The native catalog's "View catalog" entry is a flat list and cannot show
category groupings for a Cloud API-managed catalog, so category navigation is
provided via sectioned ``product_list`` messages instead.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.encryption import decrypt_value
from app.models.category import Category
from app.models.product import Product
from app.models.store import Store
from app.models.whatsapp import WhatsAppCustomer
from app.repositories.store_whatsapp_config_repository import get_config_by_store_id as get_whatsapp_config
from app.services.whatsapp_api_service import WhatsAppAPIService
from app.services.whatsapp_store_hours import is_store_open

logger = logging.getLogger(__name__)

# Meta limit: 30 products / 10 sections per product_list message.
MAX_SECTION_PRODUCTS = 30


async def process_message(
    session: AsyncSession,
    store_id: int,
    from_phone: str,
    message_type: str,
    message_body: str,
    latitude: float | None = None,
    longitude: float | None = None,
) -> None:
    """Route an inbound (non-order) WhatsApp message to category browsing."""
    result = await session.execute(select(Store).where(Store.id == store_id))
    store = result.scalar_one_or_none()
    if store is None:
        logger.warning("Store %s not found", store_id)
        return

    whatsapp_config = await get_whatsapp_config(session, store_id)
    if not whatsapp_config or not whatsapp_config.is_whatsapp_enabled:
        logger.warning("WhatsApp not configured/enabled for store %s", store_id)
        return

    # Platform-level kill switch
    if not settings.whatsapp_platform_enabled:
        logger.info("WhatsApp platform globally disabled")
        return

    access_token = decrypt_value(whatsapp_config.access_token)
    api = WhatsAppAPIService(
        access_token=access_token,
        phone_number_id=whatsapp_config.phone_number_id,
        mock_mode=whatsapp_config.is_mock_mode,
    )

    # Track the customer so order processing can look up their name.
    await _get_or_create_customer(session, store_id, from_phone)

    if not is_store_open(store.open_hour, store.close_hour):
        open_label = f"{store.open_hour}:00"
        close_label = f"{store.close_hour}:00" if store.close_hour > 0 else "00:00"
        await api.send_text(
            from_phone,
            f"🙏 We're currently closed. Our hours are {open_label} – {close_label}. We'll be back soon!",
        )
        return

    body = (message_body or "").strip()

    # Category selection from the interactive list (ids are `cat_<id>` or "catalog").
    if message_type == "interactive" and body.startswith("cat_"):
        await _show_category_products(session, store, from_phone, body.removeprefix("cat_"), api, whatsapp_config.catalog_id)
    elif message_type == "interactive" and body == "catalog":
        await _show_full_catalog(from_phone, api, store, whatsapp_config.catalog_id)
    else:
        await _show_categories(session, store, from_phone, api)


# ── Category menu ─────────────────────────────────────────────────────────────

async def _show_categories(
    session: AsyncSession,
    store: Store,
    phone: str,
    api: WhatsAppAPIService,
) -> None:
    """Send an interactive list of categories, plus a 'Full catalog' option."""
    categories = (
        (
            await session.execute(
                select(Category)
                .where(Category.store_id == store.id)
                .order_by(Category.name)
            )
        )
        .scalars()
        .all()
    )

    if not categories:
        await api.send_text(phone, "📭 No products available right now.")
        return

    # Meta list limit: 10 rows total. Prepend "Full Catalog" and cap categories.
    rows = [{"id": "catalog", "title": "🏪 Full Catalog", "description": "Browse everything"}]
    for c in categories[:9]:
        rows.append({"id": f"cat_{c.id}", "title": c.name[:24], "description": "Tap to browse"})

    await api.send_interactive_list(
        to=phone,
        body_text=f"🏪 *Welcome to {store.name or 'our store'}!*\nPick a category:",
        button_text="Categories",
        sections=[{"title": "Categories", "rows": rows}],
    )


async def _show_category_products(
    session: AsyncSession,
    store: Store,
    phone: str,
    category_id: str,
    api: WhatsAppAPIService,
    catalog_id: str | None,
) -> None:
    """Send a product_list (native catalog sections) for one category."""
    try:
        cat_id = int(category_id)
    except ValueError:
        await _show_categories(session, store, phone, api)
        return

    products = (
        (
            await session.execute(
                select(Product)
                .options(selectinload(Product.category))
                .where(
                    Product.store_id == store.id,
                    Product.category_id == cat_id,
                    Product.is_active.is_(True),
                    Product.whatsapp_retailer_id.isnot(None),
                )
                .order_by(Product.name)
            )
        )
        .scalars()
        .all()
    )

    if not products:
        await api.send_text(phone, "📭 No products in this category.")
        await _show_categories(session, store, phone, api)
        return

    if not catalog_id:
        await api.send_text(phone, "📭 Catalog is currently unavailable.")
        return

    cat_name = products[0].category.name if products[0].category else "Products"
    sections = [
        {
            "title": cat_name[:24],
            "product_items": [
                {"product_retailer_id": p.whatsapp_retailer_id}
                for p in products[:MAX_SECTION_PRODUCTS]
            ],
        }
    ]

    await api.send_product_list(
        to=phone,
        body_text=f"Browse *{cat_name}* and add items to your cart:",
        header_text=cat_name[:60],
        catalog_id=catalog_id,
        sections=sections,
        footer_text="Add items to your cart and send your order when ready.",
    )


async def _show_full_catalog(
    phone: str,
    api: WhatsAppAPIService,
    store: Store,
    catalog_id: str | None,
) -> None:
    """Send the flat 'View catalog' message (all products, native cart)."""
    if catalog_id:
        await api.send_catalog_message(
            to=phone,
            body_text=f"🏪 *{store.name or 'our store'}*\nTap *View catalog* to browse all products.",
            catalog_id=catalog_id,
        )
    else:
        await api.send_text(phone, "📭 Catalog is currently unavailable.")


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _get_or_create_customer(
    session: AsyncSession, store_id: int, phone: str
) -> WhatsAppCustomer:
    result = await session.execute(
        select(WhatsAppCustomer).where(
            WhatsAppCustomer.store_id == store_id,
            WhatsAppCustomer.phone == phone,
        )
    )
    customer = result.scalar_one_or_none()
    if customer is None:
        customer = WhatsAppCustomer(store_id=store_id, phone=phone, name=None)
        session.add(customer)
        await session.flush()
    return customer
