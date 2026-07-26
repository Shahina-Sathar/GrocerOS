from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.db.session import get_session
from app.models.user import User, UserRole
from app.repositories.purchase_repository import get_purchase, list_purchases
from app.schemas.purchase import PurchaseCreate, PurchaseRead
from app.services.purchase_service import create_purchase

router = APIRouter()


@router.get("", response_model=list[PurchaseRead])
async def read_purchases(
    limit: int = Query(default=100, ge=1, le=500),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """List all purchases for the current store, most recent first."""
    return await list_purchases(session, current_user.store_id, limit=limit)


@router.post("", response_model=PurchaseRead, status_code=status.HTTP_201_CREATED)
async def create_purchase_endpoint(
    purchase_in: PurchaseCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Create a purchase and automatically increase inventory."""
    _ensure_can_manage_purchases(current_user)
    return await create_purchase(session, current_user.store_id, purchase_in, current_user.id)


@router.get("/{purchase_id}", response_model=PurchaseRead)
async def read_purchase(
    purchase_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get a single purchase with its line items."""
    purchase = await get_purchase(session, current_user.store_id, purchase_id)
    if purchase is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Purchase not found")
    return purchase


def _ensure_can_manage_purchases(user: User) -> None:
    if user.role == UserRole.CASHIER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")
