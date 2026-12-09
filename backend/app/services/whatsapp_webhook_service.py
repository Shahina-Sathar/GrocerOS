"""WhatsApp webhook message parser and dispatcher."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.meta.whatsapp import process_meta_order
from app.models.sale import Sale
from app.services.whatsapp_flow_service import process_message

logger = logging.getLogger(__name__)


async def handle_webhook_payload(
    session: AsyncSession,
    store_id: int,
    payload: dict[str, Any],
) -> None:
    """Parse a Meta WhatsApp webhook payload and dispatch.

    - ``type: "order"`` messages (native cart orders) go to ``process_meta_order``.
    - All other inbound messages (text, location, …) are answered with a
      storefront app URL button via ``process_message`` (deep link into the
      tenant's shopping app; no conversational category browsing).
    """
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})

            # Delivery reports for messages we sent. These were being dropped,
            # which meant an order alert could be accepted by Meta and never
            # reach the shop with nothing anywhere to say so.
            for status in value.get("statuses", []):
                await _handle_delivery_status(session, store_id, status)

            for msg in value.get("messages", []):
                from_phone = msg.get("from", "")
                msg_type = msg.get("type", "text")

                # Native WhatsApp cart order.
                if msg_type == "order":
                    try:
                        await process_meta_order(session, store_id, msg)
                    except Exception:
                        logger.exception("Failed to process Meta order for store %s", store_id)
                    continue

                # Only text (and a few other) messages trigger a reply. The bot
                # sends the same storefront app-link button regardless of content.
                if msg_type not in ("text", "interactive", "location", "button"):
                    logger.info("Unknown message type: %s from %s", msg_type, from_phone)
                    continue

                # Extract the body text (unused by the responder, but kept for
                # future text search in the companion shopping app).
                body = (msg.get("text") or {}).get("body", "")

                await process_message(
                    session=session,
                    store_id=store_id,
                    from_phone=from_phone,
                    message_type=msg_type,
                    message_body=body or "",
                )


async def _handle_delivery_status(
    session: AsyncSession,
    store_id: int,
    status: dict[str, Any],
) -> None:
    """Record what actually became of a message we sent.

    Meta's send response only says "accepted". The real outcome — sent,
    delivered, read or failed — arrives here afterwards, keyed by the message
    id. A failure is written back onto the order whose alert it was, so the
    shop finds out from the Web Orders screen rather than from a customer
    asking where their groceries are.

    Best-effort: a problem here must never make us return non-200 to Meta, or
    it will retry the whole payload including any real messages in it.
    """
    wamid = status.get("id")
    state = status.get("status")
    if not wamid or not state:
        return

    if state in ("sent", "delivered", "read"):
        logger.info("WhatsApp %s: message %s to store %s", state, wamid, store_id)
        return

    if state != "failed":
        logger.info("WhatsApp status %s for message %s", state, wamid)
        return

    # Meta's own words are more useful to a shopkeeper than ours would be.
    errors = status.get("errors") or []
    detail = ""
    if errors and isinstance(errors[0], dict):
        first = errors[0]
        detail = first.get("title") or first.get("message") or ""
        code = first.get("code")
        if code:
            detail = f"{detail} ({code})".strip()
    reason = f"WhatsApp did not deliver: {detail or 'no reason given'}"

    logger.warning("WhatsApp delivery FAILED for %s (store %s): %s", wamid, store_id, reason)

    try:
        # The id is stored comma-joined when an alert went to two numbers, so
        # match on substring rather than equality.
        result = await session.execute(
            select(Sale).where(
                Sale.store_id == store_id,
                Sale.alert_message_id.contains(wamid),
            )
        )
        sale = result.scalars().first()
        if sale is None:
            # A reply to a customer, not an order alert. Logged above; nothing
            # to attach it to.
            return
        sale.alert_error = reason[:200]
        await session.commit()
        logger.info("Recorded a failed alert delivery on order %s", sale.id)
    except Exception:
        logger.exception("Could not record a failed delivery for message %s", wamid)
