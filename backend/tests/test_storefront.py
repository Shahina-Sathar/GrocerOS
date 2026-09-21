"""Unit tests for the public storefront (catalog, cart, checkout, UPI intent).

These tests use mocks and do NOT touch the database or make real API calls.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException

from app.services import storefront_service
from app.services.storefront_service import build_upi_intent

# ── UPI intent ────────────────────────────────────────────────────────────────


def _store(**overrides) -> MagicMock:
    store = MagicMock()
    store.id = 4
    store.name = "Demo Store"
    store.slug = "demo"
    store.upi_id = "demo@upi"
    store.upi_name = "Demo Store"
    for key, value in overrides.items():
        setattr(store, key, value)
    return store


def test_build_upi_intent():
    # The payee `pa` keeps the RAW "@": some UPI apps mis-parse %40 (abc%40upi
    # becomes "abc 40upi") and fail the transaction with "VPA is not available".
    # Raw "@" is what every UPI QR and manual entry uses. `mc`/`mode` mirror the
    # store's own merchant QR payload (mc 5411 = grocery/supermarket).
    store = _store(upi_id="greenland@upi", upi_name="Greenland Supermarket")
    intent = build_upi_intent(store, Decimal("150.50"), 42)
    assert intent == (
        "upi://pay?pa=greenland@upi&pn=Greenland%20Supermarket&am=150.50&cu=INR"
        "&tn=Order%20%2342&tr=Order42&mc=5411&mode=01"
    )
    # Round-trip: the app receives exactly the merchant VPA + merchant fields.
    from urllib.parse import parse_qsl

    params = dict(parse_qsl(intent.split("?", 1)[1]))
    assert params["pa"] == "greenland@upi"
    assert params["am"] == "150.50"
    assert params["tr"] == "Order42"
    assert params["mc"] == "5411"
    assert params["mode"] == "01"


def test_build_upi_intent_empty_without_vpa():
    store = _store(upi_id=None)
    assert build_upi_intent(store, Decimal("10.00"), 1) == ""


def test_normalize_phone():
    assert storefront_service._normalize_phone("+91 9947 329927") == "919947329927"
    assert storefront_service._normalize_phone("919947329927") == "919947329927"


# ── Catalog mapping ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_get_storefront_exposes_contact_details():
    store = _store(
        logo_url=None,
        tagline="Your trusted neighbourhood supermarket",
        open_hour=7,
        close_hour=23,
        storefront_url=None,
        phone="919947329927",
        address="Main Road",
        latitude=Decimal("10.5"),
        longitude=Decimal("76.2"),
    )
    session = MagicMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    session.execute = AsyncMock(return_value=result)

    data = await storefront_service.get_storefront(session, store)
    assert data["phone"] == "919947329927"
    assert data["address"] == "Main Road"
    assert data["latitude"] == Decimal("10.5")
    assert data["longitude"] == Decimal("76.2")
    assert data["delivery_radius_km"] is None


def test_to_product_dict_clearance_image_fallback():
    product = MagicMock()
    product.id = 1
    product.name = "Milk"
    product.category_id = 2
    category = MagicMock()
    category.name = "Dairy Products"
    product.category = category
    unit = MagicMock()
    unit.name = "Pack"
    unit.symbol = "pc"
    unit.allows_decimal = False
    product.unit = unit
    product.selling_price = Decimal("25.00")
    product.image_url = None
    product.clearance_image_url = "https://img.example.com/clearance.jpg"
    inventory = MagicMock()
    inventory.current_stock = Decimal(5)
    product.inventory = inventory
    product.is_clearance = True
    product.clearance_price = Decimal("20.00")
    product.clearance_discount_percent = Decimal("20.00")
    product.clearance_description = "Weekend sale"

    data = storefront_service.to_product_dict(product)
    assert data["category_name"] == "Dairy Products"
    assert data["unit_symbol"] == "pc"
    assert data["image_url"] == "https://img.example.com/clearance.jpg"
    assert data["current_stock"] == Decimal(5)
    assert data["clearance_price"] == Decimal("20.00")


# ── Checkout ──────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_checkout_returns_existing_order_when_cart_converted():
    """A retry after a successful checkout returns the same order (idempotent)."""
    store = _store()
    sale = MagicMock()
    sale.id = 7
    sale.total_amount = Decimal("150.00")
    sale.payment_status = "pending"
    sale.payment_method = "upi"
    sale.created_at = datetime(2026, 9, 14, 10, 0, 0, tzinfo=UTC)
    session = AsyncMock()

    with (
        patch.object(storefront_service, "get_cart_by_token", new=AsyncMock(return_value=None)),
        patch.object(storefront_service, "get_sale_by_cart_token", new=AsyncMock(return_value=sale)),
    ):
        payload = await storefront_service.checkout(session, store, "tok-1", MagicMock())

    assert payload["order_id"] == 7
    assert "upi://pay" in payload["upi_intent"]


@pytest.mark.asyncio
async def test_checkout_rejects_empty_cart():
    store = _store()
    cart = MagicMock()
    cart.items = []
    session = AsyncMock()

    with (
        patch.object(storefront_service, "get_cart_by_token", new=AsyncMock(return_value=cart)),
        pytest.raises(HTTPException) as exc,
    ):
        await storefront_service.checkout(session, store, "tok-1", MagicMock())

    assert exc.value.status_code == 400
    assert "empty" in exc.value.detail.lower()


@pytest.mark.asyncio
async def test_checkout_creates_web_sale_and_converts_cart():
    store = _store()
    product = MagicMock()
    product.id = 10
    product.name = "Rice (Matta)"
    product.is_active = True
    product.is_clearance = False
    product.selling_price = Decimal("75.00")
    inventory = MagicMock()
    inventory.current_stock = Decimal(50)
    product.inventory = inventory

    cart_item = MagicMock()
    cart_item.id = 1
    cart_item.product_id = 10
    cart_item.quantity = Decimal(2)
    cart_item.product = product

    cart = MagicMock()
    cart.id = 5
    cart.phone = "919947329927"
    cart.token = "tok-abc"
    cart.status = "active"
    cart.items = [cart_item]

    data = MagicMock()
    data.name = "Asha"
    data.phone = None
    data.delivery_address = "MG Road, Kochi"
    data.notes = None

    session = AsyncMock()
    session.add = MagicMock()  # add() is synchronous on the real AsyncSession
    with (
        patch.object(storefront_service, "get_cart_by_token", new=AsyncMock(return_value=cart)),
        patch.object(storefront_service, "record_stock_movement_for_sale", new=AsyncMock()),
    ):
        payload = await storefront_service.checkout(session, store, "tok-abc", data)

    assert payload["payment_status"] == "pending"
    assert payload["payment_method"] == "upi"
    assert "upi://pay" in payload["upi_intent"]
    assert cart.status == "converted"
    # The sale was created with server-side price (75 x 2 = 150).
    added_sales = [call.args[0] for call in session.add.call_args_list]
    created_sale = next(s for s in added_sales if getattr(s, "order_source", None) == "web")
    assert created_sale.total_amount == Decimal("150.00")
    assert created_sale.payment_reference == "tok-abc"