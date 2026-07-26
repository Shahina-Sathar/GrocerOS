from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.purchase import Purchase


async def get_purchase(session: AsyncSession, store_id: int, purchase_id: int) -> Purchase | None:
    result = await session.execute(
        select(Purchase)
        .options(selectinload(Purchase.items))
        .where(Purchase.store_id == store_id, Purchase.id == purchase_id)
    )
    return result.scalar_one_or_none()


async def get_purchase_by_invoice(
    session: AsyncSession,
    store_id: int,
    invoice_number: str | None,
) -> Purchase | None:
    if not invoice_number:
        return None

    result = await session.execute(
        select(Purchase).where(
            Purchase.store_id == store_id,
            Purchase.invoice_number == invoice_number.strip(),
        )
    )
    return result.scalar_one_or_none()


async def list_purchases(session: AsyncSession, store_id: int, limit: int = 100) -> list[Purchase]:
    result = await session.execute(
        select(Purchase)
        .options(selectinload(Purchase.items))
        .where(Purchase.store_id == store_id)
        .order_by(Purchase.purchase_date.desc(), Purchase.id.desc())
        .limit(limit)
    )
    return list(result.scalars().all())
