from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.db.session import get_session
from app.models.inventory_transaction import InventoryTransactionType
from app.models.user import User, UserRole
from app.repositories.inventory_repository import list_inventory_transactions
from app.schemas.inventory import InventoryTransactionRead, StockAdjustmentCreate
from app.services.stock_service import record_stock_adjustment

router = APIRouter()


@router.get("/transactions", response_model=list[InventoryTransactionRead])
async def read_inventory_transactions(
    product_id: int | None = None,
    transaction_type: InventoryTransactionType | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return await list_inventory_transactions(
        session,
        current_user.store_id,
        product_id=product_id,
        transaction_type=transaction_type,
        limit=limit,
    )


@router.post("/adjustments", response_model=InventoryTransactionRead, status_code=status.HTTP_201_CREATED)
async def create_stock_adjustment(
    adjustment_in: StockAdjustmentCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    _ensure_can_adjust_stock(current_user)
    return await record_stock_adjustment(
        session,
        current_user.store_id,
        adjustment_in.product_id,
        adjustment_in.quantity,
        adjustment_in.reason,
        current_user.id,
    )


def _ensure_can_adjust_stock(user: User) -> None:
    if user.role == UserRole.CASHIER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")
