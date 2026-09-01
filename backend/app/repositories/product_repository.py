from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.inventory import Inventory
from app.models.product import Product


async def get_product(session: AsyncSession, store_id: int, product_id: int) -> Product | None:
    result = await session.execute(
        select(Product)
        .options(selectinload(Product.inventory), selectinload(Product.category), selectinload(Product.unit))
        .where(Product.store_id == store_id, Product.id == product_id)
    )
    return result.scalar_one_or_none()


async def get_product_by_sku_or_barcode(
    session: AsyncSession,
    store_id: int,
    sku: str | None,
    barcode: str | None,
    exclude_product_id: int | None = None,
) -> Product | None:
    checks = []
    if sku:
        checks.append(Product.sku == sku)
    if barcode:
        checks.append(Product.barcode == barcode)
    if not checks:
        return None

    query = select(Product).where(Product.store_id == store_id, or_(*checks))
    if exclude_product_id is not None:
        query = query.where(Product.id != exclude_product_id)

    result = await session.execute(query)
    return result.scalar_one_or_none()


async def list_products(
    session: AsyncSession,
    store_id: int,
    search: str | None = None,
    low_stock_only: bool = False,
    include_inactive: bool = False,
) -> list[Product]:
    query = (
        select(Product)
        .options(selectinload(Product.inventory), selectinload(Product.category), selectinload(Product.unit))
        .where(Product.store_id == store_id)
        .order_by(Product.name)
    )

    if not include_inactive:
        query = query.where(Product.is_active.is_(True))
    if search:
        pattern = f"%{search}%"
        query = query.where(
            or_(Product.name.ilike(pattern), Product.sku.ilike(pattern), Product.barcode.ilike(pattern))
        )
    if low_stock_only:
        query = query.join(Product.inventory).where(Inventory.current_stock <= Product.low_stock_threshold)

    result = await session.execute(query)
    return list(result.scalars().all())
