"""Pydantic schemas for Meta integration webhook/order processing."""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel, Field


class MetaProductItem(BaseModel):
    """A single product item within a WhatsApp order webhook."""

    product_retailer_id: str
    quantity: int
    item_price: int = 0
    currency: str = "INR"


class MetaOrder(BaseModel):
    """The `order` object within a WhatsApp order message webhook."""

    catalog_id: str
    text: str | None = None
    product_items: list[MetaProductItem] = Field(default_factory=list)


class MetaOrderMessage(BaseModel):
    """A WhatsApp order message from the webhook payload."""

    from_: str = Field(alias="from")
    id: str
    timestamp: str | None = None
    type: str = "order"
    order: MetaOrder | None = None


class OrderItemInput(BaseModel):
    """Validated order line item for creating a GrocerOS sale."""

    product_id: int
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal
