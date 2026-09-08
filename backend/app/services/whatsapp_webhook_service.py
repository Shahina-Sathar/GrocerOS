"""WhatsApp webhook message parser and dispatcher."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.meta.whatsapp import process_meta_order
from app.services.whatsapp_flow_service import process_message

logger = logging.getLogger(__name__)


async def handle_webhook_payload(
    session: AsyncSession,
    store_id: int,
    payload: dict[str, Any],
) -> None:
    """Parse a Meta WhatsApp webhook payload and dispatch.

    - ``type: "order"`` messages (native cart orders) go to ``process_meta_order``.
    - All other inbound messages (text, interactive, location, …) are answered
      with the native catalog message via ``process_message``.
    """
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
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

                if msg_type not in ("text", "interactive", "location", "button"):
                    logger.info("Unknown message type: %s from %s", msg_type, from_phone)
                    continue

                # Extract the body text, or for interactive replies the reply id.
                body = (msg.get("text") or {}).get("body", "")
                if msg_type == "interactive":
                    interactive = msg.get("interactive", {})
                    body = (
                        (interactive.get("button_reply") or {}).get("id")
                        or (interactive.get("list_reply") or {}).get("id")
                        or ""
                    )

                await process_message(
                    session=session,
                    store_id=store_id,
                    from_phone=from_phone,
                    message_type=msg_type,
                    message_body=body or "",
                )
