from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.sale import Sale


async def get_sale(session: AsyncSession, store_id: int, sale_id: int) -> Sale | None:
    result = await session.execute(
        select(Sale)
        .options(selectinload(Sale.items))
        .where(Sale.store_id == store_id, Sale.id == sale_id)
    )
    return result.scalar_one_or_none()


async def list_sales(
    session: AsyncSession,
    store_id: int,
    limit: int = 100,
    offset: int = 0,
) -> list[Sale]:
    result = await session.execute(
        select(Sale)
        .options(selectinload(Sale.items))
        .where(Sale.store_id == store_id)
        .order_by(Sale.sale_date.desc(), Sale.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())
