"""WhatsApp message responder for non-order messages.

Native cart orders are handled separately by
``app.integrations.meta.whatsapp.process_meta_order`` (which reads the
``type: "order"`` webhook).

This module only sends the native catalog message: on any inbound (non-order)
message it replies with a ``catalog_message`` whose "View catalog" button opens
the full Meta catalog within WhatsApp. Category browsing, search, and the cart
are handled entirely inside the native storefront UI (via Meta product sets /
collections), so the bot sends no additional messages while the customer shops.
"""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.encryption import decrypt_value
from app.models.store import Store
from app.models.whatsapp import WhatsAppCustomer
from app.repositories.store_whatsapp_config_repository import get_config_by_store_id as get_whatsapp_config
from app.services.whatsapp_api_service import WhatsAppAPIService
from app.services.whatsapp_store_hours import is_store_open

logger = logging.getLogger(__name__)


async def process_message(
    session: AsyncSession,
    store_id: int,
    from_phone: str,
    message_type: str,
    message_body: str,
    latitude: float | None = None,
    longitude: float | None = None,
) -> None:
    """Answer every inbound (non-order) message with the native catalog message."""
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

    if not is_store_open(store.open_hour, store.close_hour, tz=settings.store_timezone):
        open_label = f"{store.open_hour}:00"
        close_label = f"{store.close_hour}:00" if store.close_hour > 0 else "00:00"
        await api.send_text(
            from_phone,
            f"🙏 We're currently closed. Our hours are {open_label} – {close_label}. We'll be back soon!",
        )
        return

    # Only the native catalog message — no conversational category browsing.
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
