from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory import Inventory
from app.models.inventory_transaction import InventoryTransaction, InventoryTransactionType


async def get_inventory_for_update(
    session: AsyncSession,
    store_id: int,
    product_id: int,
) -> Inventory | None:
    result = await session.execute(
        select(Inventory)
        .where(Inventory.store_id == store_id, Inventory.product_id == product_id)
        .with_for_update()
    )
    return result.scalar_one_or_none()


async def list_inventory_transactions(
    session: AsyncSession,
    store_id: int,
    product_id: int | None = None,
    transaction_type: InventoryTransactionType | None = None,
    limit: int = 100,
) -> list[InventoryTransaction]:
    query = (
        select(InventoryTransaction)
        .where(InventoryTransaction.store_id == store_id)
        .order_by(InventoryTransaction.created_at.desc(), InventoryTransaction.id.desc())
        .limit(limit)
    )

    if product_id is not None:
        query = query.where(InventoryTransaction.product_id == product_id)
    if transaction_type is not None:
        query = query.where(InventoryTransaction.transaction_type == transaction_type)

    result = await session.execute(query)
    return list(result.scalars().all())
