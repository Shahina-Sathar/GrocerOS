from decimal import Decimal
from typing import Annotated

from pydantic import Field, field_validator

from app.models.product import ProductType
from app.schemas.common import BaseSchema


def _blank_to_none(value: str | None) -> str | None:
    """Treat an empty or whitespace-only field as "not set".

    Clearing the group box in the admin form sends `""`, not `null`. Stored as
    written, that would gather every cleared product into one nameless group.
    """
    if value is None:
        return None
    trimmed = value.strip()
    return trimmed or None


VariantGroup = Annotated[str | None, Field(default=None, max_length=80)]
VariantLabel = Annotated[str | None, Field(default=None, max_length=40)]


class ProductBase(BaseSchema):
    category_id: int
    unit_id: int
    name: str = Field(min_length=1, max_length=160)
    sku: str | None = Field(default=None, max_length=64)
    barcode: str | None = Field(default=None, max_length=64)
    product_type: ProductType
    purchase_price: Decimal = Field(ge=0, decimal_places=2)
    selling_price: Decimal = Field(ge=0, decimal_places=2)
    low_stock_threshold: Decimal = Field(default=0, ge=0, decimal_places=3)
    # Sizes of one shopper-facing product; both must be set to take effect.
    variant_group: VariantGroup = None
    variant_label: VariantLabel = None

    _tidy_variants = field_validator("variant_group", "variant_label")(_blank_to_none)


class ProductCreate(ProductBase):
    opening_stock: Decimal = Field(default=0, ge=0, decimal_places=3)


class ProductUpdate(BaseSchema):
    category_id: int | None = None
    unit_id: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=160)
    sku: str | None = Field(default=None, max_length=64)
    barcode: str | None = Field(default=None, max_length=64)
    product_type: ProductType | None = None
    purchase_price: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    selling_price: Decimal | None = Field(default=None, ge=0, decimal_places=2)
    low_stock_threshold: Decimal | None = Field(default=None, ge=0, decimal_places=3)
    is_active: bool | None = None
    image_url: str | None = None
    variant_group: VariantGroup = None
    variant_label: VariantLabel = None

    _tidy_variants = field_validator("variant_group", "variant_label")(_blank_to_none)


class InventoryRead(BaseSchema):
    current_stock: Decimal


class ProductRead(ProductBase):
    id: int
    store_id: int
    is_active: bool
    inventory: InventoryRead | None = None
    is_clearance: bool = False
    clearance_price: Decimal | None = None
    clearance_discount_percent: Decimal | None = None
    clearance_image_url: str | None = None
    clearance_description: str | None = None
    image_url: str | None = None
    synced_to_whatsapp: bool = False

class StockAdjustment(BaseSchema):
    quantity_change: Decimal = Field(...)
    reason: str = Field(min_length=1, max_length=500)
