"""Pydantic schemas for WhatsApp integration."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import Field

from app.schemas.common import BaseSchema


# ── Incoming Webhook Payloads ────────────────────────────────────────────────

class WhatsAppWebhookEntry(BaseSchema):
    """A single entry in Meta's webhook payload."""
    id: str = ""
    changes: list[dict[str, Any]] = []


class WhatsAppWebhookPayload(BaseSchema):
    """Top-level webhook payload from Meta."""
    object: str = ""
    entry: list[WhatsAppWebhookEntry] = []


class WhatsAppTextMessage(BaseSchema):
    """Extracted text message from webhook."""
    from_phone: str = Field(alias="from")
    text_body: str = ""
    timestamp: str = ""
    message_id: str = ""


class WhatsAppLocationMessage(BaseSchema):
    """Extracted location message from webhook."""
    from_phone: str = Field(alias="from")
    latitude: float = 0.0
    longitude: float = 0.0
    timestamp: str = ""
    message_id: str = ""


class WhatsAppInteractiveReply(BaseSchema):
    """Extracted interactive button/list reply."""
    from_phone: str = Field(alias="from")
    reply_id: str = ""
    reply_title: str = ""
    timestamp: str = ""
    message_id: str = ""


# ── Outgoing Message Schemas ─────────────────────────────────────────────────

class WhatsAppTextOut(BaseSchema):
    """Simple text message to send."""
    to: str
    text: str
    preview_url: bool = False


class WhatsAppButton(BaseSchema):
    """A single interactive button."""
    id: str
    title: str


class WhatsAppInteractiveButtons(BaseSchema):
    """Interactive message with buttons."""
    to: str
    header_text: str | None = None
    body_text: str
    footer_text: str | None = None
    buttons: list[WhatsAppButton] = []


class WhatsAppListSection(BaseSchema):
    """A section in a list message."""
    title: str
    rows: list[dict[str, str]]  # [{id, title, description}]


class WhatsAppListMessage(BaseSchema):
    """Interactive list message."""
    to: str
    header_text: str | None = None
    body_text: str
    button_text: str
    sections: list[WhatsAppListSection] = []


# ── Cart Schemas ─────────────────────────────────────────────────────────────

class CartItemData(BaseSchema):
    """A single item in the cart (stored in JSON)."""
    product_id: int
    name: str
    quantity: Decimal = Decimal("0")
    unit_price: Decimal = Decimal("0")
    line_total: Decimal = Decimal("0")
    unit_symbol: str = ""


# ── Address Schemas ──────────────────────────────────────────────────────────

class SavedAddress(BaseSchema):
    """A saved delivery address."""
    id: int
    label: str | None = None
    address: str
    latitude: float | None = None
    longitude: float | None = None
    is_default: bool = False


# ── API Response Schemas ─────────────────────────────────────────────────────

class WhatsAppOrderItem(BaseSchema):
    """An item in a WhatsApp order."""
    product_id: int
    product_name: str
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal


class WhatsAppOrderRead(BaseSchema):
    """A WhatsApp order displayed in the frontend."""
    id: int
    sale_id: int
    customer_name: str | None = None
    customer_phone: str | None = None
    total_amount: Decimal
    delivery_address: str | None = None
    delivery_status: str = "pending"
    delivery_distance_km: Decimal | None = None
    order_source: str = "whatsapp"
    created_at: datetime | None = None
    items: list[WhatsAppOrderItem] = []


class DeliveryStatusUpdate(BaseSchema):
    """Update delivery status for an order."""
    delivery_status: str = Field(
        ...,
        pattern=r"^(pending|accepted|ready|out_for_delivery|delivered|cancelled)$",
    )
