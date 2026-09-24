"""Tell the shopkeeper, on WhatsApp, that a web order needs their attention.

Without a payment gateway nobody can confirm a UPI payment automatically, so
the shopkeeper has to look. Previously nothing told them to: they had to keep
refreshing the admin Billing page. These alerts close that gap — they carry the
order, the amount, and (once the shopper claims payment) the UPI reference to
match against.

Every function here is best-effort. A messaging failure must never break
checkout, so all of them swallow their exceptions and log instead.
"""

from __future__ import annotations

import logging
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.encryption import decrypt_value
from app.models.sale import Sale
from app.models.store import Store
from app.models.store_whatsapp_config import StoreWhatsAppConfig
from app.services.storefront_service import COD_PAYMENT_METHOD
from app.services.whatsapp_api_service import WhatsAppAPIService

logger = logging.getLogger(__name__)


def _wa_number(raw: str | None) -> str:
    """WhatsApp wants a full international number, digits only.

    Shopkeepers type their number the way they say it ("9947885883"), which the
    Cloud API rejects. Assume India for a bare 10-digit number, the same
    assumption the storefront already makes for the store's own phone.
    """
    digits = "".join(ch for ch in (raw or "") if ch.isdigit())
    if len(digits) == 10:
        return f"91{digits}"
    return digits


async def _send_to_shopkeeper(session: AsyncSession, store: Store, text: str) -> None:
    """Send `text` to the store's notification number, if one is configured."""
    to = _wa_number(store.notification_phone)
    if not to:
        logger.debug("Store %s has no notification_phone; skipping alert", store.id)
        return

    config = (
        await session.execute(
            select(StoreWhatsAppConfig).where(StoreWhatsAppConfig.store_id == store.id)
        )
    ).scalar_one_or_none()
    if config is None or not config.is_whatsapp_enabled:
        logger.debug("WhatsApp not enabled for store %s; skipping alert", store.id)
        return

    try:
        access_token = decrypt_value(config.access_token)
    except Exception:
        logger.warning("Could not decrypt WhatsApp token for store %s", store.id)
        return

    api = WhatsAppAPIService(
        access_token=access_token,
        phone_number_id=config.phone_number_id,
        mock_mode=config.is_mock_mode,
    )
    await api.send_text(to, text)


def _money(amount: Decimal) -> str:
    return f"Rs {float(amount):.2f}"


async def notify_new_web_order(session: AsyncSession, store: Store, sale: Sale) -> None:
    try:
        # The shopkeeper's next action differs completely between the two, so
        # each message ends with the one thing they have to do.
        if sale.payment_method == COD_PAYMENT_METHOD:
            heading = f"🛒 *New online order #{sale.id}* — 💵 PAY ON DELIVERY"
            footer = (
                f"Collect {_money(sale.total_amount)} at the door, then mark the "
                f"order paid in GrocerOS."
            )
        else:
            heading = f"🛒 *New online order #{sale.id}*"
            footer = (
                "Waiting for UPI payment. You'll get another message when the "
                "customer says they've paid."
            )
        await _send_to_shopkeeper(
            session,
            store,
            f"{heading}\n\n"
            f"Total: {_money(sale.total_amount)}\n"
            f"Customer: {sale.customer_name or 'Not given'}"
            f"{f' ({sale.customer_phone})' if sale.customer_phone else ''}\n"
            f"Deliver to: {sale.delivery_address or 'Not given'}\n\n"
            f"{footer}",
        )
    except Exception:
        logger.exception("Failed to send new-order alert for sale %s", sale.id)


async def notify_payment_claimed(session: AsyncSession, store: Store, sale: Sale) -> None:
    try:
        await _send_to_shopkeeper(
            session,
            store,
            f"💰 *Payment claimed for order #{sale.id}*\n\n"
            f"Amount: {_money(sale.total_amount)}\n"
            f"UPI reference: {sale.payment_utr or 'Not given'}\n"
            f"Customer: {sale.customer_name or 'Not given'}\n\n"
            f"Check this reference in your UPI app, then mark the order paid in "
            f"GrocerOS. The customer is waiting on that.",
        )
    except Exception:
        logger.exception("Failed to send payment-claim alert for sale %s", sale.id)
