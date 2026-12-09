"""Payment gateway endpoints.

- POST /payments/cashfree/webhook: Cashfree telling us a payment resolved.
  Unauthenticated by design — authenticity comes from the HMAC, not a session.
- POST /payments/{slug}/session: the storefront opening a payment for an order
  the shopper already holds a valid cart token for.
"""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_session
from app.integrations.cashfree.client import CashfreeError
from app.integrations.cashfree.webhook import (
    SIGNATURE_HEADER,
    TIMESTAMP_HEADER,
    signature_is_valid,
    timestamp_is_fresh,
)
from app.core.encryption import decrypt_value
from app.services import payment_gateway_service, storefront_service

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/cashfree/webhook")
async def cashfree_webhook(
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Receive a Cashfree payment event.

    Returns 200 for anything it cannot act on, because Cashfree retries on a
    non-2xx and a retry will not make an unknown order known. The one case that
    does refuse is a failed signature: that payload is not from Cashfree, and
    saying "ok" to it would be wrong.
    """
    if not settings.payments_platform_enabled:
        logger.info("Payments platform disabled; ignoring Cashfree webhook")
        return {"status": "ok"}

    # Bytes first: the signature covers exactly what was sent, and parsing then
    # re-serialising would not reproduce it.
    raw_body = await request.body()
    timestamp = request.headers.get(TIMESTAMP_HEADER)
    signature = request.headers.get(SIGNATURE_HEADER)

    if not timestamp_is_fresh(timestamp):
        logger.warning("Rejected a Cashfree webhook with a stale or missing timestamp")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Stale webhook timestamp"
        )

    try:
        payload = json.loads(raw_body)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON")

    # The signing key is per-store, and the only link from payload to store is
    # our own order id — so resolve the sale first, then verify with that
    # store's secret. An order id that matches nothing is simply ignored, which
    # means an attacker cannot use this endpoint to probe for valid ids either.
    config = await _config_for_payload(session, payload)
    if config is None:
        logger.warning("Cashfree webhook did not resolve to a configured store")
        return {"status": "ok"}

    try:
        secret = decrypt_value(config.secret_key)
    except Exception:
        logger.exception("Could not decrypt payment secret for store %s", config.store_id)
        return {"status": "ok"}

    if not signature_is_valid(raw_body, timestamp, signature, secret):
        logger.warning("Rejected a Cashfree webhook with a bad signature")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Invalid webhook signature"
        )

    try:
        outcome = await payment_gateway_service.handle_payment_event(session, payload)
        await session.commit()
        logger.info("Cashfree webhook: %s", outcome)
    except Exception:
        await session.rollback()
        logger.exception("Failed to process a verified Cashfree webhook")

    return {"status": "ok"}


async def _config_for_payload(session: AsyncSession, payload: dict):
    """Find the store whose keys should verify this payload.

    Routing on an unverified body is only safe because it decides *which secret
    to check against*, never whether to trust the body.
    """
    data = payload.get("data")
    order = data.get("order") if isinstance(data, dict) else None
    order_id = order.get("order_id") if isinstance(order, dict) else None
    if not order_id:
        return None

    sale = await payment_gateway_service._find_sale_by_gateway_order(session, str(order_id))
    if sale is None:
        return None
    return await payment_gateway_service.get_payment_config(session, sale.store_id)


@router.post("/{slug}/session")
async def create_session(
    slug: str,
    order_key: str = Query(alias="order_id"),
    token: str = Query(default=""),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Open a gateway payment for an order and return its checkout session.

    Authorised by the same unguessable cart token as the other public order
    endpoints — there is no login on the storefront.
    """
    store = await storefront_service.require_store(session, slug)
    sale = await storefront_service.get_sale_by_cart_token(session, store.id, token)
    # `order_id` keeps its name on the wire so an order page served from a
    # cached bundle still works; the value is now the customer-facing
    # reference, and the old numeric form still resolves.
    if sale is None or not storefront_service.order_key_matches(sale, order_key):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    if sale.payment_status == storefront_service.PAYMENT_STATUS_PAID:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="This order is already paid"
        )

    notify_url = (
        f"{settings.public_api_base_url}/api/v1/payments/cashfree/webhook"
        if settings.public_api_base_url
        else None
    )
    # Where Cashfree sends the shopper afterwards. Back to their own order page,
    # which already polls, so the status lands without them doing anything.
    # Payment is confirmed by the webhook — this is navigation, not proof.
    return_url = (
        f"{store.storefront_url.rstrip('/')}/order/{sale.id}"
        if store.storefront_url
        else None
    )

    try:
        payment_session_id = await payment_gateway_service.create_payment_session(
            session, store, sale, notify_url=notify_url, return_url=return_url
        )
    except CashfreeError as exc:
        logger.warning("Could not open a payment for sale %s: %s", sale.id, exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Online payment is unavailable right now — please use the QR code.",
        ) from exc

    await session.commit()
    return {
        "payment_session_id": payment_session_id,
        # The customer-facing code, not the sale id: this response goes to the
        # shopper's browser, so the key would be readable there whatever the
        # page displays.
        "order_id": sale.public_reference or str(sale.id),
        "is_test_mode": (await payment_gateway_service.get_payment_config(session, store.id)).is_test_mode,
    }
