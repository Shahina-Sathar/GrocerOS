from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal

from app.auth.dependencies import get_current_user
from app.db.session import get_session
from app.models.user import User, UserRole
from app.repositories.product_repository import get_product, list_products
from app.schemas.product import ProductCreate, ProductRead, ProductUpdate, StockAdjustment
from app.services.product_service import create_product, deactivate_product, update_product,  adjust_product_stock

router = APIRouter()


@router.get("", response_model=list[ProductRead])
async def read_products(
    search: str | None = Query(default=None, min_length=1),
    low_stock_only: bool = False,
    include_inactive: bool = False,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> list:
    return await list_products(
        session,
        current_user.store_id,
        search=search,
        low_stock_only=low_stock_only,
        include_inactive=include_inactive,
    )


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
async def create_product_endpoint(
    product_in: ProductCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    _ensure_can_manage_products(current_user)
    return await create_product(session, current_user.store_id, product_in, created_by_id=current_user.id)


@router.get("/{product_id}", response_model=ProductRead)
async def read_product(
    product_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    product = await get_product(session, current_user.store_id, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


@router.patch("/{product_id}", response_model=ProductRead)
async def update_product_endpoint(
    product_id: int,
    product_in: ProductUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    _ensure_can_manage_products(current_user)
    product = await get_product(session, current_user.store_id, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return await update_product(session, current_user.store_id, product, product_in)


@router.delete("/{product_id}", response_model=ProductRead)
async def delete_product(
    product_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    _ensure_can_manage_products(current_user)
    product = await get_product(session, current_user.store_id, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return await deactivate_product(session, product)

@router.post("/{product_id}/adjust-stock")
async def adjust_stock_endpoint(
    product_id: int,
    quantity_change: Decimal,
    reason: str,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    _ensure_can_manage_products(current_user)
    return await adjust_product_stock(
        session, 
        current_user.store_id, 
        product_id, 
        quantity_change, 
        reason, 
        current_user.id
    )


def _ensure_can_manage_products(user: User) -> None:
    if user.role == UserRole.CASHIER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")
