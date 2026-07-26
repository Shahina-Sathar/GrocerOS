from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.db.session import get_session
from app.models.user import User, UserRole
from app.repositories.supplier_repository import get_supplier, list_suppliers
from app.schemas.supplier import SupplierCreate, SupplierRead, SupplierUpdate
from app.services.supplier_service import create_supplier, deactivate_supplier, update_supplier

router = APIRouter()


@router.get("", response_model=list[SupplierRead])
async def read_suppliers(
    search: str | None = Query(default=None, min_length=1),
    include_inactive: bool = False,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return await list_suppliers(
        session,
        current_user.store_id,
        search=search,
        include_inactive=include_inactive,
    )


@router.post("", response_model=SupplierRead, status_code=status.HTTP_201_CREATED)
async def create_supplier_endpoint(
    supplier_in: SupplierCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    _ensure_can_manage_suppliers(current_user)
    return await create_supplier(session, current_user.store_id, supplier_in)


@router.get("/{supplier_id}", response_model=SupplierRead)
async def read_supplier(
    supplier_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    supplier = await get_supplier(session, current_user.store_id, supplier_id)
    if supplier is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found")
    return supplier


@router.patch("/{supplier_id}", response_model=SupplierRead)
async def update_supplier_endpoint(
    supplier_id: int,
    supplier_in: SupplierUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    _ensure_can_manage_suppliers(current_user)
    supplier = await get_supplier(session, current_user.store_id, supplier_id)
    if supplier is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found")
    return await update_supplier(session, current_user.store_id, supplier, supplier_in)


@router.delete("/{supplier_id}", response_model=SupplierRead)
async def delete_supplier(
    supplier_id: int,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    _ensure_can_manage_suppliers(current_user)
    supplier = await get_supplier(session, current_user.store_id, supplier_id)
    if supplier is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Supplier not found")
    return await deactivate_supplier(session, supplier)


def _ensure_can_manage_suppliers(user: User) -> None:
    if user.role == UserRole.CASHIER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")
