from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.store import Store
from app.schemas.store import StoreUpdate


async def get_store(session: AsyncSession, store_id: int) -> Store | None:
    result = await session.execute(select(Store).where(Store.id == store_id, Store.is_active.is_(True)))
    return result.scalar_one_or_none()


async def update_store(session: AsyncSession, store: Store, data: StoreUpdate) -> Store:
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(store, field, value)
    await session.commit()
    await session.refresh(store)
    return store
