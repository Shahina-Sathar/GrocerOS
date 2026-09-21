from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.db.session import get_session
from app.models.user import User, UserRole
from app.repositories.sale_repository import (
    get_sale,
    list_sales,
    update_sale_delivery_status,
    update_sale_payment_status,
)
from app.schemas.sale import PaymentStatusUpdate, SaleCreate, SaleRead, SaleReturnCreate
from app.schemas.whatsapp import DeliveryStatusUpdate, WhatsAppOrderRead, WhatsAppOrderItem
from app.services.sale_service import create_sale, return_sale_items

router = APIRouter()


@router.get("", response_model=list[SaleRead])
async def read_sales(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """List sales for the current store, most recent first."""
    return await list_sales(session, current_user.store_id, limit=limit, offset=offset)


@router.post("", response_model=SaleRead, status_code=status.HTTP_201_CREATED)
async def create_sale_endpoint(
    sale_in: SaleCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Create a sale and automatically reduce inventory."""
    return await create_sale(session, current_user.store_id, sale_in, current_user.id)


@router.get("/{sale_id}", response_model=SaleRead)
async def read_sale(
    sale_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Get a single sale with its line items."""
    sale = await get_sale(session, current_user.store_id, sale_id)
    if sale is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found")
    return sale


@router.get("/whatsapp-orders", response_model=list[SaleRead])
async def list_whatsapp_orders(
    limit: int = Query(default=50, ge=1, le=200),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """List WhatsApp orders for the current store."""
    return await list_sales(session, current_user.store_id, limit=limit, order_source="whatsapp")


@router.patch("/{sale_id}/delivery-status", response_model=SaleRead)
async def update_delivery_status(
    sale_id: int,
    data: DeliveryStatusUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Update delivery status of a sale (all roles can update)."""
    sale = await update_sale_delivery_status(
        session, current_user.store_id, sale_id, data.delivery_status, current_user.id,
    )
    if sale is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found")
    await session.commit()
    await session.refresh(sale)
    return sale


@router.patch("/{sale_id}/payment-status", response_model=SaleRead)
async def update_payment_status(
    sale_id: int,
    data: PaymentStatusUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Update payment status (e.g. mark a manual-UPI web order paid)."""
    sale = await update_sale_payment_status(
        session, current_user.store_id, sale_id, data.payment_status, current_user.id,
    )
    if sale is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found")
    await session.commit()
    await session.refresh(sale)
    return sale


@router.post("/{sale_id}/return", response_model=SaleRead)
async def return_sale_items_endpoint(
    sale_id: int,
    return_in: SaleReturnCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Process a return for items in a sale."""
    _ensure_can_bill(current_user)
    sale = await get_sale(session, current_user.store_id, sale_id)
    if sale is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found")
    return await return_sale_items(
        session,
        current_user.store_id,
        sale,
        return_in,
        current_user.id,
    )


def _ensure_can_bill(user: User) -> None:
    _ = user  # All roles including cashier can bill, but not return
