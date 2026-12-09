from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.sale import Sale
from app.services import order_status_service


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
    order_source: str | None = None,
) -> list[Sale]:
    query = select(Sale).options(selectinload(Sale.items)).where(Sale.store_id == store_id)

    if order_source:
        query = query.where(Sale.order_source == order_source)

    result = await session.execute(
        query.order_by(Sale.sale_date.desc(), Sale.id.desc()).limit(limit).offset(offset)
    )
    return list(result.scalars().all())


async def update_sale_delivery_status(
    session: AsyncSession,
    store_id: int,
    sale_id: int,
    delivery_status: str,
    updated_by_id: int,
) -> tuple[Sale | None, bool]:
    """Move an order to a new fulfilment stage.

    Returns the order and whether this actually changed anything. The caller
    needs the second value: the shop taps these buttons on a phone, and the
    same status arriving twice is a double-tap, not a second event - messaging
    the customer again for it would be a bug they would notice immediately.
    """
    sale = await get_sale(session, store_id, sale_id)
    if sale is None:
        return None, False
    changed = order_status_service.advance(sale, delivery_status)
    if changed:
        sale.updated_by_id = updated_by_id
    await session.flush()
    return sale, changed


async def update_sale_payment_status(
    session: AsyncSession,
    store_id: int,
    sale_id: int,
    payment_status: str,
    updated_by_id: int,
) -> Sale | None:
    sale = await get_sale(session, store_id, sale_id)
    if sale is None:
        return None
    sale.payment_status = payment_status
    sale.updated_by_id = updated_by_id
    await session.flush()
    return sale
