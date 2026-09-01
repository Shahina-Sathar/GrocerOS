"""Pydantic schemas for clearance management."""

from decimal import Decimal

from pydantic import Field

from app.schemas.common import BaseSchema


class ClearanceMark(BaseSchema):
    """Mark a product as clearance."""

    clearance_price: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    clearance_discount_percent: Decimal | None = Field(default=None, ge=0, le=100, decimal_places=2)
    clearance_description: str | None = Field(default=None, max_length=500)

    @property
    def effective_clearance_price(self, selling_price: Decimal) -> Decimal | None:
        """Calculate the effective clearance price."""
        if self.clearance_price is not None:
            return self.clearance_price
        if self.clearance_discount_percent is not None:
            discount = selling_price * self.clearance_discount_percent / Decimal("100")
            return (selling_price - discount).quantize(Decimal("0.01"))
        return None


class ClearanceImageUpload(BaseSchema):
    """Response after uploading clearance image."""

    image_url: str


class ClearanceStatus(BaseSchema):
    """Response for clearance status update."""

    product_id: int
    is_clearance: bool
    clearance_price: Decimal | None = None
    clearance_discount_percent: Decimal | None = None
    clearance_image_url: str | None = None
    clearance_description: str | None = None
    synced_to_whatsapp: bool = False
