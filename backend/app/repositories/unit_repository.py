from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.unit import Unit


async def get_unit_by_name_or_symbol(
    session: AsyncSession,
    store_id: int,
    name: str,
    symbol: str,
) -> Unit | None:
    result = await session.execute(
        select(Unit).where(
            Unit.store_id == store_id,
            or_(Unit.name == name.strip(), Unit.symbol == symbol.strip()),
        )
    )
    return result.scalar_one_or_none()


async def list_units(session: AsyncSession, store_id: int) -> list[Unit]:
    result = await session.execute(select(Unit).where(Unit.store_id == store_id).order_by(Unit.name))
    return list(result.scalars().all())
