"""WhatsApp ordering flow state machine."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.encryption import decrypt_value
from app.models.product import Product
from app.models.store import Store
from app.models.store_whatsapp_config import StoreWhatsAppConfig
from app.models.whatsapp import WhatsAppConversation, WhatsAppCustomer, WhatsAppCustomerAddress
from app.repositories.product_repository import list_products
from app.repositories.store_whatsapp_config_repository import get_config_by_store_id as get_whatsapp_config
from app.schemas.sale import SaleCreate, SaleItemCreate
from app.schemas.whatsapp import CartItemData, WhatsAppOrderItem, WhatsAppOrderRead
from app.services.sale_service import create_sale
from app.services.whatsapp_api_service import WhatsAppAPIService
from app.services.whatsapp_distance_service import haversine_km, is_within_delivery_radius
from app.services.whatsapp_store_hours import is_store_open

logger = logging.getLogger(__name__)

CONVERSATION_TTL_MINUTES = 15


# ── Public entry point ───────────────────────────────────────────────────────

async def process_message(
    session: AsyncSession,
    store_id: int,
    from_phone: str,
    message_type: str,
    message_body: str,
    latitude: float | None = None,
    longitude: float | None = None,
) -> None:
    """Main entry: routes an incoming WhatsApp message through the state machine."""
    # Load store and WhatsApp config
    from sqlalchemy import select

    result = await session.execute(select(Store).where(Store.id == store_id))
    store = result.scalar_one_or_none()
    if store is None:
        logger.warning("Store %s not found", store_id)
        return

    whatsapp_config = await get_whatsapp_config(session, store_id)
    if not whatsapp_config or not whatsapp_config.is_whatsapp_enabled:
        logger.warning("WhatsApp not configured/enabled for store %s", store_id)
        return

    # Platform-level kill switch
    if not settings.whatsapp_platform_enabled:
        logger.info("WhatsApp platform globally disabled")
        return

    # Decrypt access token and create per-store API service
    access_token = decrypt_value(whatsapp_config.access_token)
    api = WhatsAppAPIService(
        access_token=access_token,
        phone_number_id=whatsapp_config.phone_number_id,
        mock_mode=whatsapp_config.is_mock_mode,
    )

    customer = await _get_or_create_customer(session, store_id, from_phone)
    conversation = await _get_or_create_conversation(session, store_id, customer.id)

    if not is_store_open(store.open_hour, store.close_hour):
        open_label = f"{store.open_hour}:00"
        close_label = f"{store.close_hour}:00" if store.close_hour > 0 else "00:00"
        await api.send_text(
            from_phone,
            f"🙏 We're currently closed. Our hours are {open_label} – {close_label}. We'll be back soon!",
        )
        return

    if message_type == "text":
        body = message_body.strip().lower()
        if body in ("hi", "hello", "hey", "menu", "start"):
            conversation.state = "welcome"
        await _route_text(session, conversation, from_phone, body, api, store, whatsapp_config)
    elif message_type == "interactive":
        await _route_interactive(session, conversation, from_phone, message_body, api, store, whatsapp_config)
    elif message_type == "location" and latitude is not None and longitude is not None:
        await _handle_location(session, conversation, from_phone, latitude, longitude, api, store, whatsapp_config)
    else:
        await api.send_text(from_phone, "❓ I didn't understand that. Type *Menu* to see options.")

    conversation.updated_at = datetime.now(timezone.utc)
    await session.commit()


# ── Routing ───────────────────────────────────────────────────────────────────

async def _route_text(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    body: str,
    api: WhatsAppAPIService,
    store: Store,
    whatsapp_config: StoreWhatsAppConfig,
) -> None:
    """Route a plain text message based on current conversation state."""
    if body in ("hi", "hello", "hey", "menu", "start"):
        await _show_welcome(phone, api, store, whatsapp_config.catalog_id)
        conv.state = "welcome"
    elif conv.state == "address_text":
        await _handle_address_text(session, conv, phone, body, api, store, whatsapp_config)
    elif conv.state in ("welcome", "browse_categories", "browse_products", "cart"):
        await _show_welcome(phone, api, store, whatsapp_config.catalog_id)
        conv.state = "welcome"
    else:
        await _show_welcome(phone, api, store, whatsapp_config.catalog_id)
        conv.state = "welcome"


async def _route_interactive(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    reply_id: str,
    api: WhatsAppAPIService,
    store: Store,
    whatsapp_config: StoreWhatsAppConfig,
) -> None:
    """Route an interactive button/list reply."""
    # Category selection
    if reply_id.startswith("cat_"):
        category_id = int(reply_id.removeprefix("cat_"))
        await _show_products(session, conv, phone, category_id, api)
        conv.state = "browse_products"
        return

    # All products
    if reply_id == "all_products":
        await _show_all_products(session, conv, phone, api)
        conv.state = "browse_products"
        return

    # Product selection — add directly with qty=1 (no quantity prompt)
    if reply_id.startswith("prod_"):
        parts = reply_id.removeprefix("prod_").split("_")
        product_id = int(parts[0])
        await _add_product_directly(session, conv, phone, product_id, api)
        return

    # Cart actions
    if reply_id == "view_cart":
        await _show_cart(session, conv, phone, api)
        conv.state = "cart"
        return
    if reply_id == "checkout":
        await _start_checkout(session, conv, phone, api)
        return
    if reply_id == "clear_cart":
        conv.cart_data = []
        await api.send_text(phone, "🗑️ Cart cleared.")
        await _show_categories(session, conv, phone, api)
        conv.state = "browse_categories"
        return

    # Address / confirmation
    if reply_id == "add_address":
        conv.state = "address_text"
        await api.send_text(phone, "📍 Please type your delivery address:")
        return
    if reply_id.startswith("addr_"):
        addr_id = int(reply_id.removeprefix("addr_"))
        await _select_saved_address(session, conv, phone, addr_id, api, store, whatsapp_config)
        return
    if reply_id == "new_address":
        conv.state = "address_text"
        await api.send_text(phone, "📍 Please type your delivery address (or share your location):")
        return
    if reply_id == "confirm_order":
        await _place_order(session, conv, phone, api, store, whatsapp_config)
        return
    if reply_id == "edit_cart":
        await _show_cart(session, conv, phone, api)
        conv.state = "cart"
        return

    # Navigation
    if reply_id == "browse":
        await _show_categories(session, conv, phone, api)
        conv.state = "browse_categories"
        return
    if reply_id == "adjust_cart":
        await _show_cart_items_for_adjustment(session, conv, phone, api)
        return
    if reply_id.startswith("adjust_item_"):
        item_index = int(reply_id.removeprefix("adjust_item_"))
        await _show_quantity_adjustment(session, conv, phone, item_index, api)
        return
    if reply_id.startswith("qty_plus_"):
        item_index = int(reply_id.removeprefix("qty_plus_"))
        await _adjust_cart_quantity(session, conv, phone, item_index, "plus", api)
        return
    if reply_id.startswith("qty_minus_"):
        item_index = int(reply_id.removeprefix("qty_minus_"))
        await _adjust_cart_quantity(session, conv, phone, item_index, "minus", api)
        return
    if reply_id.startswith("qty_remove_"):
        item_index = int(reply_id.removeprefix("qty_remove_"))
        await _adjust_cart_quantity(session, conv, phone, item_index, "remove", api)
        return
    if reply_id == "back_to_cart":
        await _show_cart(session, conv, phone, api)
        conv.state = "cart"
        return
    if reply_id == "back_welcome":
        await _show_welcome(phone, api, store, whatsapp_config.catalog_id)
        conv.state = "welcome"
        return
    if reply_id == "back_categories":
        await _show_categories(session, conv, phone, api)
        conv.state = "browse_categories"
        return

    # Default
    await _show_welcome(phone, api, store, whatsapp_config.catalog_id)
    conv.state = "welcome"


# ── Welcome ───────────────────────────────────────────────────────────────────

async def _show_welcome(
    phone: str,
    api: WhatsAppAPIService,
    store: Store,
    catalog_id: str | None = None,
) -> None:
    store_name = store.name or "Our Store"
    # Native Meta catalog (native cart): send a "View catalog" message when a
    # catalog is configured, so customers browse the real WhatsApp catalog.
    if catalog_id:
        await api.send_catalog_message(
            to=phone,
            body_text=f"🏪 *Welcome to {store_name}!*\nTap *View catalog* to browse our products.",
            catalog_id=catalog_id,
        )
    await api.send_interactive_buttons(
        to=phone,
        body_text=f"🏪 *Welcome to {store_name}!*\n\nWhat would you like to do?",
        buttons=[
            {"id": "browse", "title": "📋 Browse Catalog"},
            {"id": "view_cart", "title": "🛒 My Cart"},
        ],
    )


# ── Categories / Products ────────────────────────────────────────────────────

async def _show_categories(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    api: WhatsAppAPIService,
) -> None:
    products = await list_products(session, conv.store_id, include_inactive=False)
    categories: dict[str, list[dict[str, Any]]] = {}
    for p in products:
        cat = p.category.name if p.category else "Uncategorized"
        categories.setdefault(cat, []).append(p)

    if not categories:
        await api.send_text(phone, "📭 No products available right now.")
        return

    # Meta limit: max 10 rows total across all sections
    MAX_ROWS = 10
    sections = []
    total_rows = 0
    for cat_name, cat_products in categories.items():
        if total_rows >= MAX_ROWS:
            break
        rows = [
            {
                "id": f"prod_{p.id}_0",
                "title": p.name[:24],
                "description": _format_product_desc(p),
            }
            for p in cat_products[: min(5, MAX_ROWS - total_rows)]
        ]
        if rows:
            sections.append({"title": cat_name[:24], "rows": rows})
            total_rows += len(rows)

    await api.send_interactive_list(
        to=phone,
        body_text="Select a product to add to your cart:",
        button_text="Browse Products",
        sections=sections,
    )


async def _show_products(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    category_id: int,
    api: WhatsAppAPIService,
) -> None:
    all_products = await list_products(session, conv.store_id, include_inactive=False)
    products = [p for p in all_products if p.category_id == category_id]

    if not products:
        await api.send_text(phone, "📭 No products in this category.")
        return

    rows = [
        {
            "id": f"prod_{p.id}_0",
            "title": p.name[:24],
            "description": _format_product_desc(p),
        }
        for p in products[:9]  # Max 9 + 1 back button = 10 (Meta limit)
    ]
    rows.append({"id": "back_categories", "title": "🔙 Back to Categories", "description": ""})

    await api.send_interactive_list(
        to=phone,
        body_text="Select a product:",
        button_text="Select",
        sections=[{"title": "Products", "rows": rows}],
    )


async def _show_all_products(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    api: WhatsAppAPIService,
) -> None:
    all_products = await list_products(session, conv.store_id, include_inactive=False)
    rows = [
        {
            "id": f"prod_{p.id}_0",
            "title": p.name[:24],
            "description": _format_product_desc(p),
        }
        for p in all_products[:9]  # Max 9 + 1 back button = 10 (Meta limit)
    ]
    rows.append({"id": "back_categories", "title": "🔙 Back to Categories", "description": ""})

    await api.send_interactive_list(
        to=phone,
        body_text=f"All Products ({len(all_products)} available):",
        button_text="Select",
        sections=[{"title": "Products", "rows": rows}],
    )


# ── Quantity ──────────────────────────────────────────────────────────────────

async def _show_quantity_prompt(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    product_id: int,
    api: WhatsAppAPIService,
) -> None:
    from app.repositories.product_repository import get_product

    product = await get_product(session, conv.store_id, product_id)
    if not product or not product.is_active:
        await api.send_text(phone, "❌ Product not available.")
        return

    # Save current cart items and store _last_product_id in a dict wrapper
    items = _get_cart_items(conv.cart_data)
    conv.cart_data = {"_last_product_id": product_id, "_items": items}
    unit = product.unit.symbol if product.unit else "unit"

    buttons = [
        {"id": f"qty_{product_id}_1", "title": "1"},
        {"id": f"qty_{product_id}_2", "title": "2"},
        {"id": f"qty_{product_id}_5", "title": "5"},
    ]

    await api.send_interactive_buttons(
        to=phone,
        body_text=f"📦 *{product.name}*\nPrice: Rs {float(product.selling_price):.0f} / {unit}\n\nSelect quantity or type a custom number:",
        buttons=buttons,
    )


async def _handle_quantity_input(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    body: str,
    api: WhatsAppAPIService,
) -> None:
    try:
        qty = Decimal(body.replace(",", "."))
        if qty <= 0:
            raise ValueError
    except (ValueError, ArithmeticError):
        await api.send_text(phone, "❌ Please enter a valid number (e.g., 1, 1.5, 2).")
        return

    product_id = conv.cart_data.get("_last_product_id") if isinstance(conv.cart_data, dict) else None
    if not product_id:
        from app.models.store import Store

        await _show_welcome(phone, api, Store(name="Our Store"))
        conv.state = "welcome"
        return

    await _add_to_cart(session, conv, phone, product_id, qty, api)


# ── Cart ──────────────────────────────────────────────────────────────────────

async def _add_to_cart(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    product_id: int,
    quantity: Decimal,
    api: WhatsAppAPIService,
) -> None:
    from app.repositories.product_repository import get_product

    product = await get_product(session, conv.store_id, product_id)
    if not product or not product.is_active:
        await api.send_text(phone, "❌ Product not available.")
        return

    stock = float(product.inventory.current_stock) if product.inventory else 0
    if quantity > Decimal(str(stock)):
        await api.send_text(phone, f"❌ Only {stock:.1f} available. Please enter a lower quantity.")
        return

    unit = product.unit.symbol if product.unit else "unit"
    line_total = (quantity * product.selling_price).quantize(Decimal("0.01"))

    cart = _get_cart_items(conv.cart_data)

    found = False
    for entry in cart:
        if entry["product_id"] == product_id:
            entry["quantity"] = str(Decimal(str(entry["quantity"])) + quantity)
            entry["line_total"] = str(
                (Decimal(str(entry["quantity"])) * product.selling_price).quantize(Decimal("0.01"))
            )
            found = True
            break

    if not found:
        cart.append({
            "product_id": product_id,
            "name": product.name,
            "quantity": str(quantity),
            "unit_price": str(product.selling_price),
            "line_total": str(line_total),
            "unit_symbol": unit,
        })

    conv.cart_data = cart

    total = sum(Decimal(str(e["line_total"])) for e in cart)

    await api.send_interactive_buttons(
        to=phone,
        body_text=(
            f"✅ Added {quantity} {unit} of {product.name} (Rs {float(line_total):.2f})\n\n"
            f"Cart total: Rs {float(total):.2f} ({len(cart)} item{'s' if len(cart) != 1 else ''})"
        ),
        buttons=[
            {"id": "back_welcome", "title": "📋 Menu"},
            {"id": "view_cart", "title": "🛒 View Cart"},
            {"id": "checkout", "title": "✅ Checkout"},
        ],
    )


async def _add_product_directly(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    product_id: int,
    api: WhatsAppAPIService,
) -> None:
    """Add product directly to cart with qty=1 — no quantity prompt."""
    await _add_to_cart(session, conv, phone, product_id, Decimal("1"), api)


async def _show_cart(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    api: WhatsAppAPIService,
) -> None:
    cart = _get_cart_items(conv.cart_data)
    if not cart:
        await api.send_text(phone, "🛒 Your cart is empty. Browse the catalog to add items!")
        await _show_categories(session, conv, phone, api)
        conv.state = "browse_categories"
        return

    lines = []
    total = Decimal("0.00")
    for i, entry in enumerate(cart, 1):
        qty = Decimal(str(entry["quantity"]))
        line_total = Decimal(str(entry["line_total"]))
        total += line_total
        lines.append(
            f"{i}. *{entry['name']}* × {qty} {entry.get('unit_symbol', 'unit')} = Rs {float(line_total):.2f}"
        )

    msg = "🛒 *Your Cart:*\n\n" + "\n".join(lines) + f"\n\n*Total: Rs {float(total):.2f}* ({len(cart)} item{'s' if len(cart) != 1 else ''})"

    await api.send_interactive_buttons(
        to=phone,
        body_text=msg,
        buttons=[
            {"id": "adjust_cart", "title": "🔧 Adjust"},
            {"id": "checkout", "title": "✅ Checkout"},
            {"id": "clear_cart", "title": "🗑️ Clear"},
        ],
    )


# ── Cart Adjustment ───────────────────────────────────────────────────────────


async def _show_cart_items_for_adjustment(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    api: WhatsAppAPIService,
) -> None:
    """Show interactive list of cart items for quantity adjustment."""
    cart = _get_cart_items(conv.cart_data)
    if not cart:
        await api.send_text(phone, "🛒 Your cart is empty.")
        return

    rows = []
    total = Decimal("0.00")
    for i, entry in enumerate(cart[:9]):  # Max 9 items + 1 back button = 10 rows (Meta limit)
        qty = Decimal(str(entry["quantity"]))
        line_total = Decimal(str(entry["line_total"]))
        total += line_total
        rows.append({
            "id": f"adjust_item_{i}",
            "title": entry["name"][:24],
            "description": f"× {qty} {entry.get('unit_symbol', 'unit')} = Rs {float(line_total):.2f}",
        })

    rows.append({"id": "back_to_cart", "title": "🔙 Back to Cart", "description": ""})

    await api.send_interactive_list(
        to=phone,
        body_text=f"🔧 *Adjust Quantities*\n\nTotal: Rs {float(total):.2f} ({len(cart)} items)\n\nSelect an item to adjust:",
        button_text="Select Item",
        sections=[{"title": "Cart Items", "rows": rows}],
    )


async def _show_quantity_adjustment(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    item_index: int,
    api: WhatsAppAPIService,
) -> None:
    """Show +/-/Remove buttons for a specific cart item."""
    cart = _get_cart_items(conv.cart_data)
    if item_index >= len(cart):
        await api.send_text(phone, "❌ Item not found in cart.")
        return

    entry = cart[item_index]
    qty = Decimal(str(entry["quantity"]))
    unit = entry.get("unit_symbol", "unit")

    await api.send_interactive_buttons(
        to=phone,
        body_text=f"📦 *{entry['name']}*\n\nCurrent quantity: {qty} {unit}\nRs {float(entry['line_total']):.2f}",
        buttons=[
            {"id": f"qty_plus_{item_index}", "title": "+1"},
            {"id": f"qty_minus_{item_index}", "title": "-1"},
            {"id": f"qty_remove_{item_index}", "title": "🗑️ Remove"},
        ],
    )


async def _adjust_cart_quantity(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    item_index: int,
    action: str,
    api: WhatsAppAPIService,
) -> None:
    """Adjust cart item quantity: plus (+1), minus (-1), or remove."""
    from app.repositories.product_repository import get_product

    cart = _get_cart_items(conv.cart_data)
    if item_index >= len(cart):
        await api.send_text(phone, "❌ Item not found in cart.")
        return

    entry = cart[item_index]
    product_id = int(entry["product_id"])
    current_qty = Decimal(str(entry["quantity"]))
    unit = entry.get("unit_symbol", "unit")

    # Get product for stock check
    product = await get_product(session, conv.store_id, product_id)
    if not product or not product.is_active:
        await api.send_text(phone, "❌ Product no longer available.")
        return

    stock = float(product.inventory.current_stock) if product.inventory else 0

    if action == "plus":
        new_qty = current_qty + Decimal("1")
        if new_qty > Decimal(str(stock)):
            await api.send_text(phone, f"❌ Only {stock:.1f} {unit} available. Cannot add more.")
            return
    elif action == "minus":
        new_qty = current_qty - Decimal("1")
        if new_qty <= 0:
            # Remove item if quantity becomes 0 or negative
            cart.pop(item_index)
            conv.cart_data = cart
            await api.send_text(phone, f"🗑️ Removed *{entry['name']}* from cart (quantity reached 0).")
            await _show_cart(session, conv, phone, api)
            return
    elif action == "remove":
        cart.pop(item_index)
        conv.cart_data = cart
        await api.send_text(phone, f"🗑️ Removed *{entry['name']}* from cart.")
        await _show_cart(session, conv, phone, api)
        return
    else:
        return

    # Update cart item
    entry["quantity"] = str(new_qty)
    entry["line_total"] = str(
        (new_qty * Decimal(str(entry["unit_price"]))).quantize(Decimal("0.01"))
    )
    cart[item_index] = entry
    conv.cart_data = cart

    new_total = sum(Decimal(str(e["line_total"])) for e in cart)
    line_total = Decimal(str(entry["line_total"]))

    await api.send_interactive_buttons(
        to=phone,
        body_text=f"✅ Updated! *{entry['name']}* × {new_qty} {unit} = Rs {float(line_total):.2f}"
                  f"\n\nCart total: Rs {float(new_total):.2f} ({len(cart)} items)",
        buttons=[
            {"id": "back_to_cart", "title": "🔙 Back to Cart"},
            {"id": "back_welcome", "title": "📋 Menu"},
            {"id": "checkout", "title": "✅ Checkout"},
        ],
    )


# ── Checkout ──────────────────────────────────────────────────────────────────

async def _start_checkout(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    api: WhatsAppAPIService,
) -> None:
    cart = _get_cart_items(conv.cart_data)
    if not cart:
        await api.send_text(phone, "🛒 Your cart is empty.")
        return

    from sqlalchemy import select

    result = await session.execute(
        select(WhatsAppCustomerAddress)
        .where(WhatsAppCustomerAddress.customer_id == conv.customer_id)
        .order_by(WhatsAppCustomerAddress.is_default.desc())
        .limit(5)
    )
    addresses = list(result.scalars().all())

    if addresses:
        rows = [
            {
                "id": f"addr_{a.id}",
                "title": f"{a.label or 'Address'}: {a.address[:30]}{'...' if len(a.address) > 30 else ''}",
                "description": f"{a.latitude}, {a.longitude}" if a.latitude else "",
            }
            for a in addresses
        ]
        rows.append({"id": "new_address", "title": "➕ New Address", "description": "Enter a different address"})
        await api.send_interactive_list(
            to=phone,
            body_text="📍 *Select delivery address:*",
            button_text="Select",
            sections=[{"title": "Saved Addresses", "rows": rows}],
        )
    else:
        conv.state = "address_text"
        await api.send_text(phone, "📍 Please share your location or type your delivery address:")


async def _handle_location(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    latitude: float,
    longitude: float,
    api: WhatsAppAPIService,
    store: Store,
    whatsapp_config: StoreWhatsAppConfig,
) -> None:
    if not _check_delivery_radius(latitude, longitude, store, whatsapp_config):
        await api.send_text(
            phone,
            f"❌ Sorry, we only deliver within *{float(whatsapp_config.delivery_radius_km):.0f} km* of our store.",
        )
        return

    conv.latitude = Decimal(str(latitude))
    conv.longitude = Decimal(str(longitude))

    if conv.delivery_address:
        await _show_confirmation(session, conv, phone, api, store, whatsapp_config)
        conv.state = "confirm"
        return

    conv.state = "address_text"
    await api.send_text(
        phone,
        "📝 Thanks! Now please type your full delivery address (e.g., Flat/House number, Street, Area):",
    )


async def _handle_address_text(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    address: str,
    api: WhatsAppAPIService,
    store: Store,
    whatsapp_config: StoreWhatsAppConfig,
) -> None:
    if len(address.strip()) < 10:
        await api.send_text(phone, "❌ Please enter a complete address (at least 10 characters).")
        return

    conv.delivery_address = address.strip()

    addr = WhatsAppCustomerAddress(
        customer_id=conv.customer_id,
        label="Home",
        address=address.strip(),
        latitude=conv.latitude,
        longitude=conv.longitude,
        is_default=False,
    )
    session.add(addr)
    await session.flush()

    await _show_confirmation(session, conv, phone, api, store, whatsapp_config)
    conv.state = "confirm"


async def _select_saved_address(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    address_id: int,
    api: WhatsAppAPIService,
    store: Store,
    whatsapp_config: StoreWhatsAppConfig,
) -> None:
    from sqlalchemy import select

    result = await session.execute(
        select(WhatsAppCustomerAddress).where(
            WhatsAppCustomerAddress.id == address_id,
            WhatsAppCustomerAddress.customer_id == conv.customer_id,
        )
    )
    addr = result.scalar_one_or_none()
    if not addr:
        await api.send_text(phone, "❌ Address not found.")
        return

    if addr.latitude and addr.longitude:
        if not _check_delivery_radius(float(addr.latitude), float(addr.longitude), store, whatsapp_config):
            await api.send_text(
                phone,
                f"❌ Sorry, this address is outside our {float(whatsapp_config.delivery_radius_km):.0f} km delivery radius.",
            )
            return
        conv.latitude = addr.latitude
        conv.longitude = addr.longitude
        conv.delivery_distance_km = Decimal(
            str(_calculate_distance(float(addr.latitude), float(addr.longitude), store))
        )
    else:
        conv.delivery_distance_km = None

    conv.delivery_address = addr.address
    conv.selected_address_id = addr.id
    await _show_confirmation(session, conv, phone, api, store, whatsapp_config)
    conv.state = "confirm"


# ── Confirmation ──────────────────────────────────────────────────────────────

async def _show_confirmation(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    api: WhatsAppAPIService,
    store: Store,
    whatsapp_config: StoreWhatsAppConfig,
) -> None:
    cart = _get_cart_items(conv.cart_data)
    total = sum(Decimal(str(e["line_total"])) for e in cart)

    lines = []
    for entry in cart:
        qty = Decimal(str(entry["quantity"]))
        lines.append(
            f"• {entry['name']} × {qty} {entry.get('unit_symbol', 'unit')} = Rs {float(entry['line_total']):.2f}"
        )

    distance_str = ""
    if conv.latitude and conv.longitude:
        dist = _calculate_distance(float(conv.latitude), float(conv.longitude), store)
        distance_str = f"\n📍 Distance: {dist:.1f} km (Free delivery)"

    msg = (
        "📋 *Order Summary:*\n\n"
        + "\n".join(lines)
        + f"\n\n*Total: Rs {float(total):.2f}*"
        + f"\n📍 *Address:* {conv.delivery_address}"
        + distance_str
        + "\n💳 *Payment:* Cash on Delivery"
    )

    await api.send_interactive_buttons(
        to=phone,
        body_text=msg,
        buttons=[
            {"id": "confirm_order", "title": "✅ Place Order"},
            {"id": "edit_cart", "title": "🛒 Edit Cart"},
            {"id": "new_address", "title": "✏️ Change Address"},
        ],
    )


# ── Place Order ────────────────────────────────────────────────────────────────

async def _place_order(
    session: AsyncSession,
    conv: WhatsAppConversation,
    phone: str,
    api: WhatsAppAPIService,
    store: Store,
    whatsapp_config: StoreWhatsAppConfig,
) -> None:
    cart = _get_cart_items(conv.cart_data)
    if not cart:
        await api.send_text(phone, "❌ Cart is empty.")
        return

    total = sum(Decimal(str(e["line_total"])) for e in cart)

    try:
        from app.repositories.product_repository import get_product

        customer_name = conv.customer.name if conv.customer else None

        sale_data = SaleCreate(
            customer_name=customer_name,
            customer_phone=phone,
            sale_date=datetime.now().date(),
            payment_method="cod",
            items=[
                SaleItemCreate(
                    product_id=int(e["product_id"]),
                    quantity=Decimal(str(e["quantity"])),
                    unit_price=Decimal(str(e["unit_price"])),
                )
                for e in cart
            ],
        )

        sale = await create_sale(
            session=session,
            store_id=conv.store_id,
            data=sale_data,
            created_by_id=1,
        )

        sale.order_source = "whatsapp"
        sale.delivery_address = conv.delivery_address
        sale.whatsapp_conversation_id = conv.id
        sale.whatsapp_customer_id = conv.customer_id
        if conv.latitude and conv.longitude:
            sale.delivery_distance_km = Decimal(
                str(round(_calculate_distance(float(conv.latitude), float(conv.longitude), store), 2))
            )
        sale.delivery_status = "pending"

        await session.flush()

        store_name = store.name or "Our Store"
        await api.send_text(
            phone,
            f"🎉 *Order #{sale.id} placed!*\n\n"
            f"Total: Rs {float(total):.2f} (Cash on Delivery)\n"
            f"📍 {conv.delivery_address}\n\n"
            f"We'll deliver soon! Thank you for choosing {store_name} 🙏",
        )

        await _notify_store(
            api, store, sale.id, customer_name or "Customer", phone, cart, total, conv.delivery_address or ""
        )

        conv.state = "placed"
        conv.cart_data = []

    except Exception as e:
        logger.exception("Failed to place WhatsApp order")
        await api.send_text(phone, "❌ Sorry, something went wrong while placing your order. Please try again.")


# ── Store Notification ────────────────────────────────────────────────────────

async def _notify_store(
    api: WhatsAppAPIService,
    store: Store,
    sale_id: int,
    customer_name: str,
    customer_phone: str,
    cart: list[dict[str, Any]],
    total: Decimal,
    address: str,
) -> None:
    """Send order notification to the store owner's WhatsApp number."""
    if not store.notification_phone:
        logger.info("Store notification phone not set. Skipping notification.")
        return

    lines = []
    for e in cart:
        qty = Decimal(str(e["quantity"]))
        lines.append(f"• {e['name']} × {qty} = Rs {float(e['line_total']):.2f}")

    msg = (
        f"🆕 *New WhatsApp Order #{sale_id}*\n\n"
        f"👤 *Customer:* {customer_name}\n"
        f"📞 *Phone:* {customer_phone}\n\n"
        + "\n".join(lines)
        + f"\n\n*Total: Rs {float(total):.2f}*\n"
        + f"📍 {address[:50]}{'...' if len(address) > 50 else ''}\n\n"
        + "Check the app to update status."
    )

    await api.send_text(store.notification_phone, msg)


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _get_or_create_customer(
    session: AsyncSession, store_id: int, phone: str
) -> WhatsAppCustomer:
    from sqlalchemy import select

    result = await session.execute(
        select(WhatsAppCustomer).where(
            WhatsAppCustomer.store_id == store_id,
            WhatsAppCustomer.phone == phone,
        )
    )
    customer = result.scalar_one_or_none()
    if customer is None:
        customer = WhatsAppCustomer(store_id=store_id, phone=phone, name=None)
        session.add(customer)
        await session.flush()
    return customer


async def _get_or_create_conversation(
    session: AsyncSession, store_id: int, customer_id: int
) -> WhatsAppConversation:
    from sqlalchemy import select

    now = datetime.now(timezone.utc)
    result = await session.execute(
        select(WhatsAppConversation)
        .where(
            WhatsAppConversation.store_id == store_id,
            WhatsAppConversation.customer_id == customer_id,
            WhatsAppConversation.state != "placed",
            WhatsAppConversation.expires_at > now,
        )
        .order_by(WhatsAppConversation.created_at.desc())
        .limit(1)
    )
    conv = result.scalar_one_or_none()
    if conv is None:
        conv = WhatsAppConversation(
            store_id=store_id,
            customer_id=customer_id,
            state="welcome",
            cart_data=[],
            expires_at=now + timedelta(minutes=CONVERSATION_TTL_MINUTES),
        )
        session.add(conv)
        await session.flush()
    return conv


def _calculate_distance(lat: float, lon: float, store: Store) -> float:
    if store.latitude is None or store.longitude is None:
        return 0.0
    return haversine_km(lat, lon, float(store.latitude), float(store.longitude))


def _check_delivery_radius(
    customer_lat: float,
    customer_lon: float,
    store: Store,
    whatsapp_config: StoreWhatsAppConfig,
) -> bool:
    if store.latitude is None or store.longitude is None:
        return False
    return is_within_delivery_radius(
        customer_lat=customer_lat,
        customer_lon=customer_lon,
        store_lat=float(store.latitude),
        store_lon=float(store.longitude),
        radius_km=float(whatsapp_config.delivery_radius_km),
    )


def _get_cart_items(cart_data: Any) -> list[dict[str, Any]]:
    """Safely extract cart items from cart_data, handling both list and dict formats."""
    if isinstance(cart_data, dict):
        return list(cart_data.get("_items", []))
    if isinstance(cart_data, list):
        return list(cart_data)
    return []


def _format_product_desc(product: Product) -> str:
    """Format product description with price, unit, and stock availability."""
    unit_sym = product.unit.symbol if product.unit else "unit"
    price = float(product.selling_price)
    stock = float(product.inventory.current_stock) if product.inventory else 0
    if product.product_type.value == "loose":
        return f"Rs {price:.0f} / {unit_sym} | Stock: {stock:.1f}"
    return f"Rs {price:.0f} / {unit_sym} | Stock: {stock:.0f}"
