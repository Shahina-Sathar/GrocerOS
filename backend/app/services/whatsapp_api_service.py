"""WhatsApp Cloud API client with built-in mock mode for development."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# Meta Graph API base
GRAPH_API_BASE = "https://graph.facebook.com/v21.0"


class WhatsAppAPIService:
    """Send WhatsApp messages via Meta Cloud API.

    In mock mode (default), messages are logged instead of sent.
    """

    def __init__(self, access_token: str, phone_number_id: str, mock_mode: bool = True) -> None:
        self.access_token = access_token
        self.phone_number_id = phone_number_id
        self.mock = mock_mode

    # ── Public API ────────────────────────────────────────────────────────────

    async def send_text(self, to: str, text: str, preview_url: bool = False) -> dict[str, Any]:
        """Send a plain text message."""
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "text",
            "text": {"preview_url": preview_url, "body": text},
        }
        return await self._send(payload)

    async def send_template(
        self,
        to: str,
        name: str,
        body_params: list[str],
        language: str = "en",
        url_suffix: str | None = None,
    ) -> dict[str, Any]:
        """Send a pre-approved template message.

        Templates are the only way to reach someone outside the 24-hour window
        Meta opens when *they* message the business. Order alerts go to the
        shopkeeper, who has no reason to message their own shop's number, so
        free-form text is usually rejected with error 131047 — and these are
        the messages a shop most needs to arrive.

        `name`, `language` and the number and order of `body_params` must match
        the approved template exactly. A mismatch is a rejected send, not a
        mangled message.

        `url_suffix` fills in the variable tail of a template whose button is a
        dynamic URL - the approved template holds the fixed part of the address
        and this supplies the rest. Pass it only for a template that was
        approved *with* such a button: sending a button component to a template
        that has none is rejected outright. Templates without one simply leave
        it out, which is why it defaults to None.
        """
        components: list[dict[str, Any]] = [
            {
                "type": "body",
                "parameters": [{"type": "text", "text": p} for p in body_params],
            }
        ]
        if url_suffix:
            components.append(
                {
                    "type": "button",
                    "sub_type": "url",
                    # Meta indexes buttons by position within the template, as a
                    # string. There is one button, so it is always "0".
                    "index": "0",
                    "parameters": [{"type": "text", "text": url_suffix}],
                }
            )
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "template",
            "template": {
                "name": name,
                "language": {"code": language},
                "components": components,
            },
        }
        return await self._send(payload)

    async def send_url_button(
        self,
        to: str,
        body_text: str,
        url: str,
        display_text: str = "Open our store",
    ) -> dict[str, Any]:
        """Send an interactive message with a single call-to-action URL button.

        ``display_text`` is truncated to 20 characters (Meta limit). The URL
        must be HTTPS.
        """
        interactive: dict[str, Any] = {
            "type": "cta_url",
            "body": {"text": body_text},
            "action": {
                "name": "cta_url",
                "parameters": {
                    "display_text": display_text[:20],
                    "url": url,
                },
            },
        }
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "interactive",
            "interactive": interactive,
        }
        return await self._send(payload)

    async def send_catalog_message(
        self,
        to: str,
        body_text: str,
        catalog_id: str | None = None,
        thumbnail_product_retailer_id: str | None = None,
    ) -> dict[str, Any]:
        """Send a catalog message: a 'View catalog' button that opens the
        full Meta catalog within WhatsApp (native cart).

        `thumbnail_product_retailer_id` is required by Meta — it renders the
        catalog thumbnail. If not provided, the first product from `catalog_id`
        is fetched and used as the thumbnail.
        """
        if not thumbnail_product_retailer_id and catalog_id:
            thumbnail_product_retailer_id = await self._first_retailer_id(catalog_id)

        interactive: dict[str, Any] = {
            "type": "catalog_message",
            "body": {"text": body_text},
            "action": {
                "name": "catalog_message",
                "parameters": {
                    "thumbnail_product_retailer_id": thumbnail_product_retailer_id or "",
                },
            },
        }
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "interactive",
            "interactive": interactive,
        }
        return await self._send(payload)

    async def _first_retailer_id(self, catalog_id: str) -> str | None:
        """Return the retailer_id of the first product in a catalog."""
        url = f"{GRAPH_API_BASE}/{catalog_id}/products"
        params = {"access_token": self.access_token, "fields": "retailer_id", "limit": 1}
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(url, params=params)
            if not resp.is_success:
                logger.error("Failed to fetch catalog products for thumbnail: %s", resp.text)
                return None
            data = resp.json().get("data", [])
            if data:
                return data[0].get("retailer_id")
            return None

    # ── Internal ──────────────────────────────────────────────────────────────

    async def _send(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.mock or not self.access_token or not self.phone_number_id:
            logger.info("[MOCK WhatsApp] Sending to %s:\n%s", payload.get("to"), json.dumps(payload, indent=2))
            return {"mock": True, "message_id": f"mock_{payload.get('to', 'unknown')}"}

        url = f"{GRAPH_API_BASE}/{self.phone_number_id}/messages"
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient() as client:
            resp = await client.post(url, headers=headers, json=payload, timeout=10)
            if not resp.is_success:
                error_body = resp.text
                logger.error(
                    "WhatsApp API error %s for %s: %s\nPayload: %s",
                    resp.status_code, url, error_body, json.dumps(payload, indent=2),
                )
                try:
                    error_detail = resp.json()
                    logger.error("WhatsApp API error detail: %s", json.dumps(error_detail, indent=2))
                except Exception:
                    pass
            resp.raise_for_status()
            return resp.json()
