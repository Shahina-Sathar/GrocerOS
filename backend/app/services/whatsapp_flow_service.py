"""WhatsApp message responder for non-order messages.

Native cart orders are handled separately by
``app.integrations.meta.whatsapp.process_meta_order`` (which reads the
``type: "order"`` webhook). This module only responds to ordinary inbound
messages (greetings, text) by sending the native Meta catalog message, which
lets the customer browse products, add multiple items, and adjust quantities
in WhatsApp's native cart.

The previous text-menu / single-product-selection flow was removed in favour
of the native catalog (multi-product selection + quantity adjustment).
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
    """Respond to an inbound (non-order) WhatsApp message with the catalog."""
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

    # Decrypt access token and create per-store API service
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

    await _show_welcome(from_phone, api, store, whatsapp_config.catalog_id)
    await session.commit()


# ── Welcome ───────────────────────────────────────────────────────────────────

async def _show_welcome(
    phone: str,
    api: WhatsAppAPIService,
    store: Store,
    catalog_id: str | None = None,
) -> None:
    store_name = store.name or "Our Store"
    # Native Meta catalog (native cart): send a "View catalog" message when a
    # catalog is configured, so customers browse the real WhatsApp catalog,
    # add multiple products, and adjust quantities in the native cart.
    if catalog_id:
        await api.send_catalog_message(
            to=phone,
            body_text=f"🏪 *Welcome to {store_name}!*\nTap *View catalog* to browse our products and build your order.",
            catalog_id=catalog_id,
        )
    else:
        await api.send_text(
            phone,
            f"🏪 *Welcome to {store_name}!*\nOur catalog is currently unavailable. Please check back soon.",
        )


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
