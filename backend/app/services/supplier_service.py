from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.supplier import Supplier
from app.repositories.supplier_repository import get_supplier_by_name
from app.schemas.supplier import SupplierCreate, SupplierUpdate


async def create_supplier(session: AsyncSession, store_id: int, data: SupplierCreate) -> Supplier:
    name = data.name.strip()
    if not name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Supplier name is required")

    existing = await get_supplier_by_name(session, store_id, name)
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Supplier already exists")

    supplier = Supplier(
        store_id=store_id,
        name=name,
        phone=_clean_optional(data.phone),
        email=_clean_optional(data.email),
        address=_clean_optional(data.address),
        notes=_clean_optional(data.notes),
    )
    session.add(supplier)
    await session.commit()
    await session.refresh(supplier)
    return supplier


async def update_supplier(
    session: AsyncSession,
    store_id: int,
    supplier: Supplier,
    data: SupplierUpdate,
) -> Supplier:
    updates = data.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] is not None:
        name = updates["name"].strip()
        if not name:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Supplier name is required")

        existing = await get_supplier_by_name(session, store_id, name, exclude_supplier_id=supplier.id)
        if existing is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Supplier already exists")
        supplier.name = name

    for field in ("phone", "email", "address", "notes"):
        if field in updates:
            setattr(supplier, field, _clean_optional(updates[field]))
    if "is_active" in updates and updates["is_active"] is not None:
        supplier.is_active = updates["is_active"]

    await session.commit()
    await session.refresh(supplier)
    return supplier


async def deactivate_supplier(session: AsyncSession, supplier: Supplier) -> Supplier:
    supplier.is_active = False
    await session.commit()
    await session.refresh(supplier)
    return supplier


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None
