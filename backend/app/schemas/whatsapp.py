"""Pydantic schemas for WhatsApp integration (order display/status)."""

from datetime import datetime
from decimal import Decimal

from pydantic import Field

from app.schemas.common import BaseSchema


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
    # `packing` is the stage the customer asked to see - "have they started
    # collecting my items". `ready` is kept for orders that were already
    # sitting on it; the admin no longer offers it as a step.
    delivery_status: str = Field(
        ...,
        pattern=r"^(pending|accepted|packing|ready|out_for_delivery|delivered|cancelled)$",
    )
