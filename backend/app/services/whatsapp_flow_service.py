"""WhatsApp message responder for non-order messages.

Native cart orders are handled separately by
``app.integrations.meta.whatsapp.process_meta_order`` (which reads the
``type: "order"`` webhook).

For every inbound (non-order) message the bot replies with a single interactive
message containing a URL button that opens the tenant's own shopping app
(``Store.storefront_url``). No domain is hardcoded: each store's link is built
from its own ``storefront_url`` and the customer's WhatsApp phone number is
appended so the app can pre-identify the customer.

When the store is closed the button is still sent so the customer can browse
and add items to their cart, but the message body warns that delivery will be
done on the next working day.

If a store has no ``storefront_url`` configured, the bot falls back to the
native catalog message (or a plain "catalog unavailable" text).
"""

from __future__ import annotations

import logging
from urllib.parse import urlencode, urlsplit, urlunsplit

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.encryption import decrypt_value
from app.models.store import Store
from app.models.whatsapp import WhatsAppCustomer
from app.repositories.store_whatsapp_config_repository import (
    get_config_by_store_id as get_whatsapp_config,
)
from app.services.whatsapp_api_service import WhatsAppAPIService
from app.services.whatsapp_store_hours import is_store_open

logger = logging.getLogger(__name__)

# Button label shown on the interactive message (Meta limit: 20 chars).
OPEN_STORE_LABEL = "Open our store"

WELCOME_BODY_TEMPLATE = "👋 Welcome to *{store_name}*!\nTap below to browse and order."
CLOSED_BODY_TEMPLATE = (
    "🙏 We're currently closed. Our hours are {open_label} – {close_label}.\n"
    "You can still browse and add items to your cart now — "
    "delivery will be done on the next working day."
)
CLOSED_TEXT_TEMPLATE = (
    "🙏 We're currently closed. Our hours are {open_label} – {close_label}. We'll be back soon!"
)


def build_storefront_link(base_url: str, phone: str) -> str:
    """Append the customer's WhatsApp phone as ``phone=<number>`` to a base URL.

    Handles a trailing slash, an existing path, and pre-existing query
    parameters, e.g. ``https://shop.example.com/`` →
    ``https://shop.example.com/?phone=919947329927``.
    """
    parts = urlsplit(base_url.rstrip("/"))
    query = list(parts.query.split("&")) if parts.query else []
    query.append(urlencode({"phone": phone}))
    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path or "/", "&".join(q for q in query if q), "")
    )


async def process_message(
    session: AsyncSession,
    store_id: int,
    from_phone: str,
    message_type: str,
    message_body: str,
    latitude: float | None = None,
    longitude: float | None = None,
) -> None:
    """Answer every inbound (non-order) message with the storefront app link."""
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

    store_open = is_store_open(store.open_hour, store.close_hour, tz=settings.store_timezone)
    storefront_url = (store.storefront_url or "").strip()

    if storefront_url:
        # Primary path: deep link into the tenant's shopping app. Always sent,
        # even when closed, so customers can still browse and add to cart.
        link = build_storefront_link(storefront_url, from_phone)
        if store_open:
            body = WELCOME_BODY_TEMPLATE.format(store_name=store.name or "our store")
        else:
            body = CLOSED_BODY_TEMPLATE.format(
                open_label=f"{store.open_hour}:00",
                close_label=f"{store.close_hour}:00" if store.close_hour > 0 else "00:00",
            )
        await api.send_url_button(
            to=from_phone,
            body_text=body,
            url=link,
            display_text=OPEN_STORE_LABEL,
        )
        return

    # Fallback: no storefront app configured — previous native-catalog behavior.
    if not store_open:
        await api.send_text(
            from_phone,
            CLOSED_TEXT_TEMPLATE.format(
                open_label=f"{store.open_hour}:00",
                close_label=f"{store.close_hour}:00" if store.close_hour > 0 else "00:00",
            ),
        )
        return

    if whatsapp_config.catalog_id:
        await api.send_catalog_message(
            to=from_phone,
            body_text=f"🏪 *{store.name or 'our store'}*\nTap *View catalog* to browse all products.",
            catalog_id=whatsapp_config.catalog_id,
        )
    else:
        await api.send_text(from_phone, "📭 Catalog is currently unavailable.")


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
