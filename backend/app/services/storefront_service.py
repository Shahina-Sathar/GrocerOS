"""Storefront service: public catalog, server-side cart, guest checkout with manual UPI.

All prices and stock are authoritative from GrocerOS — never trusted from the
client. Checkout decrements inventory using the existing (row-locked) stock
movement service, so concurrent orders cannot oversell.
"""

from __future__ import annotations

import logging
import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from urllib.parse import quote

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.cart import Cart, CartItem
from app.models.category import Category
from app.models.inventory_transaction import InventoryTransactionType
from app.models.product import Product
from app.models.sale import Sale, SaleItem
from app.models.store import Store
from app.models.store_whatsapp_config import StoreWhatsAppConfig
from app.services import order_status_service
from app.utils.order_reference import new_reference
from app.utils.upi import vpa_problem

logger = logging.getLogger(__name__)

CART_TTL_HOURS = 24 * 7  # abandoned carts are considered stale after a week
WEB_ORDER_SOURCE = "web"
UPI_PAYMENT_METHOD = "upi"
# Paying at the door. The shopper owes nothing online, so a COD order is never
# chased for a UPI reference and its stock hold is never swept (see
# release_expired_unpaid_orders) — it is a real order waiting to be delivered.
COD_PAYMENT_METHOD = "cod"
PAYMENT_STATUS_PENDING = "pending"
PAYMENT_STATUS_CLAIMED = "claimed"
PAYMENT_STATUS_PAID = "paid"
PAYMENT_STATUS_FAILED = "failed"
PAYMENT_STATUS_REFUNDED = "refunded"
# Checkout holds stock so two shoppers cannot buy the last item. If nobody ever
# pays, the hold is returned after this long rather than leaking the stock.
UNPAID_ORDER_TTL_MINUTES = 120


# ── Store resolution ──────────────────────────────────────────────────────────


async def get_store_by_slug(session: AsyncSession, slug: str) -> Store | None:
    result = await session.execute(
        select(Store).where(Store.slug == slug, Store.is_active.is_(True))
    )
    return result.scalar_one_or_none()


async def require_store(session: AsyncSession, slug: str) -> Store:
    store = await get_store_by_slug(session, slug)
    if store is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")
    return store


# ── Catalog ───────────────────────────────────────────────────────────────────


async def get_storefront(session: AsyncSession, store: Store) -> dict:
    result = await session.execute(
        select(StoreWhatsAppConfig).where(StoreWhatsAppConfig.store_id == store.id)
    )
    config = result.scalar_one_or_none()
    return {
        "slug": store.slug,
        "name": store.name,
        "logo_url": store.logo_url,
        "tagline": store.tagline,
        "open_hour": store.open_hour,
        "close_hour": store.close_hour,
        "timezone": settings.store_timezone,
        "delivery_radius_km": config.delivery_radius_km if config else None,
        "storefront_url": store.storefront_url,
        "upi_name": store.upi_name,
        "phone": store.phone,
        "address": store.address,
        "latitude": store.latitude,
        "longitude": store.longitude,
    }


async def list_categories(session: AsyncSession, store_id: int) -> list[Category]:
    result = await session.execute(
        select(Category).where(Category.store_id == store_id).order_by(Category.name)
    )
    return list(result.scalars().all())


async def list_products(
    session: AsyncSession,
    store_id: int,
    category_id: int | None = None,
    search: str | None = None,
    variant_group: str | None = None,
) -> list[Product]:
    query = (
        select(Product)
        .options(
            selectinload(Product.inventory),
            selectinload(Product.category),
            selectinload(Product.unit),
        )
        .where(Product.store_id == store_id, Product.is_active.is_(True))
    )
    if category_id is not None:
        query = query.where(Product.category_id == category_id)
    if search:
        query = query.where(Product.name.ilike(f"%{search.strip()}%"))
    if variant_group:
        # Used by the product page to fetch the other sizes of what it shows.
        query = query.where(Product.variant_group == variant_group)
    result = await session.execute(query.order_by(Product.name))
    return list(result.scalars().all())


async def get_product_for_store(
    session: AsyncSession, store_id: int, product_id: int
) -> Product | None:
    result = await session.execute(
        select(Product)
        .options(
            selectinload(Product.inventory),
            selectinload(Product.category),
            selectinload(Product.unit),
        )
        .where(
            Product.store_id == store_id,
            Product.id == product_id,
            Product.is_active.is_(True),
        )
    )
    return result.scalar_one_or_none()


def _stock(product: Product) -> Decimal:
    return product.inventory.current_stock if product.inventory else Decimal(0)


def _effective_price(product: Product) -> Decimal:
    if product.is_clearance and product.clearance_price is not None:
        return product.clearance_price
    return product.selling_price


def to_product_dict(product: Product) -> dict:
    return {
        "id": product.id,
        "name": product.name,
        "category_id": product.category_id,
        "category_name": product.category.name if product.category else "Grocery",
        "unit_name": product.unit.name if product.unit else "",
        "unit_symbol": product.unit.symbol if product.unit else "",
        "allows_decimal": bool(product.unit and product.unit.allows_decimal),
        "selling_price": product.selling_price,
        "image_url": product.image_url or product.clearance_image_url,
        "current_stock": _stock(product),
        "is_clearance": product.is_clearance,
        "clearance_price": product.clearance_price,
        "clearance_discount_percent": product.clearance_discount_percent,
        "clearance_description": product.clearance_description,
        # Only a fully-filled pair groups. A product with a group but no size
        # label would render as a nameless button, so it stays standalone.
        "variant_group": product.variant_group if product.variant_label else None,
        "variant_label": product.variant_label if product.variant_group else None,
    }


# ── Cart ──────────────────────────────────────────────────────────────────────


def _normalize_phone(phone: str) -> str:
    return phone.strip().lstrip("+").replace(" ", "")


def _refresh_expiry(cart: Cart) -> None:
    cart.expires_at = datetime.now(UTC) + timedelta(hours=CART_TTL_HOURS)


def _cart_base_query(token: str, store_id: int):
    now = datetime.now(UTC)
    return (
        select(Cart)
        .options(
            selectinload(Cart.items)
            .selectinload(CartItem.product)
            .selectinload(Product.inventory),
            selectinload(Cart.items).selectinload(CartItem.product).selectinload(Product.unit),
        )
        .where(
            Cart.store_id == store_id,
            Cart.token == token,
            Cart.status == "active",
            or_(Cart.expires_at.is_(None), Cart.expires_at > now),
        )
    )


async def get_cart_by_token(session: AsyncSession, store_id: int, token: str) -> Cart | None:
    result = await session.execute(_cart_base_query(token, store_id))
    return result.scalar_one_or_none()


async def get_or_create_cart(session: AsyncSession, store_id: int, phone: str) -> Cart:
    phone = _normalize_phone(phone)
    result = await session.execute(
        select(Cart).where(
            Cart.store_id == store_id,
            Cart.phone == phone,
            Cart.status == "active",
        )
    )
    cart = result.scalars().first()
    if cart is None:
        cart = Cart(
            store_id=store_id,
            phone=phone,
            token=secrets.token_urlsafe(32),
            status="active",
            expires_at=datetime.now(UTC) + timedelta(hours=CART_TTL_HOURS),
        )
        session.add(cart)
        await session.flush()
    else:
        _refresh_expiry(cart)
        await session.flush()
    return cart


async def reload_cart(session: AsyncSession, cart_id: int) -> Cart:
    result = await session.execute(
        select(Cart)
        .options(
            selectinload(Cart.items)
            .selectinload(CartItem.product)
            .selectinload(Product.inventory),
            selectinload(Cart.items).selectinload(CartItem.product).selectinload(Product.unit),
        )
        .where(Cart.id == cart_id)
        # The session uses expire_on_commit=False, so force the identity-mapped
        # cart's collections to be refreshed from the DB after a mutation.
        .execution_options(populate_existing=True)
    )
    cart = result.scalar_one()
    return cart


async def add_cart_item(
    session: AsyncSession,
    store_id: int,
    cart: Cart,
    product_id: int,
    quantity: Decimal,
) -> None:
    product = await get_product_for_store(session, store_id, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    stock = _stock(product)
    if stock <= 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"'{product.name}' is out of stock")

    existing = next((item for item in cart.items if item.product_id == product_id), None)
    requested = existing.quantity + quantity if existing is not None else quantity
    if stock < requested:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only {stock} of '{product.name}' available",
        )

    if existing is not None:
        existing.quantity = requested
    else:
        session.add(CartItem(cart_id=cart.id, product_id=product_id, quantity=quantity))
    _refresh_expiry(cart)
    await session.flush()


async def update_cart_item(
    session: AsyncSession,
    store_id: int,
    cart: Cart,
    item_id: int,
    quantity: Decimal,
) -> None:
    item = next((i for i in cart.items if i.id == item_id), None)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    product = item.product
    if product is None or not product.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Product is not available")
    stock = _stock(product)
    if stock < quantity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only {stock} of '{product.name}' available",
        )
    item.quantity = quantity
    _refresh_expiry(cart)
    await session.flush()


async def remove_cart_item(session: AsyncSession, cart: Cart, item_id: int) -> None:
    item = next((i for i in cart.items if i.id == item_id), None)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    await session.delete(item)
    await session.flush()


async def cart_to_read(session: AsyncSession, cart: Cart) -> dict:
    cart = await reload_cart(session, cart.id)
    items: list[dict] = []
    subtotal = Decimal("0.00")
    for item in cart.items:
        product = item.product
        if product is None:
            continue
        unit_price = _effective_price(product)
        line_total = (item.quantity * unit_price).quantize(Decimal("0.01"))
        subtotal += line_total
        items.append(
            {
                "id": item.id,
                "product_id": product.id,
                "name": product.name,
                "image_url": product.image_url or product.clearance_image_url,
                "unit_symbol": product.unit.symbol if product.unit else "",
                "unit_price": unit_price,
                "quantity": item.quantity,
                "line_total": line_total,
                "current_stock": _stock(product),
            }
        )
    return {
        "cart_id": cart.id,
        "cart_token": cart.token,
        "status": cart.status,
        "items": items,
        "totals": {"subtotal": subtotal.quantize(Decimal("0.01")), "item_count": len(items)},
    }


# ── Checkout & orders ─────────────────────────────────────────────────────────


def build_upi_intent(store: Store, amount: Decimal, order_id: int | str) -> str:
    """Build a standard UPI deep link (no PSP) for the customer's UPI app.

    The payee `pa` keeps the RAW "@" (never percent-encode it to %40): some UPI
    apps mis-parse an encoded pa (e.g. abc%40upi -> "abc 40upi") and fail the
    transaction with "receiver's UPI ID or VPA is not available". Raw "@" is
    what every UPI QR and manual entry uses. `pn` and `tn` stay encoded.

    `mc` (5411 = grocery/supermarket) and `mode=01` mirror the store's own
    merchant QR payload; `tr` is the unique order reference.

    `order_id` is the customer-facing reference, not the sale's primary key:
    both `tn` and `tr` show up in the payer's own UPI app, so passing the key
    would put the shop's order count in front of every customer who pays.
    """
    payee = (store.upi_id or "").strip()
    if not payee:
        return ""
    # Defence in depth: the API rejects these when an admin saves, but rows
    # predating that check — or written by hand — would corrupt the link here.
    problem = vpa_problem(payee)
    if problem is not None:
        logger.warning(
            "Store %s has an unusable UPI ID (%s); no payment link generated",
            store.id,
            problem,
        )
        return ""
    name = quote((store.upi_name or store.name or "Store").encode("utf-8"), safe="")
    amt = f"{float(amount):.2f}"
    note = quote(f"Order #{order_id}".encode(), safe="")
    intent = (
        f"upi://pay?pa={payee}&pn={name}&am={amt}&cu=INR&tn={note}"
        f"&tr=Order{order_id}&mc=5411&mode=01"
    )
    logger.info("Generated UPI intent for order %s: %s", order_id, intent)
    return intent


def sale_to_order_payload(store: Store, sale: Sale) -> dict:
    # A pay-on-delivery order owes nothing online, so it carries no UPI payload
    # at all. Withholding it here means the storefront cannot show a QR for an
    # order the shopper was told to settle at the door.
    is_cod = sale.payment_method == COD_PAYMENT_METHOD
    reference = sale.public_reference or str(sale.id)
    return {
        # The customer-facing code, not `sale.id` - see
        # app/utils/order_reference.py for why the key never leaves the admin.
        "reference": reference,
        "total_amount": sale.total_amount,
        "payment_status": sale.payment_status,
        "payment_method": sale.payment_method,
        "upi_intent": (
            "" if is_cod else build_upi_intent(store, sale.total_amount, reference)
        ),
        "upi_id": "" if is_cod else (store.upi_id or ""),
        "upi_name": store.upi_name,
        "payment_utr": sale.payment_utr,
        "note": f"Order #{reference}",
        "created_at": sale.created_at,
        # Where the order has got to. This is the whole reason the storefront
        # can show progress: the payload used to stop at payment, so the page
        # said "we're preparing your order" from checkout until the groceries
        # were at the door, however far along the shop actually was.
        "delivery_status": sale.delivery_status,
        "delivery_status_label": order_status_service.label(sale.delivery_status),
        "timeline": order_status_service.timeline(sale),
    }


async def allocate_reference(session: AsyncSession, attempts: int = 6) -> str:
    """A customer-facing code that is not already taken.

    The column's unique index is the real guarantee, but an IntegrityError
    here would surface as a failed checkout on an order the shopper has
    already paid attention to. One indexed lookup is cheaper than that, and a
    second collision in 730 million is not worth a third.
    """
    for _ in range(attempts):
        reference = new_reference()
        taken = (
            await session.execute(
                select(Sale.id).where(Sale.public_reference == reference).limit(1)
            )
        ).scalar_one_or_none()
        if taken is None:
            return reference
    # Astronomically unlikely, so treat it as a sign something is wrong with
    # the generator rather than papering over it with a longer code.
    raise RuntimeError("could not allocate a unique order reference")


def order_key_matches(sale: Sale, key: str) -> bool:
    """Whether `key` from a URL identifies this order.

    The cart token already identifies the order on its own; this is the
    cross-check that the path segment agrees with it. So accepting the old
    numeric sale id here leaks nothing - a caller still needs the token - and
    it keeps working every tracking link that was sent to a customer before
    references existed.

    What changed is only what we *emit*: the payload now carries the reference
    and never the id.
    """
    key = (key or "").strip()
    if not key:
        return False
    if sale.public_reference and key.upper() == sale.public_reference:
        return True
    return key == str(sale.id)


async def get_sale_by_cart_token(
    session: AsyncSession, store_id: int, token: str
) -> Sale | None:
    if not token:
        return None
    result = await session.execute(
        select(Sale).where(
            Sale.store_id == store_id,
            Sale.order_source == WEB_ORDER_SOURCE,
            Sale.payment_reference == token,
        )
    )
    return result.scalar_one_or_none()


async def checkout(
    session: AsyncSession,
    store: Store,
    cart_token: str,
    data,
) -> dict:
    """Convert a server-side cart into a web order + UPI intent.

    Idempotent per cart: if the cart was already converted (e.g. a retry after
    the first request succeeded), the existing order is returned.
    """
    cart = await get_cart_by_token(session, store.id, cart_token)
    if cart is None:
        existing = await get_sale_by_cart_token(session, store.id, cart_token)
        if existing is not None:
            return sale_to_order_payload(store, existing)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart not found or already processed")

    if not cart.items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cart is empty")

    # Validate items and compute authoritative totals (never trust the client).
    subtotal = Decimal("0.00")
    sale_items: list[SaleItem] = []
    for item in cart.items:
        product = item.product
        if product is None or not product.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A product in your cart is no longer available",
            )
        stock = _stock(product)
        if stock < item.quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Only {stock} of '{product.name}' available",
            )
        unit_price = _effective_price(product)
        line_total = (item.quantity * unit_price).quantize(Decimal("0.01"))
        subtotal += line_total
        sale_items.append(
            SaleItem(
                store_id=store.id,
                product_id=product.id,
                quantity=item.quantity,
                unit_price=unit_price,
                line_total=line_total,
            )
        )

    phone = _normalize_phone(data.phone or cart.phone)
    # Only an explicit "cod" buys the pay-at-the-door path; anything else is a
    # UPI order. Defaulting this way means a malformed request can never create
    # an order the shop thinks is already settled.
    payment_method = (
        COD_PAYMENT_METHOD
        if getattr(data, "payment_method", None) == COD_PAYMENT_METHOD
        else UPI_PAYMENT_METHOD
    )
    sale = Sale(
        store_id=store.id,
        customer_name=data.name,
        customer_phone=phone,
        sale_date=datetime.now(UTC).date(),
        subtotal=subtotal,
        discount=Decimal("0.00"),
        total_amount=subtotal,
        payment_method=payment_method,
        payment_status=PAYMENT_STATUS_PENDING,
        notes=data.notes,
        delivery_status="pending",
        delivery_fee=Decimal("0.00"),
        expected_delivery_minutes=30,
        order_source=WEB_ORDER_SOURCE,
        delivery_address=data.delivery_address,
        # Guards the customer's order lookup without a login.
        payment_reference=cart.token,
        # What the customer is shown instead of this row's id.
        public_reference=await allocate_reference(session),
    )
    session.add(sale)
    await session.flush()

    for si in sale_items:
        si.sale_id = sale.id
        session.add(si)
    await session.flush()

    # Decrement inventory transactionally (row-locked inside the stock service).
    for si in sale_items:
        await record_stock_movement_for_sale(session, store.id, si, sale.id)

    cart.status = "converted"
    await session.flush()
    await session.commit()
    await session.refresh(sale)

    # Best-effort: the shopkeeper has no other way of knowing an order arrived.
    from app.services.order_notification_service import (
        notify_customer_at_checkout,
        notify_new_web_order,
    )

    await notify_new_web_order(session, store, sale)
    # And the customer, who otherwise has only whatever this browser remembers
    # as a way back to their order.
    await notify_customer_at_checkout(session, store, sale)
    # The notifier writes the alert's outcome onto the sale, and the order was
    # already committed above — so without this the record of whether the shop
    # was ever told is set on the object and then discarded. Best-effort like
    # the alert itself: a messaging problem must not fail a paid-for checkout.
    try:
        await session.commit()
    except Exception:
        logger.exception("Could not save the alert outcome for sale %s", sale.id)

    return sale_to_order_payload(store, sale)


async def record_stock_movement_for_sale(
    session: AsyncSession,
    store_id: int,
    sale_item: SaleItem,
    sale_id: int,
) -> None:
    from app.services.stock_service import record_stock_movement

    await record_stock_movement(
        session,
        store_id,
        sale_item.product_id,
        InventoryTransactionType.SALE,
        -sale_item.quantity,
        source_type="sale_item",
        source_id=sale_item.id,
        reason=f"Web order #{sale_id}",
        commit=False,
    )


# ── Payment claim ─────────────────────────────────────────────────────────────


async def claim_payment(
    session: AsyncSession,
    store: Store,
    sale: Sale,
    reference: str,
) -> dict:
    """Record that the shopper says they have paid, with their UPI reference.

    This never marks the order paid — only the shopkeeper does that, after
    seeing the money. All this buys us is that the shop is told to go and look,
    and has a reference to match the payment against.

    Idempotent: claiming again just replaces the reference, and a claim on an
    already-paid order is ignored rather than dragging it backwards.
    """
    if sale.payment_method == COD_PAYMENT_METHOD:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This order is being paid on delivery — there is nothing to confirm here.",
        )

    if sale.payment_status in (PAYMENT_STATUS_PAID, "refunded"):
        return sale_to_order_payload(store, sale)

    sale.payment_utr = reference.strip()
    sale.payment_claimed_at = datetime.now(UTC)
    if sale.payment_status == PAYMENT_STATUS_PENDING:
        sale.payment_status = PAYMENT_STATUS_CLAIMED
    await session.commit()
    await session.refresh(sale)

    from app.services.order_notification_service import notify_payment_claimed

    await notify_payment_claimed(session, store, sale)

    return sale_to_order_payload(store, sale)


# ── Stock release for orders that were never paid ─────────────────────────────


async def release_stock_for_sale(session: AsyncSession, sale: Sale) -> bool:
    """Return the stock a web order is holding. Safe to call more than once.

    Checkout decrements stock so concurrent shoppers cannot oversell the last
    item. That decrement is a *hold*: if the order is abandoned or marked
    failed, this puts the stock back, which is what stops unpaid orders quietly
    eating inventory.
    """
    if sale.stock_released_at is not None or sale.order_source != WEB_ORDER_SOURCE:
        return False

    from app.services.stock_service import record_stock_movement

    result = await session.execute(select(SaleItem).where(SaleItem.sale_id == sale.id))
    for si in result.scalars():
        await record_stock_movement(
            session,
            sale.store_id,
            si.product_id,
            InventoryTransactionType.RETURN,
            si.quantity,
            source_type="sale_item",
            source_id=si.id,
            reason=f"Unpaid web order #{sale.id} released",
            commit=False,
        )
    sale.stock_released_at = datetime.now(UTC)
    logger.info("Released held stock for unpaid web order %s", sale.id)
    return True


async def apply_payment_status(
    session: AsyncSession,
    sale: Sale,
    payment_status: str,
) -> Sale:
    """Set a sale's payment status *and* everything that must follow from it.

    The side effects are the whole point. Marking an order paid has to stamp
    `paid_at`; marking it failed or refunded has to give back the stock that
    checkout is holding, or the inventory is stranded. Those two rules used to
    live inside the admin endpoint, which meant any second writer — a payment
    gateway webhook, say — would set the status and silently skip them.

    Everything that changes a payment status goes through here instead.

    Does not commit: the caller owns the transaction, because a webhook has
    other rows to write in the same one.
    """
    sale.payment_status = payment_status

    if payment_status == PAYMENT_STATUS_PAID:
        # Keep the first timestamp: a duplicate webhook must not move it.
        if sale.paid_at is None:
            sale.paid_at = datetime.now(UTC)
    elif payment_status in (PAYMENT_STATUS_FAILED, PAYMENT_STATUS_REFUNDED):
        # Safe to call more than once — it no-ops once stock_released_at is set.
        await release_stock_for_sale(session, sale)

    return sale


async def release_expired_unpaid_orders(session: AsyncSession, store_id: int) -> int:
    """Return stock held by web orders nobody ever paid for.

    There is no scheduler in this deployment, so this is swept lazily whenever
    the shopkeeper lists web orders. Orders the shopper has claimed to have paid
    are left alone — the shopkeeper still has to look at those.

    Only UPI orders are swept. A pay-on-delivery order is also `pending`, but it
    is pending *delivery*, not payment: releasing its stock would let the shop
    sell goods it has already promised to somebody who is waiting at home.
    """
    cutoff = datetime.now(UTC) - timedelta(minutes=UNPAID_ORDER_TTL_MINUTES)
    result = await session.execute(
        select(Sale).where(
            Sale.store_id == store_id,
            Sale.order_source == WEB_ORDER_SOURCE,
            Sale.payment_method == UPI_PAYMENT_METHOD,
            Sale.payment_status == PAYMENT_STATUS_PENDING,
            Sale.stock_released_at.is_(None),
            Sale.created_at < cutoff,
        )
    )
    released = 0
    for sale in result.scalars():
        if await release_stock_for_sale(session, sale):
            released += 1
    if released:
        await session.commit()
    return released