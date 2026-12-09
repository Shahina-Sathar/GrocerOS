"""Tests for the shopkeeper alerts.

Two things matter here and neither is the message text. First, that both
notification numbers are reached and that one failing does not lose the other —
the entire reason a second number exists. Second, that a dropped alert is
recorded on the order, because the send path gives up quietly for several
reasons and every caller swallows exceptions, so without a record the shop
believes it is covered when it is not.
"""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services import order_notification_service as ons


def _store(**overrides):
    store = MagicMock()
    store.id = 4
    store.name = "Greenland"
    store.notification_phone = "9947885883"
    store.notification_phone_2 = None
    for key, value in overrides.items():
        setattr(store, key, value)
    return store


def _sale(**overrides):
    sale = MagicMock()
    sale.id = 54
    sale.store_id = 4
    sale.total_amount = Decimal("7.00")
    sale.payment_method = "upi"
    sale.customer_name = "Asha"
    sale.customer_phone = "9900000000"
    sale.delivery_address = "Padanilam"
    sale.payment_utr = None
    sale.alert_sent_at = None
    sale.alert_error = None
    for key, value in overrides.items():
        setattr(sale, key, value)
    return sale


# ── Normalising and de-duplicating numbers ────────────────────────────────────


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("9947885883", "919947885883"),  # bare 10-digit, assume India
        ("+91 99478 85883", "919947885883"),  # punctuation stripped
        ("919947885883", "919947885883"),  # already international
        ("", ""),
        (None, ""),
    ],
)
def test_wa_number_normalisation(raw, expected):
    assert ons._wa_number(raw) == expected


def test_both_numbers_are_returned():
    store = _store(notification_phone="9947885883", notification_phone_2="9900000000")
    assert ons.notification_numbers(store) == ["919947885883", "919900000000"]


def test_the_same_number_written_two_ways_is_messaged_once():
    # Otherwise the shop is billed twice per alert for one phone.
    store = _store(notification_phone="9947885883", notification_phone_2="+91 99478 85883")
    assert ons.notification_numbers(store) == ["919947885883"]


def test_a_blank_second_number_is_skipped():
    store = _store(notification_phone="9947885883", notification_phone_2="")
    assert ons.notification_numbers(store) == ["919947885883"]


def test_no_numbers_at_all():
    assert ons.notification_numbers(_store(notification_phone=None)) == []


# ── Fan-out and failure recording ─────────────────────────────────────────────


@pytest.fixture
def wired(monkeypatch):
    """A working WhatsApp config, with the send call captured."""
    sent: list[str] = []

    api = MagicMock()

    async def _send_text(to, text, **kwargs):
        sent.append(to)

    api.send_text = _send_text
    monkeypatch.setattr(ons, "WhatsAppAPIService", lambda **kwargs: api)
    monkeypatch.setattr(ons, "decrypt_value", lambda v: "token")

    config = MagicMock(is_whatsapp_enabled=True, is_mock_mode=False, phone_number_id="123")
    session = MagicMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = config
    session.execute = AsyncMock(return_value=result)
    return session, sent, api


@pytest.mark.asyncio
async def test_sends_to_both_numbers(wired):
    session, sent, _ = wired
    store = _store(notification_phone="9947885883", notification_phone_2="9900000000")
    result = await ons._send_to_shopkeeper(session, store, "hello")
    assert sent == ["919947885883", "919900000000"]
    assert result.error is None


@pytest.mark.asyncio
async def test_one_number_failing_still_reaches_the_other(wired):
    # The whole reason for a second number: a problem with one phone must not
    # lose the order.
    session, sent, api = wired

    async def _flaky(to, text, **kwargs):
        if to == "919947885883":
            raise RuntimeError("Meta said no")
        sent.append(to)

    api.send_text = _flaky
    store = _store(notification_phone="9947885883", notification_phone_2="9900000000")
    result = await ons._send_to_shopkeeper(session, store, "hello")
    assert sent == ["919900000000"]
    # Someone was told, so this is not recorded as a failure on the order.
    assert result.error is None


@pytest.mark.asyncio
async def test_every_number_failing_is_reported(wired):
    session, _, api = wired

    async def _always_fails(to, text, **kwargs):
        raise RuntimeError("Meta said no")

    api.send_text = _always_fails
    store = _store(notification_phone="9947885883", notification_phone_2="9900000000")
    result = await ons._send_to_shopkeeper(session, store, "hello")
    assert result.error is not None
    assert "919947885883" in result.error


@pytest.mark.asyncio
async def test_no_number_configured_is_reported_not_silent(wired):
    session, sent, _ = wired
    result = await ons._send_to_shopkeeper(session, _store(notification_phone=None), "hello")
    assert sent == []
    assert result.error == "no notification number set"


@pytest.mark.asyncio
async def test_whatsapp_disabled_is_reported_not_silent(monkeypatch, wired):
    session, sent, _ = wired
    result = MagicMock()
    result.scalar_one_or_none.return_value = MagicMock(is_whatsapp_enabled=False)
    session.execute = AsyncMock(return_value=result)
    result = await ons._send_to_shopkeeper(session, _store(), "hello")
    assert sent == []
    assert result.error == "WhatsApp not enabled for this store"


# ── The outcome is recorded on the order ──────────────────────────────────────


@pytest.mark.asyncio
async def test_a_delivered_alert_is_stamped_without_an_error(wired, monkeypatch):
    session, _, _ = wired
    # No gateway, so a checkout alert is due and its outcome is recorded.
    monkeypatch.setattr(ons, "_gateway_enabled", AsyncMock(return_value=False))
    sale = _sale()
    await ons.notify_new_web_order(session, _store(), sale)
    assert sale.alert_sent_at is not None
    assert sale.alert_error is None


@pytest.mark.asyncio
async def test_a_dropped_alert_is_recorded_on_the_order(wired, monkeypatch):
    # Without this the shop has no way to learn the alert never arrived.
    session, _, _ = wired
    monkeypatch.setattr(ons, "_gateway_enabled", AsyncMock(return_value=False))
    sale = _sale()
    await ons.notify_new_web_order(session, _store(notification_phone=None), sale)
    assert sale.alert_sent_at is not None
    assert sale.alert_error == "no notification number set"


@pytest.mark.asyncio
async def test_payment_confirmed_alert_is_recorded(wired):
    session, sent, _ = wired
    sale = _sale(payment_utr="418812345678")
    await ons.notify_payment_confirmed(session, _store(), sale)
    assert sent == ["919947885883"]
    assert sale.alert_error is None


@pytest.mark.asyncio
async def test_a_messaging_crash_never_escapes(wired, monkeypatch):
    # A messaging failure must never break a checkout.
    session, _, _ = wired
    monkeypatch.setattr(
        ons, "_send_to_shopkeeper", AsyncMock(side_effect=RuntimeError("boom"))
    )
    sale = _sale()
    await ons.notify_payment_confirmed(session, _store(), sale)
    assert sale.alert_error == "alert failed unexpectedly"


# ── The new-order message tells the truth about what comes next ───────────────


@pytest.mark.asyncio
async def test_a_gateway_order_sends_no_alert_at_checkout(wired, monkeypatch):
    # Nothing has been paid yet and the order may never be. Its alert is
    # notify_payment_confirmed, when the money has actually arrived.
    session, sent, _ = wired
    monkeypatch.setattr(ons, "_gateway_enabled", AsyncMock(return_value=True))
    sale = _sale()
    await ons.notify_new_web_order(session, _store(), sale)
    assert sent == []
    # Nor is it recorded as a failed alert - no alert was due.
    assert sale.alert_sent_at is None
    assert sale.alert_error is None


@pytest.mark.asyncio
async def test_a_manual_upi_store_still_alerts_at_checkout(wired, monkeypatch):
    # The regression that would silence a whole tenant: with no gateway there
    # is no webhook, so this is the only alert that will ever fire.
    session, sent, _ = wired
    monkeypatch.setattr(ons, "_gateway_enabled", AsyncMock(return_value=False))
    await ons.notify_new_web_order(session, _store(), _sale())
    assert sent == ["919947885883"]


@pytest.mark.asyncio
async def test_a_cod_order_alerts_at_checkout_even_with_a_gateway(wired, monkeypatch):
    # Nothing to wait for: the shop collects at the door.
    session, sent, _ = wired
    monkeypatch.setattr(ons, "_gateway_enabled", AsyncMock(return_value=True))
    await ons.notify_new_web_order(session, _store(), _sale(payment_method="cod"))
    assert sent == ["919947885883"]


@pytest.mark.asyncio
async def test_manual_upi_store_still_gets_the_old_promise(wired, monkeypatch):
    session, _, api = wired
    bodies: list[str] = []

    async def _capture(to, text, **kwargs):
        bodies.append(text)

    api.send_text = _capture
    monkeypatch.setattr(ons, "_gateway_enabled", AsyncMock(return_value=False))
    await ons.notify_new_web_order(session, _store(), _sale())
    assert "says they've paid" in bodies[0]


@pytest.mark.asyncio
async def test_payment_problem_records_its_outcome(wired, monkeypatch):
    # It did not, unlike every other notifier - so an undelivered amount-mismatch
    # warning left no trace anywhere.
    session, _, _ = wired
    sale = _sale()
    await ons.notify_payment_problem(session, _store(), sale, "The amounts do not match.")
    assert sale.alert_sent_at is not None
    assert sale.alert_error is None


@pytest.mark.asyncio
async def test_payment_problem_records_a_failure(wired, monkeypatch):
    session, _, _ = wired
    sale = _sale()
    await ons.notify_payment_problem(
        session, _store(notification_phone=None), sale, "The amounts do not match."
    )
    assert sale.alert_error == "no notification number set"


@pytest.mark.asyncio
async def test_cod_order_is_told_to_collect_at_the_door(wired, monkeypatch):
    session, _, api = wired
    bodies: list[str] = []

    async def _capture(to, text, **kwargs):
        bodies.append(text)

    api.send_text = _capture
    monkeypatch.setattr(ons, "_gateway_enabled", AsyncMock(return_value=True))
    await ons.notify_new_web_order(session, _store(), _sale(payment_method="cod"))
    assert "PAY ON DELIVERY" in bodies[0]
    assert "Collect Rs 7.00 at the door" in bodies[0]


# ── Template delivery ─────────────────────────────────────────────────────────
#
# Templates exist because Meta only delivers a business-initiated free-form
# message inside a 24-hour window the recipient opened, and the recipient here
# is the shopkeeper, who never messages their own shop's number. The parameter
# order below must match what was approved in WhatsApp Manager exactly.


@pytest.fixture
def templated(wired, monkeypatch):
    """`wired`, with the template switch on and template sends captured."""
    session, _, api = wired
    calls: list[tuple] = []

    async def _send_template(to, name, body_params, language="en"):
        calls.append((to, name, body_params, language))

    async def _send_text(to, text, **kwargs):
        calls.append(("TEXT", to, text))

    api.send_template = _send_template
    api.send_text = _send_text
    monkeypatch.setattr(ons.settings, "whatsapp_use_templates", True)
    return session, calls


@pytest.mark.asyncio
async def test_payment_confirmed_sends_the_approved_template(templated, monkeypatch):
    session, calls = templated
    sale = _sale(payment_utr="418812345678")
    await ons.notify_payment_confirmed(session, _store(), sale)

    to, name, params, language = calls[0]
    assert to == "919947885883"
    assert name == "web_order_paid"
    assert language == "en"
    # id, amount, customer, address, reference - the approved order.
    assert params == [
        "54",
        "Rs 7.00",
        "Asha (9900000000)",
        "Padanilam",
        "418812345678",
    ]


@pytest.mark.asyncio
async def test_a_missing_reference_becomes_a_word_not_an_empty_parameter(templated):
    # Meta rejects an empty parameter, and unlike the free-form message a
    # template cannot simply leave the line out.
    session, calls = templated
    await ons.notify_payment_confirmed(session, _store(), _sale(payment_utr=None))
    assert calls[0][2][4] == "Not provided"


@pytest.mark.asyncio
async def test_new_order_sends_its_template(templated, monkeypatch):
    session, calls = templated
    monkeypatch.setattr(ons, "_gateway_enabled", AsyncMock(return_value=False))
    await ons.notify_new_web_order(session, _store(), _sale())
    to, name, params, _ = calls[0]
    assert name == "new_web_order"
    assert len(params) == 5
    assert params[0] == "54"


@pytest.mark.asyncio
async def test_a_template_goes_to_both_numbers(templated):
    session, calls = templated
    store = _store(notification_phone="9947885883", notification_phone_2="9900000000")
    await ons.notify_payment_confirmed(session, store, _sale())
    assert [c[0] for c in calls] == ["919947885883", "919900000000"]


@pytest.mark.asyncio
async def test_the_switch_off_still_sends_free_form(wired, monkeypatch):
    # The rollback: turning the setting off reverts with no other change.
    session, _, api = wired
    calls: list[tuple] = []

    async def _send_template(to, name, body_params, language="en"):
        calls.append(("TEMPLATE", to))

    async def _send_text(to, text, **kwargs):
        calls.append(("TEXT", to))

    api.send_template = _send_template
    api.send_text = _send_text
    monkeypatch.setattr(ons.settings, "whatsapp_use_templates", False)
    await ons.notify_payment_confirmed(session, _store(), _sale())
    assert calls == [("TEXT", "919947885883")]


@pytest.mark.asyncio
async def test_alerts_without_a_template_stay_free_form_even_when_on(templated):
    # payment_problem and payment_claimed have no approved template, so they
    # must not try to send one and fail.
    session, calls = templated
    await ons.notify_payment_problem(session, _store(), _sale(), "Amounts differ.")
    assert calls[0][0] == "TEXT"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Asha", "Asha"),
        ("  Asha  ", "Asha"),
        ("line one\nline two", "line one line two"),  # newlines are rejected by Meta
        ("tab\there", "tab here"),
        ("many     spaces", "many spaces"),
        ("", "Not given"),
        (None, "Not given"),
    ],
)
def test_parameter_sanitising(raw, expected):
    assert ons._param(raw) == expected


# ── The message id Meta returns ───────────────────────────────────────────────
#
# Meta reports a message's real fate - delivered, read, failed - later, keyed
# only by this id. Without storing it, "we sent something" is all we can ever
# say, which is what left us guessing at a dashboard counter for an afternoon.


@pytest.fixture
def with_ids(wired):
    """`wired`, but the send returns a realistic Cloud API response."""
    session, sent, api = wired

    async def _send_text(to, text, **kwargs):
        sent.append(to)
        return {"messages": [{"id": f"wamid.FOR-{to}", "message_status": "accepted"}]}

    api.send_text = _send_text
    return session, sent, api


@pytest.mark.asyncio
async def test_the_message_id_is_captured(with_ids):
    session, _, _ = with_ids
    result = await ons._send_to_shopkeeper(session, _store(), "hello")
    assert result.message_ids == ["wamid.FOR-919947885883"]


@pytest.mark.asyncio
async def test_both_numbers_ids_are_kept(with_ids):
    # Either delivery report must be matchable back to the order.
    session, _, _ = with_ids
    store = _store(notification_phone="9947885883", notification_phone_2="9900000000")
    result = await ons._send_to_shopkeeper(session, store, "hello")
    assert result.message_ids == ["wamid.FOR-919947885883", "wamid.FOR-919900000000"]


@pytest.mark.asyncio
async def test_the_id_is_stored_on_the_order(with_ids, monkeypatch):
    session, _, _ = with_ids
    monkeypatch.setattr(ons, "_gateway_enabled", AsyncMock(return_value=False))
    sale = _sale()
    await ons.notify_new_web_order(session, _store(), sale)
    assert sale.alert_message_id == "wamid.FOR-919947885883"


@pytest.mark.asyncio
async def test_two_ids_are_comma_joined_on_the_order(with_ids, monkeypatch):
    session, _, _ = with_ids
    monkeypatch.setattr(ons, "_gateway_enabled", AsyncMock(return_value=False))
    sale = _sale()
    store = _store(notification_phone="9947885883", notification_phone_2="9900000000")
    await ons.notify_new_web_order(session, store, sale)
    assert sale.alert_message_id == "wamid.FOR-919947885883,wamid.FOR-919900000000"


@pytest.mark.asyncio
async def test_no_id_when_nothing_was_sent(wired, monkeypatch):
    session, _, _ = wired
    monkeypatch.setattr(ons, "_gateway_enabled", AsyncMock(return_value=False))
    sale = _sale()
    await ons.notify_new_web_order(session, _store(notification_phone=None), sale)
    assert sale.alert_message_id is None
    assert sale.alert_error == "no notification number set"


@pytest.mark.parametrize(
    "response",
    [None, {}, {"messages": []}, {"messages": [{}]}, "not-a-dict"],
)
def test_a_response_without_an_id_is_tolerated(response):
    # Mock mode returns a different shape, and Meta could change theirs.
    assert ons._message_id(response) is None
