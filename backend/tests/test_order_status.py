"""Tests for the order progress the customer can see.

The bug being fixed is narrow and was easy to miss: the public order payload
carried payment state and nothing about fulfilment, so the storefront said
"We're preparing your order" from checkout until the groceries were at the
door, however far along the shop actually was. So the first thing pinned here
is that the payload carries the stages at all.

The rest guards the two ways this feature can lie to a customer: telling them
the same thing twice because a shopkeeper double-tapped a button on a phone,
and promising stages that are never coming because the order was cancelled.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pydantic import ValidationError

from app.schemas.storefront import OrderRead
from app.schemas.whatsapp import DeliveryStatusUpdate
from app.services import order_notification_service as ons
from app.services import order_status_service as oss
from app.services import storefront_service

NOW = datetime(2026, 12, 2, 10, 0, tzinfo=UTC)


class FakeSale:
    """A plain object, not a MagicMock.

    `advance` and `timeline` read attributes that may legitimately be None, and
    a MagicMock answers every attribute with a truthy mock - which would make
    "this stage has no timestamp yet" indistinguishable from "it does", the
    exact distinction these tests exist to check.
    """

    def __init__(self, **overrides):
        self.id = 57
        self.store_id = 4
        self.total_amount = Decimal("191.00")
        self.payment_method = "upi"
        self.payment_status = "paid"
        self.payment_utr = None
        self.payment_reference = "tok-abc"
        self.public_reference = "4K7M2P"
        self.customer_name = "Asha"
        self.customer_phone = "9900000000"
        self.delivery_address = "Padanilam"
        self.delivery_status = oss.PLACED
        self.order_source = storefront_service.WEB_ORDER_SOURCE
        self.accepted_at = None
        self.packing_at = None
        self.out_for_delivery_at = None
        self.delivered_at = None
        self.cancelled_at = None
        self.customer_alerted_at = None
        self.customer_alert_error = None
        self.created_at = NOW
        self.updated_at = NOW
        for key, value in overrides.items():
            setattr(self, key, value)


def _store(**overrides):
    store = MagicMock()
    store.id = 4
    store.name = "Greenland"
    store.slug = "greenland"
    store.storefront_url = "https://greenland.millx.in"
    store.upi_id = "shop@axis"
    store.upi_name = "Greenland"
    for key, value in overrides.items():
        setattr(store, key, value)
    return store


# ── The gap this closes: the customer can see the status at all ───────────────


def test_public_order_payload_carries_the_delivery_status_and_timeline():
    """The regression that started this: the payload stopped at payment."""
    sale = FakeSale(delivery_status=oss.OUT_FOR_DELIVERY, out_for_delivery_at=NOW)
    payload = storefront_service.sale_to_order_payload(_store(), sale)

    assert payload["delivery_status"] == oss.OUT_FOR_DELIVERY
    assert payload["delivery_status_label"] == "Out for delivery"
    # Never the sale id: see app/utils/order_reference.py.
    assert payload["reference"] == "4K7M2P"
    assert "order_id" not in payload
    assert [step["status"] for step in payload["timeline"]] == list(oss.STAGES)


def test_public_order_payload_validates_against_the_schema():
    """The storefront is typed off OrderRead, so the shapes must agree."""
    sale = FakeSale(delivery_status=oss.ACCEPTED, accepted_at=NOW)
    order = OrderRead.model_validate(
        storefront_service.sale_to_order_payload(_store(), sale)
    )

    assert order.delivery_status == oss.ACCEPTED
    assert len(order.timeline) == 5
    current = [step for step in order.timeline if step.current]
    assert [step.status for step in current] == [oss.ACCEPTED]


# ── Advancing a stage ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("status", "field"),
    [
        (oss.ACCEPTED, "accepted_at"),
        (oss.PACKING, "packing_at"),
        (oss.OUT_FOR_DELIVERY, "out_for_delivery_at"),
        (oss.DELIVERED, "delivered_at"),
    ],
)
def test_advance_stamps_the_stage_it_reached(status, field):
    sale = FakeSale()
    assert oss.advance(sale, status, now=NOW) is True
    assert sale.delivery_status == status
    assert getattr(sale, field) == NOW


def test_advance_reports_no_change_when_the_status_is_already_set():
    """A double-tap on a phone must not count as a second event.

    This is the return value every notifying caller keys off; if it were True
    here, the customer would get the same message twice.
    """
    sale = FakeSale(delivery_status=oss.ACCEPTED, accepted_at=NOW)
    assert oss.advance(sale, oss.ACCEPTED) is False


def test_advance_does_not_overwrite_a_stamp_already_set():
    """Stepping an order back to fix a mistap must not rewrite history."""
    first = NOW - timedelta(hours=2)
    sale = FakeSale(delivery_status=oss.PACKING, accepted_at=first)

    oss.advance(sale, oss.ACCEPTED, now=NOW)

    assert sale.delivery_status == oss.ACCEPTED
    assert sale.accepted_at == first


def test_placed_falls_back_to_created_at():
    """There is no `placed_at` column; it would only ever copy `created_at`."""
    assert oss.reached_at(FakeSale(), oss.PLACED) == NOW


# ── The timeline ──────────────────────────────────────────────────────────────


def test_a_new_order_has_only_the_first_step_done():
    steps = oss.timeline(FakeSale())
    assert [step["done"] for step in steps] == [True, False, False, False, False]
    assert steps[0]["current"] is True


def test_a_skipped_stage_still_shows_as_passed():
    """Shops skip buttons. The customer cares that the order moved on.

    Here the shop went straight from "accepted" to "out for delivery" without
    tapping "collecting", so `packing_at` is null — but the order is plainly
    past that stage and must not render as though it were still to come.
    """
    sale = FakeSale(
        delivery_status=oss.OUT_FOR_DELIVERY, accepted_at=NOW, out_for_delivery_at=NOW
    )
    steps = {step["status"]: step for step in oss.timeline(sale)}

    assert steps[oss.PACKING]["done"] is True
    assert steps[oss.PACKING]["at"] is None
    assert steps[oss.DELIVERED]["done"] is False


def test_a_cancelled_order_promises_no_further_steps():
    """The one case where showing five steps would be a lie."""
    sale = FakeSale(delivery_status=oss.CANCELLED, accepted_at=NOW, cancelled_at=NOW)
    steps = oss.timeline(sale)

    assert steps[-1]["status"] == oss.CANCELLED
    assert steps[-1]["current"] is True
    assert oss.DELIVERED not in {step["status"] for step in steps}
    # The stages it did reach are still shown, including the implicit one.
    assert {step["status"] for step in steps} == {oss.PLACED, oss.ACCEPTED, oss.CANCELLED}


def test_a_legacy_ready_order_still_lands_on_a_real_step():
    """`ready` predates these stages and some orders are sitting on it.

    It shares an index with `packing` so such an order renders in the right
    place rather than falling off a five-step timeline.
    """
    sale = FakeSale(delivery_status=oss.READY, accepted_at=NOW, packing_at=NOW)
    steps = oss.timeline(sale)
    current = [step["status"] for step in steps if step["current"]]

    assert current == [oss.PACKING]
    assert oss.label(oss.READY) == "Packed and ready"


def test_every_status_has_a_label_and_a_description():
    """A missing one would render as a blank line on the customer's page."""
    for status in oss.ALL_STATUSES:
        assert oss.LABELS.get(status)
        assert oss.DESCRIPTIONS.get(status)


def test_every_notified_status_has_a_message():
    """NOTIFY_ON is the dial for which stages message the customer.

    Listing a status there with no sentence to send would silently send
    nothing, so the two have to stay in step.
    """
    for status in oss.NOTIFY_ON:
        assert oss.MESSAGES.get(status), status


def test_notification_sentences_survive_a_template_parameter():
    """Meta rejects a parameter containing a newline or a run of spaces."""
    for status, sentence in oss.MESSAGES.items():
        assert sentence == " ".join(sentence.split()), status


# ── What the API accepts ──────────────────────────────────────────────────────


def test_the_api_accepts_the_new_packing_stage():
    assert DeliveryStatusUpdate(delivery_status="packing").delivery_status == "packing"


def test_the_api_still_accepts_every_legacy_status():
    for status in oss.ALL_STATUSES:
        assert DeliveryStatusUpdate(delivery_status=status).delivery_status == status


def test_the_api_rejects_an_unknown_status():
    with pytest.raises(ValidationError):
        DeliveryStatusUpdate(delivery_status="on_the_moon")


# ── The tracking link ─────────────────────────────────────────────────────────


def test_the_tracking_suffix_splits_back_into_reference_and_token():
    """Split on the first hyphen only: the token is url-safe base64, which
    contains hyphens of its own, while the reference's alphabet has none."""
    sale = FakeSale(id=57, public_reference="4K7M2P", payment_reference="ab-cd_ef-gh")
    suffix = ons._tracking_suffix(sale)

    reference, token = suffix.split("-", 1)
    assert reference == "4K7M2P"
    assert token == "ab-cd_ef-gh"


def test_the_tracking_link_never_carries_the_sale_id():
    """The link sits in the customer's address bar, so a key there would hand
    over the shop's order count whatever the page chooses to display."""
    sale = FakeSale(id=1234, public_reference="4K7M2P")
    assert "1234" not in ons._tracking_suffix(sale)
    assert "1234" not in ons._tracking_url(_store(), sale)


def test_there_is_no_tracking_link_without_a_token():
    assert ons._tracking_suffix(FakeSale(payment_reference=None)) is None
    assert ons._tracking_url(_store(), FakeSale(payment_reference=None)) is None


def test_the_tracking_url_does_not_double_a_slash():
    store = _store(storefront_url="https://greenland.millx.in/")
    assert ons._tracking_url(store, FakeSale()) == "https://greenland.millx.in/t/4K7M2P-tok-abc"


def test_there_is_no_tracking_url_when_the_store_has_no_storefront():
    assert ons._tracking_url(_store(storefront_url=None), FakeSale()) is None


# ── Messaging the customer ────────────────────────────────────────────────────


def _api_returning(message_id="wamid.X"):
    api = MagicMock()
    api.send_template = AsyncMock(return_value={"messages": [{"id": message_id}]})
    api.send_text = AsyncMock(return_value={"messages": [{"id": message_id}]})
    return api


@pytest.mark.asyncio
async def test_a_status_update_goes_out_as_a_template_with_the_tracking_link():
    sale = FakeSale(delivery_status=oss.OUT_FOR_DELIVERY)
    api = _api_returning()

    with (
        patch.object(ons, "_api_for_store", new=AsyncMock(return_value=(api, None))),
        patch.object(ons.settings, "whatsapp_use_templates", True),
    ):
        await ons.notify_customer_status(AsyncMock(), _store(), sale)

    api.send_template.assert_awaited_once()
    args, kwargs = api.send_template.await_args
    assert args[0] == "919900000000"  # normalised to international
    assert args[1] == ons.TEMPLATE_ORDER_STATUS
    assert args[2] == ["Asha", "4K7M2P", "Greenland", oss.MESSAGES[oss.OUT_FOR_DELIVERY]]
    assert kwargs["url_suffix"] == "4K7M2P-tok-abc"
    assert sale.customer_alert_error is None
    assert sale.customer_alerted_at is not None


@pytest.mark.asyncio
async def test_a_status_not_on_the_notify_list_sends_nothing():
    """`pending` is deliberately silent: the customer is looking at the page."""
    api = _api_returning()
    with patch.object(ons, "_api_for_store", new=AsyncMock(return_value=(api, None))):
        sale = FakeSale(delivery_status=oss.PLACED)
        await ons.notify_customer_status(AsyncMock(), _store(), sale)

    api.send_template.assert_not_awaited()
    api.send_text.assert_not_awaited()


@pytest.mark.asyncio
async def test_an_order_with_no_phone_number_records_why_and_does_not_raise():
    """Checkout does not require a phone, so this is ordinary, not a fault —
    but it must still be visible, or the shop assumes the customer was told."""
    sale = FakeSale(delivery_status=oss.DELIVERED, customer_phone=None)

    await ons.notify_customer_status(AsyncMock(), _store(), sale)

    assert sale.customer_alert_error == "no customer phone number on the order"


@pytest.mark.asyncio
async def test_a_send_failure_is_recorded_rather_than_raised():
    """A messaging problem must never fail the status change the shop just made."""
    sale = FakeSale(delivery_status=oss.DELIVERED)
    api = MagicMock()
    api.send_template = AsyncMock(side_effect=RuntimeError("Meta said no"))

    with (
        patch.object(ons, "_api_for_store", new=AsyncMock(return_value=(api, None))),
        patch.object(ons.settings, "whatsapp_use_templates", True),
    ):
        await ons.notify_customer_status(AsyncMock(), _store(), sale)

    assert "Meta said no" in sale.customer_alert_error


@pytest.mark.asyncio
async def test_a_store_that_cannot_send_records_the_reason():
    sale = FakeSale(delivery_status=oss.DELIVERED)
    with patch.object(
        ons, "_api_for_store", new=AsyncMock(return_value=(None, "WhatsApp not enabled"))
    ):
        await ons.notify_customer_status(AsyncMock(), _store(), sale)

    assert sale.customer_alert_error == "WhatsApp not enabled"


@pytest.mark.asyncio
async def test_the_free_form_fallback_carries_the_link_as_text():
    """With templates off there is no button, so the URL has to be in the body."""
    sale = FakeSale(delivery_status=oss.DELIVERED)
    api = _api_returning()

    with (
        patch.object(ons, "_api_for_store", new=AsyncMock(return_value=(api, None))),
        patch.object(ons.settings, "whatsapp_use_templates", False),
    ):
        await ons.notify_customer_status(AsyncMock(), _store(), sale)

    body = api.send_text.await_args.args[1]
    assert "https://greenland.millx.in/t/4K7M2P-tok-abc" in body
    assert oss.MESSAGES[oss.DELIVERED] in body


# ── When the confirmation is sent ─────────────────────────────────────────────


@pytest.mark.asyncio
async def test_a_gateway_order_holds_its_confirmation_until_the_payment_lands():
    """Confirming before the money moved is the one message that could prove
    untrue, and an abandoned checkout would leave the customer waiting."""
    with (
        patch.object(ons, "_gateway_enabled", new=AsyncMock(return_value=True)),
        patch.object(ons, "notify_customer_order_confirmed", new=AsyncMock()) as confirmed,
    ):
        await ons.notify_customer_at_checkout(AsyncMock(), _store(), FakeSale())

    confirmed.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_pay_on_delivery_order_is_confirmed_at_checkout():
    sale = FakeSale(payment_method=storefront_service.COD_PAYMENT_METHOD)
    with (
        patch.object(ons, "_gateway_enabled", new=AsyncMock(return_value=True)),
        patch.object(ons, "notify_customer_order_confirmed", new=AsyncMock()) as confirmed,
    ):
        await ons.notify_customer_at_checkout(AsyncMock(), _store(), sale)

    confirmed.assert_awaited_once()


@pytest.mark.asyncio
async def test_a_store_with_no_gateway_is_confirmed_at_checkout():
    """There is no later moment for these stores, so suppressing this would
    mean the customer never receives a tracking link at all."""
    with (
        patch.object(ons, "_gateway_enabled", new=AsyncMock(return_value=False)),
        patch.object(ons, "notify_customer_order_confirmed", new=AsyncMock()) as confirmed,
    ):
        await ons.notify_customer_at_checkout(AsyncMock(), _store(), FakeSale())

    confirmed.assert_awaited_once()


# ── The template payload Meta receives ────────────────────────────────────────


@pytest.mark.asyncio
async def test_a_dynamic_url_button_is_sent_as_its_own_component():
    """Meta indexes template buttons by position, as a string, not an int."""
    from app.services.whatsapp_api_service import WhatsAppAPIService

    api = WhatsAppAPIService(access_token="t", phone_number_id="1", mock_mode=True)
    with patch.object(api, "_send", new=AsyncMock(return_value={})) as send:
        await api.send_template("919900000000", "order_status", ["a"], "en", url_suffix="57-tok")

    components = send.await_args.args[0]["template"]["components"]
    assert [c["type"] for c in components] == ["body", "button"]
    assert components[1] == {
        "type": "button",
        "sub_type": "url",
        "index": "0",
        "parameters": [{"type": "text", "text": "57-tok"}],
    }


@pytest.mark.asyncio
async def test_a_template_without_a_button_sends_no_button_component():
    """Sending one to a template that has no button is rejected outright, so
    the shopkeeper templates must keep the shape they had."""
    from app.services.whatsapp_api_service import WhatsAppAPIService

    api = WhatsAppAPIService(access_token="t", phone_number_id="1", mock_mode=True)
    with patch.object(api, "_send", new=AsyncMock(return_value={})) as send:
        await api.send_template("919900000000", "new_web_order", ["a", "b"])

    components = send.await_args.args[0]["template"]["components"]
    assert [c["type"] for c in components] == ["body"]


# ── The repository, which decides whether anyone is messaged ───────────────────


@pytest.mark.asyncio
async def test_the_repository_reports_a_real_change_and_stamps_it():
    from app.repositories import sale_repository

    sale = FakeSale()
    sale.updated_by_id = None
    session = AsyncMock()
    with patch.object(sale_repository, "get_sale", new=AsyncMock(return_value=sale)):
        updated, changed = await sale_repository.update_sale_delivery_status(
            session, 4, 57, oss.ACCEPTED, updated_by_id=9
        )

    assert changed is True
    assert updated.delivery_status == oss.ACCEPTED
    assert updated.accepted_at is not None
    assert updated.updated_by_id == 9


@pytest.mark.asyncio
async def test_the_repository_reports_no_change_on_a_repeated_tap():
    """The endpoint only messages the customer when this is True."""
    from app.repositories import sale_repository

    sale = FakeSale(delivery_status=oss.ACCEPTED, accepted_at=NOW)
    sale.updated_by_id = None
    session = AsyncMock()
    with patch.object(sale_repository, "get_sale", new=AsyncMock(return_value=sale)):
        _, changed = await sale_repository.update_sale_delivery_status(
            session, 4, 57, oss.ACCEPTED, updated_by_id=9
        )

    assert changed is False
    assert sale.updated_by_id is None


@pytest.mark.asyncio
async def test_the_repository_returns_nothing_for_another_store_s_order():
    """Tenancy here is manual, so this is the only thing enforcing it."""
    from app.repositories import sale_repository

    with patch.object(sale_repository, "get_sale", new=AsyncMock(return_value=None)):
        sale, changed = await sale_repository.update_sale_delivery_status(
            AsyncMock(), 9, 57, oss.ACCEPTED, updated_by_id=1
        )

    assert sale is None
    assert changed is False


def test_a_cancellation_is_stamped_in_its_own_column():
    """Not read off `updated_at`: any later write to the row would move it, and
    a cancellation time that drifts undermines every other time on the page."""
    sale = FakeSale(delivery_status=oss.PACKING)
    oss.advance(sale, oss.CANCELLED, now=NOW)

    assert sale.cancelled_at == NOW
    assert oss.timeline(sale)[-1]["at"] == NOW


@pytest.mark.asyncio
async def test_a_till_sale_never_messages_its_customer():
    """The endpoint is shared with POS and WhatsApp orders.

    Neither has a cart token, so the template's button would have no parameter
    and Meta would reject the send - and a walk-in customer has no reason to
    hear about shelf-picking in the first place.
    """
    sale = FakeSale(delivery_status=oss.OUT_FOR_DELIVERY, order_source="pos")
    api = _api_returning()

    with (
        patch.object(ons, "_api_for_store", new=AsyncMock(return_value=(api, None))),
        patch.object(ons.settings, "whatsapp_use_templates", True),
    ):
        await ons.notify_customer_status(AsyncMock(), _store(), sale)

    api.send_template.assert_not_awaited()
    assert sale.customer_alert_error == "not a web order"


@pytest.mark.asyncio
async def test_a_web_order_with_no_token_is_not_sent_a_doomed_template():
    """The button parameter is required, so this send could only be rejected."""
    sale = FakeSale(delivery_status=oss.DELIVERED, payment_reference=None)
    api = _api_returning()

    with (
        patch.object(ons, "_api_for_store", new=AsyncMock(return_value=(api, None))),
        patch.object(ons.settings, "whatsapp_use_templates", True),
    ):
        await ons.notify_customer_status(AsyncMock(), _store(), sale)

    api.send_template.assert_not_awaited()
    assert sale.customer_alert_error == "order has no tracking token"
