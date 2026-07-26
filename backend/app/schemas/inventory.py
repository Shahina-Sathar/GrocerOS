from datetime import datetime
from decimal import Decimal

from pydantic import Field

from app.models.inventory_transaction import InventoryTransactionType
from app.schemas.common import BaseSchema


class StockAdjustmentCreate(BaseSchema):
    product_id: int
    quantity: Decimal = Field(decimal_places=3)
    reason: str = Field(min_length=1, max_length=500)


class InventoryTransactionRead(BaseSchema):
    id: int
    store_id: int
    product_id: int
    transaction_type: InventoryTransactionType
    quantity: Decimal
    stock_before: Decimal
    stock_after: Decimal
    source_type: str | None
    source_id: int | None
    reason: str | None
    created_by_id: int | None
    created_at: datetime
