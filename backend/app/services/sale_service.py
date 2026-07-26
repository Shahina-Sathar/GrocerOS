from decimal import Decimal

from fastapi import HTTPException, status

# Delivery configuration
FREE_DELIVERY_MIN = Decimal("89.00")  # Free delivery for orders >= Rs 89
DELIVERY_FEE = Decimal("20.00")       # Flat delivery fee for smaller orders
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory_transaction import InventoryTransactionType
from app.models.sale import Sale, SaleItem
from app.repositories.product_repository import get_product
from app.repositories.sale_repository import get_sale
from app.schemas.sale import SaleCreate, SaleReturnCreate
from app.services.stock_service import record_stock_movement


async def create_sale(
    session: AsyncSession,
    store_id: int,
    data: SaleCreate,
    created_by_id: int,
) -> Sale:
    # Validate all products exist
    product_ids = {item.product_id for item in data.items}
    products = {pid: await get_product(session, store_id, pid) for pid in product_ids}
    missing = [pid for pid, p in products.items() if p is None]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Products not found for store: {missing}",
        )

    # Calculate totals
    subtotal = Decimal("0.00")
    sale_items: list[SaleItem] = []

    for item_in in data.items:
        product = products[item_in.product_id]
        if not product.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Product '{product.name}' is inactive",
            )

        # Check stock availability
        if product.inventory and product.inventory.current_stock < item_in.quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient stock for '{product.name}': "
                f"available {product.inventory.current_stock}, "
                f"requested {item_in.quantity}",
            )

        line_total = _money(item_in.quantity * item_in.unit_price)
        subtotal += line_total

        sale_items.append(
            SaleItem(
                store_id=store_id,
                product_id=item_in.product_id,
                quantity=item_in.quantity,
                unit_price=item_in.unit_price,
                line_total=line_total,
            )
        )

    discount = data.discount if data.discount else Decimal("0.00")
    net_total = _money(subtotal - discount)
    if net_total < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Discount cannot exceed subtotal",
        )

    # Delivery fee: free if subtotal >= FREE_DELIVERY_MIN, otherwise flat fee
    delivery_fee = Decimal("0.00")
    if subtotal < FREE_DELIVERY_MIN:
        delivery_fee = DELIVERY_FEE

    total_amount = _money(net_total + delivery_fee)

    sale = Sale(
        store_id=store_id,
        customer_name=_clean_optional(data.customer_name),
        customer_phone=_clean_optional(data.customer_phone),
        sale_date=data.sale_date,
        subtotal=_money(subtotal),
        discount=discount,
        total_amount=total_amount,
        payment_method=_clean_optional(data.payment_method),
        notes=_clean_optional(data.notes),
        created_by_id=created_by_id,
        delivery_fee=delivery_fee,
        delivery_status="pending",
        expected_delivery_minutes=30,
    )
    session.add(sale)
    await session.flush()

    for item in sale_items:
        item.sale_id = sale.id
        session.add(item)
    await session.flush()

    # Reduce inventory for each item
    for item in sale_items:
        await record_stock_movement(
            session,
            store_id,
            item.product_id,
            InventoryTransactionType.SALE,
            -item.quantity,  # negative for sale
            created_by_id=created_by_id,
            source_type="sale_item",
            source_id=item.id,
            reason=f"Sale #{sale.id}",
            commit=False,
        )

    await session.commit()

    created_sale = await get_sale(session, store_id, sale.id)
    if created_sale is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Sale not found after creation",
        )
    return created_sale


async def return_sale_items(
    session: AsyncSession,
    store_id: int,
    sale: Sale,
    data: SaleReturnCreate,
    created_by_id: int,
) -> Sale:
    """Process a return for specific items in a sale, increasing inventory."""

    existing_items = {item.product_id: item for item in sale.items}

    for return_item in data.items:
        if return_item.product_id not in existing_items:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Product {return_item.product_id} not in original sale",
            )

        # Validate return quantity doesn't exceed original sale quantity
        original = existing_items[return_item.product_id]
        if return_item.quantity > original.quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot return more than sold quantity for product {return_item.product_id}",
            )

        # Increase inventory (positive quantity for return)
        await record_stock_movement(
            session,
            store_id,
            return_item.product_id,
            InventoryTransactionType.RETURN,
            return_item.quantity,
            created_by_id=created_by_id,
            source_type="sale_item",
            source_id=original.id,
            reason=data.reason,
            commit=False,
        )

    await session.commit()

    refreshed = await get_sale(session, store_id, sale.id)
    if refreshed is None:
        raise HTTPException(status_code=500, detail="Sale not found after return")
    return refreshed


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"))


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None
