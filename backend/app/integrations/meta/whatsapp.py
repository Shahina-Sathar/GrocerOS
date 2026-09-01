"""Meta WhatsApp order processing.

Handles native cart order webhooks from Meta. Validates the order against
Supabase (products, stock, prices), creates the sale transactionally, and
sends a confirmation back to the customer.

Prices are ALWAYS taken from Supabase, never from the webhook payload.
"""

from __future__ import annotations

import logging
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.encryption import decrypt_value
from app.integrations.meta.schemas import MetaOrderMessage, OrderItemInput
from app.models.inventory_transaction import InventoryTransactionType
from app.models.product import Product
from app.models.sale import Sale, SaleItem
from app.models.store import Store
from app.models.store_whatsapp_config import StoreWhatsAppConfig
from app.models.whatsapp import WhatsAppCustomer
from app.services.stock_service import record_stock_movement
from app.services.whatsapp_api_service import WhatsAppAPIService

logger = logging.getLogger(__name__)


async def process_meta_order(
    session: AsyncSession,
    store_id: int,
    payload: dict,
) -> dict:
    """Process a native WhatsApp cart order webhook.

    Returns a dict describing the outcome. Never raises for expected
    validation failures — logs them and returns an error dict instead.
    """
    try:
        message = MetaOrderMessage.model_validate(payload)
    except Exception as e:
        logger.error("Invalid Meta order message for store %s: %s", store_id, e)
        return {"success": False, "error": "Invalid order message"}

    order = message.order
    if order is None:
        return {"success": False, "error": "No order data"}

    # Verify catalog_id matches store config.
    config_result = await session.execute(
        select(StoreWhatsAppConfig).where(StoreWhatsAppConfig.store_id == store_id)
    )
    config = config_result.scalar_one_or_none()
    if config is None or config.catalog_id != order.catalog_id:
        logger.warning(
            "Catalog ID mismatch for store %s: got %s expected %s",
            store_id, order.catalog_id, config.catalog_id if config else None,
        )
        return {"success": False, "error": "Catalog ID mismatch"}

    # Idempotency: check if this order message was already processed.
    existing = await _find_sale_by_reference(session, store_id, message.id)
    if existing is not None:
        logger.info("Order %s already processed (sale %s), skipping", message.id, existing.id)
        return {"success": True, "sale_id": existing.id, "duplicate": True}

    customer_phone = message.from_
    customer_name = None
    # Look up customer name if it already exists in GrocerOS.
    customer_result = await session.execute(
        select(WhatsAppCustomer).where(
            WhatsAppCustomer.store_id == store_id,
            WhatsAppCustomer.phone == customer_phone,
        )
    )
    customer = customer_result.scalar_one_or_none()
    if customer is not None and customer.name:
        customer_name = customer.name

    store_result = await session.execute(select(Store).where(Store.id == store_id))
    store = store_result.scalar_one_or_none()
    if store is None:
        return {"success": False, "error": "Store not found"}

    # Validate and build order items from Supabase data (authoritative prices/stock).
    try:
        sale = await _create_sale_from_items(
            session=session,
            store_id=store_id,
            customer_phone=customer_phone,
            customer_name=customer_name,
            items=order.product_items,
            order_reference=message.id,
            notes=order.text,
        )
    except ValueError as e:
        logger.warning("Meta order rejected for store %s: %s", store_id, e)
        return {"success": False, "error": str(e)}

    # Send confirmation to the customer.
    await _send_confirmation(session, config, store, customer_phone, sale, order.product_items)

    return {"success": True, "sale_id": sale.id}


async def _find_sale_by_reference(session: AsyncSession, store_id: int, reference: str) -> Sale | None:
    result = await session.execute(
        select(Sale).where(
            Sale.store_id == store_id,
            Sale.meta_order_reference == reference,
        )
    )
    return result.scalar_one_or_none()


async def _create_sale_from_items(
    session: AsyncSession,
    store_id: int,
    customer_phone: str,
    customer_name: str | None,
    items,
    order_reference: str,
    notes: str | None,
) -> Sale:
    """Create a sale from validated Meta order items. Raises ValueError on failure."""
    # Look up all products by their retailer id (whatsapp_retailer_id).
    retailer_ids = [item.product_retailer_id for item in items]
    products_result = await session.execute(
        select(Product)
        .options(selectinload(Product.inventory))
        .where(
            Product.store_id == store_id,
            Product.whatsapp_retailer_id.in_(retailer_ids),
        )
    )
    products = {p.whatsapp_retailer_id: p for p in products_result.scalars().all()}

    order_items: list[OrderItemInput] = []
    subtotal = Decimal("0.00")

    for item in items:
        product = products.get(item.product_retailer_id)
        if product is None:
            raise ValueError(f"Product not found: {item.product_retailer_id}")
        if not product.is_active:
            raise ValueError(f"Product is inactive: {product.name}")

        qty = Decimal(str(item.quantity))
        if qty <= 0:
            raise ValueError(f"Invalid quantity for {product.name}")

        # Authoritative stock check (never trust Meta).
        if product.inventory is None or product.inventory.current_stock < qty:
            raise ValueError(
                f"Insufficient stock for '{product.name}': "
                f"available {product.inventory.current_stock if product.inventory else 0}, requested {qty}"
            )

        # Authoritative price from Supabase (never trust webhook item_price).
        unit_price = product.selling_price
        line_total = (qty * unit_price).quantize(Decimal("0.01"))
        subtotal += line_total

        order_items.append(
            OrderItemInput(
                product_id=product.id,
                quantity=qty,
                unit_price=unit_price,
                line_total=line_total,
            )
        )

    sale = Sale(
        store_id=store_id,
        customer_name=customer_name,
        customer_phone=customer_phone,
        sale_date=datetime.now().date(),
        subtotal=subtotal,
        discount=Decimal("0.00"),
        total_amount=subtotal,
        payment_method="cod",
        notes=notes,
        delivery_status="pending",
        delivery_fee=Decimal("0.00"),
        expected_delivery_minutes=30,
        order_source="whatsapp_native",
        meta_order_reference=order_reference,
    )
    session.add(sale)
    await session.flush()

    sale_items: list[SaleItem] = []
    for item in order_items:
        sale_item = SaleItem(
            store_id=store_id,
            sale_id=sale.id,
            product_id=item.product_id,
            quantity=item.quantity,
            unit_price=item.unit_price,
            line_total=item.line_total,
        )
        session.add(sale_item)
        sale_items.append(sale_item)
    await session.flush()

    # Reduce inventory transactionally.
    for item in order_items:
        await record_stock_movement(
            session,
            store_id,
            item.product_id,
            InventoryTransactionType.SALE,
            -item.quantity,
            source_type="sale_item",
            source_id=item.product_id,
            reason=f"Meta WhatsApp order #{sale.id}",
            commit=False,
        )

    await session.commit()
    await session.refresh(sale)
    logger.info("Created sale %s from Meta order %s (total Rs %s)", sale.id, order_reference, subtotal)
    return sale


async def _send_confirmation(
    session: AsyncSession,
    config: StoreWhatsAppConfig,
    store: Store,
    customer_phone: str,
    sale: Sale,
    product_items,
) -> None:
    """Send an order confirmation back to the customer via WhatsApp."""
    try:
        access_token = decrypt_value(config.access_token)
    except Exception:
        logger.warning("Could not decrypt access token to send confirmation for sale %s", sale.id)
        return

    api = WhatsAppAPIService(
        access_token=access_token,
        phone_number_id=config.phone_number_id,
        mock_mode=config.is_mock_mode,
    )

    store_name = store.name or "Our Store"
    try:
        await api.send_text(
            customer_phone,
            f"🎉 *Order #{sale.id} received!*\n\n"
            f"Total: Rs {float(sale.total_amount):.2f} (Cash on Delivery)\n"
            f"Items: {len(product_items)}\n\n"
            f"We'll prepare your order shortly. Thank you for choosing {store_name} 🙏",
        )
    except Exception:
        logger.exception("Failed to send order confirmation for sale %s", sale.id)
