from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category
from app.models.unit import Unit
from app.repositories.category_repository import get_category_by_name
from app.repositories.unit_repository import get_unit_by_name_or_symbol
from app.schemas.category import CategoryCreate
from app.schemas.unit import UnitCreate


async def create_category(session: AsyncSession, store_id: int, data: CategoryCreate) -> Category:
    name = data.name.strip()
    if not name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category name is required")

    existing = await get_category_by_name(session, store_id, name)
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Category already exists")

    category = Category(store_id=store_id, name=name)
    session.add(category)
    await session.commit()
    await session.refresh(category)
    return category


async def create_unit(session: AsyncSession, store_id: int, data: UnitCreate) -> Unit:
    name = data.name.strip()
    symbol = data.symbol.strip()
    if not name or not symbol:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unit name and symbol are required")

    existing = await get_unit_by_name_or_symbol(session, store_id, name, symbol)
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Unit already exists")

    unit = Unit(
        store_id=store_id,
        name=name,
        symbol=symbol,
        allows_decimal=data.allows_decimal,
    )
    session.add(unit)
    await session.commit()
    await session.refresh(unit)
    return unit
