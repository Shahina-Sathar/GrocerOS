"""Service for generating expiry alerts based on purchase item expiry dates."""

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.inventory import Inventory
from app.models.product import Product
from app.models.purchase import PurchaseItem


async def get_expiring_soon(
    session: AsyncSession,
    store_id: int,
    within_days: int = 7,
) -> list[dict]:
    """
    Return products whose purchase batches are expiring within `within_days` days.

    Each result contains:
      - product_id
      - product_name
      - expiry_date (earliest expiring batch)
      - batch_number
      - days_remaining
      - current_stock
    """
    today = date.today()
    cutoff = today + timedelta(days=within_days)

    result = await session.execute(
        select(PurchaseItem)
        .options(selectinload(PurchaseItem.product).selectinload(Product.inventory))
        .where(
            PurchaseItem.store_id == store_id,
            PurchaseItem.expiry_date.isnot(None),
            PurchaseItem.expiry_date >= today,
            PurchaseItem.expiry_date <= cutoff,
        )
        .order_by(PurchaseItem.expiry_date)
    )
    items = list(result.scalars().all())

    alerts: list[dict] = []
    seen_products: set[int] = set()

    for item in items:
        if item.product_id in seen_products:
            continue
        seen_products.add(item.product_id)

        product = item.product
        inventory: Inventory | None = product.inventory

        alerts.append(
            {
                "product_id": product.id,
                "product_name": product.name,
                "expiry_date": item.expiry_date.isoformat(),
                "batch_number": item.batch_number or "",
                "days_remaining": (item.expiry_date - today).days,
                "current_stock": float(inventory.current_stock) if inventory else 0.0,
                "selling_price": float(product.selling_price),
            }
        )

    return alerts


async def get_purchase_items_by_product(
    session: AsyncSession,
    store_id: int,
    product_id: int,
) -> list[PurchaseItem]:
    """Get all purchase items for a product, ordered by expiry_date ascending."""
    result = await session.execute(
        select(PurchaseItem)
        .where(
            PurchaseItem.store_id == store_id,
            PurchaseItem.product_id == product_id,
        )
        .order_by(PurchaseItem.expiry_date.asc().nulls_last())
    )
    return list(result.scalars().all())
