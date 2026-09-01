from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory_transaction import InventoryTransaction, InventoryTransactionType
from app.repositories.inventory_repository import get_inventory_for_update
from app.repositories.product_repository import get_product


async def record_stock_movement(
    session: AsyncSession,
    store_id: int,
    product_id: int,
    transaction_type: InventoryTransactionType,
    quantity: Decimal,
    created_by_id: int | None = None,
    source_type: str | None = None,
    source_id: int | None = None,
    reason: str | None = None,
    commit: bool = True,
) -> InventoryTransaction:
    if quantity == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Stock movement quantity cannot be zero",
        )

    product = await get_product(session, store_id, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    inventory = await get_inventory_for_update(session, store_id, product_id)
    if inventory is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory not found")

    stock_before = inventory.current_stock
    stock_after = stock_before + quantity
    if stock_after < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Stock movement would make inventory negative",
        )

    inventory.current_stock = stock_after
    transaction = InventoryTransaction(
        store_id=store_id,
        product_id=product_id,
        transaction_type=transaction_type,
        quantity=quantity,
        stock_before=stock_before,
        stock_after=stock_after,
        source_type=source_type,
        source_id=source_id,
        reason=_clean_optional(reason),
        created_by_id=created_by_id,
    )
    session.add(transaction)

    if commit:
        await session.commit()
        await session.refresh(transaction)
        # Best-effort: propagate inventory change to the Meta catalog if the
        # product is synced. Never let a Meta sync failure break the stock op.
        if product.synced_to_whatsapp:
            try:
                from app.integrations.meta.catalog_sync import sync_inventory

                await sync_inventory(session, store_id, [product_id])
            except Exception:
                import logging

                logging.getLogger(__name__).exception(
                    "Meta inventory sync failed for product %s", product_id
                )
    else:
        await session.flush()

    return transaction


async def record_opening_stock(
    session: AsyncSession,
    store_id: int,
    product_id: int,
    quantity: Decimal,
    created_by_id: int | None = None,
    commit: bool = True,
) -> InventoryTransaction | None:
    if quantity == 0:
        return None
    if quantity < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Opening stock cannot be negative",
        )

    return await record_stock_movement(
        session,
        store_id,
        product_id,
        InventoryTransactionType.OPENING_STOCK,
        quantity,
        created_by_id=created_by_id,
        reason="Opening stock",
        commit=commit,
    )


async def record_stock_adjustment(
    session: AsyncSession,
    store_id: int,
    product_id: int,
    quantity: Decimal,
    reason: str,
    created_by_id: int,
) -> InventoryTransaction:
    cleaned_reason = _clean_optional(reason)
    if cleaned_reason is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Adjustment reason is required")

    return await record_stock_movement(
        session,
        store_id,
        product_id,
        InventoryTransactionType.ADJUSTMENT,
        quantity,
        created_by_id=created_by_id,
        reason=cleaned_reason,
    )


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None
