"""Unit tests for the public storefront (catalog, cart, checkout, UPI intent).

These tests use mocks and do NOT touch the database or make real API calls.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException

from app.services import order_notification_service, storefront_service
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


# `pa` is interpolated raw (see the docstring above), so a URL metacharacter in
# the stored VPA would silently rewrite the link rather than being escaped. No
# link at all beats one that charges the wrong amount or drops the payee.
@pytest.mark.parametrize(
    "bad_vpa",
    [
        "greenland@okbizaxis&am=1.00",  # injects a second amount
        "greenland@okbizaxis#frag",  # truncates am/cu/tn into a fragment
        "greenland@okbizaxis\nx",  # pasted newline, also hits the log line
        "greenland@okbizaxis two",  # embedded space
        "greenland@okbiz@axis",  # two @, so the payee is ambiguous
        "greenland-okbizaxis",  # no @ at all
        "@okbizaxis",  # nothing before the @
        "greenland@",  # nothing after the @
    ],
)
def test_build_upi_intent_refuses_a_corrupting_vpa(bad_vpa):
    store = _store(upi_id=bad_vpa)
    assert build_upi_intent(store, Decimal("10.00"), 1) == ""


def test_build_upi_intent_accepts_the_real_greenland_vpa():
    # A digits-only local part and a long handle are both ordinary; the checks
    # must not reject the VPA actually in production.
    store = _store(upi_id="9947885883@okbizaxis", upi_name="GREENLAND SUPER MARK")
    intent = build_upi_intent(store, Decimal("7.00"), 38)
    assert intent.startswith("upi://pay?pa=9947885883@okbizaxis&")
    assert "pn=GREENLAND%20SUPER%20MARK" in intent


def test_build_upi_intent_tolerates_surrounding_whitespace():
    store = _store(upi_id="  greenland@upi  ")
    assert "pa=greenland@upi&" in build_upi_intent(store, Decimal("1.00"), 1)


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


# ── Variant groups ────────────────────────────────────────────────────────────


def _variant_product(group, label) -> MagicMock:
    product = MagicMock()
    product.id = 1
    product.name = "Milmaghee 200g"
    product.category_id = 2
    # `name` is a MagicMock constructor keyword, so these are set afterwards.
    product.category = MagicMock()
    product.category.name = "Dairy Products"
    product.unit = MagicMock(symbol="pcs", allows_decimal=False)
    product.unit.name = "Piece"
    product.selling_price = Decimal("157.00")
    product.image_url = None
    product.clearance_image_url = None
    product.inventory = MagicMock(current_stock=Decimal(4))
    product.is_clearance = False
    product.clearance_price = None
    product.clearance_discount_percent = None
    product.clearance_description = None
    product.variant_group = group
    product.variant_label = label
    return product


def test_to_product_dict_carries_a_complete_variant_pair():
    data = storefront_service.to_product_dict(_variant_product("Milma Ghee", "200g"))
    assert data["variant_group"] == "Milma Ghee"
    assert data["variant_label"] == "200g"


@pytest.mark.parametrize(
    ("group", "label"),
    [("Milma Ghee", None), (None, "200g")],
)
def test_to_product_dict_drops_a_half_filled_variant_pair(group, label):
    """Half a pair cannot group: a group with no size label would render as a
    button with nothing written on it, and a label with no group has nothing to
    join. Either way the product stays standalone."""
    data = storefront_service.to_product_dict(_variant_product(group, label))
    assert data["variant_group"] is None
    assert data["variant_label"] is None


@pytest.mark.asyncio
async def test_list_products_filters_by_variant_group():
    """The product page fetches a product's other sizes through this filter."""
    session = AsyncMock()
    session.execute = AsyncMock(return_value=MagicMock(scalars=lambda: MagicMock(all=lambda: [])))

    await storefront_service.list_products(session, 4, variant_group="Milma Ghee")

    compiled = str(session.execute.await_args.args[0])
    assert "variant_group" in compiled


# ── Checkout ──────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_checkout_returns_existing_order_when_cart_converted():
    """A retry after a successful checkout returns the same order (idempotent)."""
    store = _store()
    sale = MagicMock()
    sale.id = 7
    sale.public_reference = "4K7M2P"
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

    assert payload["reference"] == "4K7M2P"
    # The sale id must not travel to the customer in any form, including the
    # note their own UPI app shows them.
    assert payload["note"] == "Order #4K7M2P"
    assert "Order%20%234K7M2P" in payload["upi_intent"]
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
        # The reference allocator checks the new code is free, which a bare
        # AsyncMock answers with a truthy coroutine - so every attempt looks
        # taken and the allocator gives up. Pinned to a known code here,
        # which also lets the payload assertions name it.
        patch.object(
            storefront_service, "allocate_reference", new=AsyncMock(return_value="4K7M2P")
        ),
        # Checkout messages the shop and the customer on the way out. These
        # tests are about the order it creates, and a bare AsyncMock session
        # cannot answer the notifiers' queries truthfully - every attribute
        # comes back as an un-awaited coroutine, which is always truthy, so
        # the gateway check silently answered "yes" whatever was set up.
        patch.object(order_notification_service, "notify_new_web_order", new=AsyncMock()),
        patch.object(
            order_notification_service, "notify_customer_at_checkout", new=AsyncMock()
        ),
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


@pytest.mark.asyncio
async def test_checkout_pay_on_delivery_carries_no_upi_payload():
    """A COD order owes nothing online, so it must not hand back a QR to scan."""
    store = _store()
    product = MagicMock(
        id=10, name="Rice (Matta)", is_active=True, is_clearance=False,
        selling_price=Decimal("75.00"), inventory=MagicMock(current_stock=Decimal(50)),
    )
    cart_item = MagicMock(id=1, product_id=10, quantity=Decimal(2), product=product)
    cart = MagicMock(id=5, phone="919947329927", token="tok-cod", status="active", items=[cart_item])

    data = MagicMock()
    data.name = "Asha"
    data.phone = None
    data.delivery_address = "MG Road, Kochi"
    data.notes = None
    data.payment_method = "cod"

    session = AsyncMock()
    session.add = MagicMock()
    with (
        patch.object(storefront_service, "get_cart_by_token", new=AsyncMock(return_value=cart)),
        patch.object(storefront_service, "record_stock_movement_for_sale", new=AsyncMock()),
        # The reference allocator checks the new code is free, which a bare
        # AsyncMock answers with a truthy coroutine - so every attempt looks
        # taken and the allocator gives up. Pinned to a known code here,
        # which also lets the payload assertions name it.
        patch.object(
            storefront_service, "allocate_reference", new=AsyncMock(return_value="4K7M2P")
        ),
        # Checkout messages the shop and the customer on the way out. These
        # tests are about the order it creates, and a bare AsyncMock session
        # cannot answer the notifiers' queries truthfully - every attribute
        # comes back as an un-awaited coroutine, which is always truthy, so
        # the gateway check silently answered "yes" whatever was set up.
        patch.object(order_notification_service, "notify_new_web_order", new=AsyncMock()),
        patch.object(
            order_notification_service, "notify_customer_at_checkout", new=AsyncMock()
        ),
    ):
        payload = await storefront_service.checkout(session, store, "tok-cod", data)

    assert payload["payment_method"] == "cod"
    assert payload["payment_status"] == "pending"
    assert payload["upi_intent"] == ""
    assert payload["upi_id"] == ""


@pytest.mark.asyncio
async def test_checkout_falls_back_to_upi_for_an_unknown_payment_method():
    """Only an explicit "cod" buys the pay-at-the-door path.

    Anything else must land on UPI, so a malformed request can never create an
    order the shop believes is already settled.
    """
    store = _store()
    product = MagicMock(
        id=10, name="Rice (Matta)", is_active=True, is_clearance=False,
        selling_price=Decimal("75.00"), inventory=MagicMock(current_stock=Decimal(50)),
    )
    cart_item = MagicMock(id=1, product_id=10, quantity=Decimal(1), product=product)
    cart = MagicMock(id=5, phone="919947329927", token="tok-x", status="active", items=[cart_item])

    data = MagicMock()
    data.name = "Asha"
    data.phone = None
    data.delivery_address = "MG Road, Kochi"
    data.notes = None
    data.payment_method = "free"

    session = AsyncMock()
    session.add = MagicMock()
    with (
        patch.object(storefront_service, "get_cart_by_token", new=AsyncMock(return_value=cart)),
        patch.object(storefront_service, "record_stock_movement_for_sale", new=AsyncMock()),
        # The reference allocator checks the new code is free, which a bare
        # AsyncMock answers with a truthy coroutine - so every attempt looks
        # taken and the allocator gives up. Pinned to a known code here,
        # which also lets the payload assertions name it.
        patch.object(
            storefront_service, "allocate_reference", new=AsyncMock(return_value="4K7M2P")
        ),
        # Checkout messages the shop and the customer on the way out. These
        # tests are about the order it creates, and a bare AsyncMock session
        # cannot answer the notifiers' queries truthfully - every attribute
        # comes back as an un-awaited coroutine, which is always truthy, so
        # the gateway check silently answered "yes" whatever was set up.
        patch.object(order_notification_service, "notify_new_web_order", new=AsyncMock()),
        patch.object(
            order_notification_service, "notify_customer_at_checkout", new=AsyncMock()
        ),
    ):
        payload = await storefront_service.checkout(session, store, "tok-x", data)

    assert payload["payment_method"] == "upi"


# ── Payment claim ─────────────────────────────────────────────────────────────


def _pending_sale(**overrides) -> MagicMock:
    sale = MagicMock()
    sale.id = 7
    sale.total_amount = Decimal("150.00")
    sale.payment_status = "pending"
    sale.payment_method = "upi"
    sale.payment_utr = None
    sale.payment_claimed_at = None
    sale.created_at = datetime(2026, 9, 14, 10, 0, 0, tzinfo=UTC)
    for key, value in overrides.items():
        setattr(sale, key, value)
    return sale


@pytest.mark.asyncio
async def test_claim_payment_records_reference_and_moves_to_claimed():
    store, sale, session = _store(), _pending_sale(), AsyncMock()

    with patch(
        "app.services.order_notification_service.notify_payment_claimed", new=AsyncMock()
    ):
        payload = await storefront_service.claim_payment(session, store, sale, "  418812345678  ")

    # Whitespace trimmed, so the shopkeeper can match it against their UPI app.
    assert sale.payment_utr == "418812345678"
    assert sale.payment_status == "claimed"
    assert sale.payment_claimed_at is not None
    assert payload["payment_status"] == "claimed"
    assert payload["payment_utr"] == "418812345678"


@pytest.mark.asyncio
async def test_claim_payment_never_overrides_a_paid_order():
    """A late claim must not drag a confirmed order backwards."""
    store = _store()
    sale = _pending_sale(payment_status="paid", payment_utr="original-ref")
    session = AsyncMock()

    payload = await storefront_service.claim_payment(session, store, sale, "999999999999")

    assert sale.payment_status == "paid"
    assert sale.payment_utr == "original-ref"
    assert payload["payment_status"] == "paid"
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_claim_payment_is_idempotent_on_repeat():
    """Claiming twice replaces the reference rather than erroring."""
    store, sale, session = _store(), _pending_sale(), AsyncMock()

    with patch(
        "app.services.order_notification_service.notify_payment_claimed", new=AsyncMock()
    ):
        await storefront_service.claim_payment(session, store, sale, "first-ref")
        payload = await storefront_service.claim_payment(session, store, sale, "second-ref")

    assert sale.payment_status == "claimed"
    assert payload["payment_utr"] == "second-ref"


@pytest.mark.asyncio
async def test_claim_payment_rejects_a_pay_on_delivery_order():
    """There is no online payment to confirm, so accepting a reference here
    would put a UTR on an order nobody has paid for yet."""
    store = _store()
    sale = _pending_sale(payment_method="cod")
    session = AsyncMock()

    with pytest.raises(HTTPException) as exc:
        await storefront_service.claim_payment(session, store, sale, "418812345678")

    assert exc.value.status_code == 400
    assert sale.payment_utr is None
    session.commit.assert_not_awaited()


# ── Stock held by unpaid orders ───────────────────────────────────────────────


@pytest.mark.asyncio
async def test_release_stock_returns_each_item_and_marks_released():
    sale = _pending_sale(store_id=4, order_source="web", stock_released_at=None)
    item = MagicMock(id=11, product_id=10, quantity=Decimal(2))
    session = AsyncMock()
    session.execute = AsyncMock(return_value=MagicMock(scalars=lambda: iter([item])))

    with patch("app.services.stock_service.record_stock_movement", new=AsyncMock()) as movement:
        released = await storefront_service.release_stock_for_sale(session, sale)

    assert released is True
    assert sale.stock_released_at is not None
    # Positive quantity: this puts the held stock back.
    assert movement.await_args.args[4] == Decimal(2)


@pytest.mark.asyncio
async def test_release_stock_is_not_applied_twice():
    """Double-releasing would invent stock that never existed."""
    sale = _pending_sale(
        store_id=4, order_source="web", stock_released_at=datetime(2026, 9, 14, tzinfo=UTC)
    )
    session = AsyncMock()

    with patch("app.services.stock_service.record_stock_movement", new=AsyncMock()) as movement:
        released = await storefront_service.release_stock_for_sale(session, sale)

    assert released is False
    movement.assert_not_awaited()


@pytest.mark.asyncio
async def test_expired_sweep_only_considers_upi_orders():
    """A pay-on-delivery order is pending *delivery*, not payment.

    Sweeping it would release stock the shop has already promised to somebody
    waiting at home, so the query must filter on the payment method.
    """
    session = AsyncMock()
    session.execute = AsyncMock(return_value=MagicMock(scalars=lambda: iter([])))

    await storefront_service.release_expired_unpaid_orders(session, 4)

    compiled = str(session.execute.await_args.args[0])
    assert "payment_method" in compiled


# ── Shopkeeper alert number ───────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("9947885883", "919947885883"),   # as a shopkeeper types it
        ("919947885883", "919947885883"),  # already international
        ("+91 99478 85883", "919947885883"),
        ("", ""),
        (None, ""),
    ],
)
def test_whatsapp_number_is_normalised(raw, expected):
    from app.services.order_notification_service import _wa_number

    assert _wa_number(raw) == expected
