from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category


async def get_category_by_name(session: AsyncSession, store_id: int, name: str) -> Category | None:
    result = await session.execute(
        select(Category).where(Category.store_id == store_id, Category.name == name.strip())
    )
    return result.scalar_one_or_none()


async def list_categories(session: AsyncSession, store_id: int) -> list[Category]:
    result = await session.execute(
        select(Category).where(Category.store_id == store_id).order_by(Category.name)
    )
    return list(result.scalars().all())
