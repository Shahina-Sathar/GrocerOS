"""Payment gateway orchestration.

Sits between the API layer and the Cashfree client, and owns the rules that
must hold whoever the provider is:

- the amount is always re-read from our own database, never believed from a
  webhook
- a payment is applied exactly once, keyed on the gateway's payment id
- a store with payments switched off keeps the QR flow, rather than erroring

Provider-specific HTTP and crypto live in `app.integrations.cashfree`, so
swapping aggregator means replacing that package and this module's two
Cashfree imports.
"""

from __future__ import annotations

import logging
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.encryption import decrypt_value
from app.integrations.cashfree.client import CashfreeClient, CashfreeError
from app.integrations.cashfree.webhook import PAYMENT_SUCCESS, parse_payment_event
from app.models.sale import Sale
from app.models.store import Store
from app.models.store_payment_config import CASHFREE, StorePaymentConfig
from app.services.storefront_service import (
    PAYMENT_STATUS_FAILED,
    PAYMENT_STATUS_PAID,
    WEB_ORDER_SOURCE,
    apply_payment_status,
)

logger = logging.getLogger(__name__)

# Cashfree's order_id allows letters, digits, underscore and hyphen, 3-45 chars.
# Prefixing keeps our ids distinguishable in their dashboard from any other
# integration a merchant might run against the same account.
ORDER_ID_PREFIX = "gos"


def gateway_order_id(sale: Sale) -> str:
    """A Cashfree order id for one of our sales, stable and unambiguous."""
    return f"{ORDER_ID_PREFIX}-{sale.store_id}-{sale.id}"


async def get_payment_config(
    session: AsyncSession, store_id: int
) -> StorePaymentConfig | None:
    result = await session.execute(
        select(StorePaymentConfig).where(StorePaymentConfig.store_id == store_id)
    )
    return result.scalar_one_or_none()


def build_client(config: StorePaymentConfig) -> CashfreeClient:
    """A client for this store's credentials.

    Decryption failure is raised, not swallowed: unlike a WhatsApp message, a
    payment that silently does not happen is worse than an error.
    """
    secret = decrypt_value(config.secret_key)
    return CashfreeClient(
        app_id=config.app_id,
        secret_key=secret,
        test_mode=config.is_test_mode,
    )


async def payments_enabled(session: AsyncSession, store_id: int) -> bool:
    """Whether this store can take gateway payments right now."""
    config = await get_payment_config(session, store_id)
    return config is not None and config.is_payments_enabled


async def create_payment_session(
    session: AsyncSession,
    store: Store,
    sale: Sale,
    *,
    notify_url: str | None = None,
    return_url: str | None = None,
) -> str:
    """Open a payment at the gateway and return the session the checkout needs.

    The amount comes from the Sale, which was computed server-side at checkout
    from the catalogue — the client never gets a say in what is charged.
    """
    config = await get_payment_config(session, store.id)
    if config is None or not config.is_payments_enabled:
        raise CashfreeError("Payments are not enabled for this store")

    client = build_client(config)
    order_id = gateway_order_id(sale)

    response = await client.create_order(
        order_id=order_id,
        amount=Decimal(sale.total_amount),
        # Their customer_id wants 3-50 alphanumerics; a phone number alone can
        # be absent on a guest order, so derive something always present.
        customer_id=f"store{sale.store_id}cust{sale.id}",
        customer_phone=(sale.customer_phone or "").strip() or "9999999999",
        customer_name=sale.customer_name,
        return_url=return_url,
        notify_url=notify_url,
    )

    sale.gateway_provider = config.provider or CASHFREE
    sale.gateway_order_id = order_id
    await session.flush()

    return response["payment_session_id"]


async def _find_sale_by_gateway_order(
    session: AsyncSession, order_id: str
) -> Sale | None:
    result = await session.execute(
        select(Sale).where(Sale.gateway_order_id == order_id)
    )
    return result.scalar_one_or_none()


async def _already_applied(session: AsyncSession, payment_id: str) -> bool:
    result = await session.execute(
        select(Sale.id).where(Sale.gateway_payment_id == payment_id)
    )
    return result.scalar_one_or_none() is not None


async def handle_payment_event(session: AsyncSession, payload: dict) -> str:
    """Apply a *verified* webhook payload. Returns a short outcome for logging.

    The caller has already checked the signature and the timestamp. What is left
    to defend against is a legitimate but stale, duplicated, or mismatched
    delivery.

    Never raises for a payload we simply cannot act on: Cashfree retries on
    non-2xx, and retrying will not make an unknown order known.
    """
    event = parse_payment_event(payload)
    if event is None:
        return "ignored: not a payment event we handle"

    # At-least-once delivery means the same success can arrive repeatedly.
    if await _already_applied(session, event["payment_id"]):
        return f"ignored: payment {event['payment_id']} already applied"

    sale = await _find_sale_by_gateway_order(session, event["order_id"])
    if sale is None:
        logger.warning("Webhook for unknown gateway order %s", event["order_id"])
        return f"ignored: no sale for order {event['order_id']}"

    if sale.order_source != WEB_ORDER_SOURCE:
        logger.warning("Webhook matched a non-web sale %s", sale.id)
        return f"ignored: sale {sale.id} is not a web order"

    from app.services.order_notification_service import (
        notify_customer_order_confirmed,
        notify_payment_confirmed,
        notify_payment_problem,
    )

    store = await session.get(Store, sale.store_id)

    if event["event_type"] != PAYMENT_SUCCESS:
        # A failure must not release stock the shopper may still pay for; the
        # existing expiry sweep handles abandonment on its own schedule.
        logger.info("Gateway reported %s for sale %s", event["event_type"], sale.id)
        sale.gateway_payment_id = event["payment_id"]
        await apply_payment_status(session, sale, PAYMENT_STATUS_FAILED)
        if store is not None:
            await notify_payment_problem(
                session, store, sale, "The customer's payment did not go through."
            )
        return f"sale {sale.id} marked failed"

    # Re-verify the amount against our own record. A webhook claiming a
    # different figure is either a bug or an attack; either way, do not call it
    # paid and leave it for a human.
    expected = Decimal(sale.total_amount).quantize(Decimal("0.01"))
    received = event["amount"]
    if received is None or received.quantize(Decimal("0.01")) != expected:
        logger.error(
            "Amount mismatch on sale %s: gateway said %s, order is %s",
            sale.id,
            received,
            expected,
        )
        # Security-relevant, and until now it only ever reached a log file.
        # Someone has to look at this before the order moves.
        if store is not None:
            await notify_payment_problem(
                session,
                store,
                sale,
                f"The gateway reported Rs {received}, but this order is for "
                f"Rs {expected}. The amounts do not match.",
            )
        return f"rejected: amount mismatch on sale {sale.id}"

    sale.gateway_payment_id = event["payment_id"]
    if event.get("bank_reference") and not sale.payment_utr:
        # The UTR the merchant would otherwise have typed in by hand.
        sale.payment_utr = str(event["bank_reference"])[:64]
    await apply_payment_status(session, sale, PAYMENT_STATUS_PAID)
    logger.info("Sale %s marked paid by gateway payment %s", sale.id, event["payment_id"])
    # The strongest signal the system has, and until now it told nobody: the
    # order flipped to paid in the database and the shop found out only by
    # opening the admin app and pressing a button.
    if store is not None:
        await notify_payment_confirmed(session, store, sale)
        # For a gateway order this is the moment it becomes real, so it is also
        # the moment the customer is confirmed and handed their tracking link.
        await notify_customer_order_confirmed(session, store, sale)
    return f"sale {sale.id} marked paid"
