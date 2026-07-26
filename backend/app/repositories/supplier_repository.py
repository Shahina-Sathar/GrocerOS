from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.supplier import Supplier


async def get_supplier(session: AsyncSession, store_id: int, supplier_id: int) -> Supplier | None:
    result = await session.execute(
        select(Supplier).where(Supplier.store_id == store_id, Supplier.id == supplier_id)
    )
    return result.scalar_one_or_none()


async def get_supplier_by_name(
    session: AsyncSession,
    store_id: int,
    name: str,
    exclude_supplier_id: int | None = None,
) -> Supplier | None:
    query = select(Supplier).where(Supplier.store_id == store_id, Supplier.name == name.strip())
    if exclude_supplier_id is not None:
        query = query.where(Supplier.id != exclude_supplier_id)

    result = await session.execute(query)
    return result.scalar_one_or_none()


async def list_suppliers(
    session: AsyncSession,
    store_id: int,
    search: str | None = None,
    include_inactive: bool = False,
) -> list[Supplier]:
    query = select(Supplier).where(Supplier.store_id == store_id).order_by(Supplier.name)

    if not include_inactive:
        query = query.where(Supplier.is_active.is_(True))
    if search:
        query = query.where(Supplier.name.ilike(f"%{search}%"))

    result = await session.execute(query)
    return list(result.scalars().all())
