from datetime import date
from decimal import Decimal

from pydantic import Field

from app.schemas.common import BaseSchema


class PurchaseItemCreate(BaseSchema):
    product_id: int
    quantity: Decimal = Field(gt=0, decimal_places=3)
    unit_cost: Decimal = Field(ge=0, decimal_places=2)
    expiry_date: date | None = Field(default=None)
    batch_number: str | None = Field(default=None, max_length=80)


class PurchaseCreate(BaseSchema):
    supplier_id: int
    invoice_number: str | None = Field(default=None, max_length=80)
    purchase_date: date
    notes: str | None = None
    items: list[PurchaseItemCreate] = Field(min_length=1)


class PurchaseItemRead(BaseSchema):
    id: int
    store_id: int
    purchase_id: int
    product_id: int
    quantity: Decimal
    unit_cost: Decimal
    line_total: Decimal
    expiry_date: date | None = None
    batch_number: str | None = None


class PurchaseRead(BaseSchema):
    id: int
    store_id: int
    supplier_id: int
    invoice_number: str | None
    purchase_date: date
    total_amount: Decimal
    notes: str | None
    created_by_id: int | None
    items: list[PurchaseItemRead]
