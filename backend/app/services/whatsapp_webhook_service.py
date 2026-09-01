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
    """Parse a Meta WhatsApp webhook payload and dispatch to the flow service."""
    entries = payload.get("entry", [])
    for entry in entries:
        changes = entry.get("changes", [])
        for change in changes:
            value = change.get("value", {})
            messages = value.get("messages", [])
            metadata = value.get("metadata", {})

            for msg in messages:
                from_phone = msg.get("from", "")
                msg_type = msg.get("type", "text")
                msg_id = msg.get("id", "")

                # NEW: Handle native WhatsApp cart order messages.
                if msg_type == "order":
                    try:
                        await process_meta_order(session, store_id, msg)
                    except Exception:
                        logger.exception("Failed to process Meta order for store %s", store_id)
                    continue

                # Extract message body based on type
                text_body = ""
                latitude = None
                longitude = None
                interactive_reply_id = ""

                if msg_type == "text":
                    text_body = (msg.get("text") or {}).get("body", "")
                elif msg_type == "interactive":
                    interactive = msg.get("interactive", {})
                    button_reply = interactive.get("button_reply") or {}
                    list_reply = interactive.get("list_reply") or {}
                    interactive_reply_id = button_reply.get("id") or list_reply.get("id") or ""
                elif msg_type == "location":
                    loc = msg.get("location", {})
                    latitude = loc.get("latitude")
                    longitude = loc.get("longitude")
                elif msg_type == "button":
                    logger.info("Unhandled message type: %s from %s", msg_type, from_phone)
                    continue
                else:
                    logger.info("Unknown message type: %s from %s", msg_type, from_phone)
                    continue

                if interactive_reply_id:
                    await process_message(
                        session=session,
                        store_id=store_id,
                        from_phone=from_phone,
                        message_type="interactive",
                        message_body=interactive_reply_id,
                    )
                elif latitude is not None and longitude is not None:
                    await process_message(
                        session=session,
                        store_id=store_id,
                        from_phone=from_phone,
                        message_type="location",
                        message_body="",
                        latitude=float(latitude),
                        longitude=float(longitude),
                    )
                else:
                    await process_message(
                        session=session,
                        store_id=store_id,
                        from_phone=from_phone,
                        message_type="text",
                        message_body=text_body or "",
                    )
