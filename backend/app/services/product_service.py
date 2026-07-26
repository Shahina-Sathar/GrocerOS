from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal

from app.models.category import Category
from app.models.inventory import Inventory
from app.models.product import Product
from app.models.unit import Unit
from app.repositories.product_repository import get_product, get_product_by_sku_or_barcode
from app.schemas.product import ProductCreate, ProductUpdate
from app.services.stock_service import record_opening_stock

from app.services.stock_service import record_stock_movement
from app.models.inventory_transaction import InventoryTransactionType
from app.schemas.product import StockAdjustment


async def create_product(
    session: AsyncSession,
    store_id: int,
    data: ProductCreate,
    created_by_id: int | None = None,
) -> Product:
    await _validate_category_and_unit(session, store_id, data.category_id, data.unit_id)
    await _ensure_unique_identifiers(session, store_id, data.sku, data.barcode)

    product = Product(
        store_id=store_id,
        category_id=data.category_id,
        unit_id=data.unit_id,
        name=data.name.strip(),
        sku=_clean_optional_code(data.sku),
        barcode=_clean_optional_code(data.barcode),
        product_type=data.product_type,
        purchase_price=data.purchase_price,
        selling_price=data.selling_price,
        low_stock_threshold=data.low_stock_threshold,
    )
    session.add(product)
    await session.flush()

    inventory = Inventory(
        store_id=store_id,
        product_id=product.id,
        current_stock=0,
    )
    session.add(inventory)
    await session.flush()

    await record_opening_stock(
        session,
        store_id,
        product.id,
        data.opening_stock,
        created_by_id=created_by_id,
        commit=False,
    )

    await session.commit()
    await session.refresh(product, attribute_names=["inventory"])
    return product


async def update_product(session: AsyncSession, store_id: int, product: Product, data: ProductUpdate) -> Product:
    updates = data.model_dump(exclude_unset=True)

    category_id = updates.get("category_id", product.category_id)
    unit_id = updates.get("unit_id", product.unit_id)
    await _validate_category_and_unit(session, store_id, category_id, unit_id)

    sku = _clean_optional_code(updates.get("sku")) if "sku" in updates else product.sku
    barcode = _clean_optional_code(updates.get("barcode")) if "barcode" in updates else product.barcode
    await _ensure_unique_identifiers(session, store_id, sku, barcode, exclude_product_id=product.id)

    for field, value in updates.items():
        if field == "name" and value is not None:
            value = value.strip()
        if field in {"sku", "barcode"}:
            value = _clean_optional_code(value)
        setattr(product, field, value)

    await session.commit()
    await session.refresh(product, attribute_names=["inventory"])
    return product

# Add at module level with other functions
async def adjust_product_stock(
    session: AsyncSession,
    store_id: int,
    product_id: int,
    quantity_change: Decimal,
    reason: str,
    user_id: int,
) -> Product:
    """Adjust product stock and record transaction"""
    product = await get_product(session, store_id, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    await record_stock_movement(
        session=session,
        store_id=store_id,
        product_id=product_id,
        transaction_type=InventoryTransactionType.ADJUSTMENT,
        quantity=quantity_change,
        created_by_id=user_id,
        reason=reason,
    )
    
    await session.refresh(product, attribute_names=["inventory"])
    return product


async def deactivate_product(session: AsyncSession, product: Product) -> Product:
    product.is_active = False
    await session.commit()
    await session.refresh(product, attribute_names=["inventory"])
    return product


async def _validate_category_and_unit(
    session: AsyncSession,
    store_id: int,
    category_id: int,
    unit_id: int,
) -> None:
    category_result = await session.execute(
        select(Category.id).where(Category.id == category_id, Category.store_id == store_id)
    )
    unit_result = await session.execute(select(Unit.id).where(Unit.id == unit_id, Unit.store_id == store_id))

    if category_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category not found for store")
    if unit_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unit not found for store")


async def _ensure_unique_identifiers(
    session: AsyncSession,
    store_id: int,
    sku: str | None,
    barcode: str | None,
    exclude_product_id: int | None = None,
) -> None:
    existing = await get_product_by_sku_or_barcode(session, store_id, sku, barcode, exclude_product_id)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A product with this SKU or barcode already exists in this store",
        )


def _clean_optional_code(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None
