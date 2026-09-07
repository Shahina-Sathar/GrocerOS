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

    async def send_interactive_buttons(
        self,
        to: str,
        body_text: str,
        buttons: list[dict[str, str]],
        header_text: str | None = None,
        footer_text: str | None = None,
    ) -> dict[str, Any]:
        """Send a message with interactive buttons."""
        interactive: dict[str, Any] = {
            "type": "button",
            "body": {"text": body_text},
        }
        if header_text:
            interactive["header"] = {"type": "text", "text": header_text}
        if footer_text:
            interactive["footer"] = {"text": footer_text}
        interactive["action"] = {
            "buttons": [
                {"type": "reply", "reply": {"id": b["id"], "title": b["title"][:20]}}
                for b in buttons
            ]
        }
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "interactive",
            "interactive": interactive,
        }
        return await self._send(payload)

    async def send_interactive_list(
        self,
        to: str,
        body_text: str,
        button_text: str,
        sections: list[dict[str, Any]],
        header_text: str | None = None,
    ) -> dict[str, Any]:
        """Send an interactive list message (good for menus)."""
        interactive: dict[str, Any] = {
            "type": "list",
            "body": {"text": body_text},
            "action": {
                "button": button_text[:20],
                "sections": sections,
            },
        }
        if header_text:
            interactive["header"] = {"type": "text", "text": header_text}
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

    async def send_product_list(
        self,
        to: str,
        body_text: str,
        header_text: str,
        catalog_id: str,
        sections: list[dict[str, Any]],
        footer_text: str | None = None,
    ) -> dict[str, Any]:
        """Send a multi-product message: up to 30 catalog products grouped in
        sections. Customers can tap products and add them to the native cart.

        `sections` is a list of:
        {"title": "Section", "product_items": [{"product_retailer_id": "SKU-1"}, ...]}
        """
        interactive: dict[str, Any] = {
            "type": "product_list",
            "header": {"type": "text", "text": header_text},
            "body": {"text": body_text},
            "action": {
                "catalog_id": catalog_id,
                "sections": sections,
            },
        }
        if footer_text:
            interactive["footer"] = {"text": footer_text}
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "interactive",
            "interactive": interactive,
        }
        return await self._send(payload)

    async def send_template(
        self, to: str, template_name: str, components: list[dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        """Send a pre-approved message template."""
        payload: dict[str, Any] = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "template",
            "template": {"name": template_name, "language": {"code": "en"}},
        }
        if components:
            payload["template"]["components"] = components
        return await self._send(payload)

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
