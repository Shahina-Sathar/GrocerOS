from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventory_transaction import InventoryTransactionType
from app.models.purchase import Purchase, PurchaseItem
from app.repositories.product_repository import get_product
from app.repositories.purchase_repository import get_purchase, get_purchase_by_invoice
from app.repositories.supplier_repository import get_supplier
from app.schemas.purchase import PurchaseCreate
from app.services.stock_service import record_stock_movement


async def create_purchase(
    session: AsyncSession,
    store_id: int,
    data: PurchaseCreate,
    created_by_id: int,
) -> Purchase:
    supplier = await get_supplier(session, store_id, data.supplier_id)
    if supplier is None or not supplier.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Supplier not found for store")

    invoice_number = _clean_optional(data.invoice_number)
    existing_invoice = await get_purchase_by_invoice(session, store_id, invoice_number)
    if existing_invoice is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Purchase invoice already exists")

    product_ids = {item.product_id for item in data.items}
    products = {product_id: await get_product(session, store_id, product_id) for product_id in product_ids}
    missing_product_ids = [product_id for product_id, product in products.items() if product is None]
    if missing_product_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Product not found for store")

    purchase = Purchase(
        store_id=store_id,
        supplier_id=data.supplier_id,
        invoice_number=invoice_number,
        purchase_date=data.purchase_date,
        total_amount=Decimal("0.00"),
        notes=_clean_optional(data.notes),
        created_by_id=created_by_id,
    )
    session.add(purchase)
    await session.flush()

    total_amount = Decimal("0.00")
    purchase_items: list[PurchaseItem] = []
    for item_in in data.items:
        line_total = _money(item_in.quantity * item_in.unit_cost)
        total_amount += line_total
        item = PurchaseItem(
            store_id=store_id,
            purchase_id=purchase.id,
            product_id=item_in.product_id,
            quantity=item_in.quantity,
            unit_cost=item_in.unit_cost,
            line_total=line_total,
            expiry_date=item_in.expiry_date,
            batch_number=_clean_optional(item_in.batch_number) if item_in.batch_number else None,
        )
        session.add(item)
        purchase_items.append(item)

    await session.flush()

    for item in purchase_items:
        await record_stock_movement(
            session,
            store_id,
            item.product_id,
            InventoryTransactionType.PURCHASE,
            item.quantity,
            created_by_id=created_by_id,
            source_type="purchase_item",
            source_id=item.id,
            reason=f"Purchase #{purchase.id}",
            commit=False,
        )

    purchase.total_amount = _money(total_amount)
    await session.commit()

    created_purchase = await get_purchase(session, store_id, purchase.id)
    if created_purchase is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Purchase not found")
    return created_purchase


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"))


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None
