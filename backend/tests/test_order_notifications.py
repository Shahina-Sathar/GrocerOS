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
    error = await ons._send_to_shopkeeper(session, store, "hello")
    assert sent == ["919947885883", "919900000000"]
    assert error is None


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
    error = await ons._send_to_shopkeeper(session, store, "hello")
    assert sent == ["919900000000"]
    # Someone was told, so this is not recorded as a failure on the order.
    assert error is None


@pytest.mark.asyncio
async def test_every_number_failing_is_reported(wired):
    session, _, api = wired

    async def _always_fails(to, text, **kwargs):
        raise RuntimeError("Meta said no")

    api.send_text = _always_fails
    store = _store(notification_phone="9947885883", notification_phone_2="9900000000")
    error = await ons._send_to_shopkeeper(session, store, "hello")
    assert error is not None
    assert "919947885883" in error


@pytest.mark.asyncio
async def test_no_number_configured_is_reported_not_silent(wired):
    session, sent, _ = wired
    error = await ons._send_to_shopkeeper(session, _store(notification_phone=None), "hello")
    assert sent == []
    assert error == "no notification number set"


@pytest.mark.asyncio
async def test_whatsapp_disabled_is_reported_not_silent(monkeypatch, wired):
    session, sent, _ = wired
    result = MagicMock()
    result.scalar_one_or_none.return_value = MagicMock(is_whatsapp_enabled=False)
    session.execute = AsyncMock(return_value=result)
    error = await ons._send_to_shopkeeper(session, _store(), "hello")
    assert sent == []
    assert error == "WhatsApp not enabled for this store"


# ── The outcome is recorded on the order ──────────────────────────────────────


@pytest.mark.asyncio
async def test_a_delivered_alert_is_stamped_without_an_error(wired, monkeypatch):
    session, _, _ = wired
    monkeypatch.setattr(ons, "_gateway_enabled", AsyncMock(return_value=True))
    sale = _sale()
    await ons.notify_new_web_order(session, _store(), sale)
    assert sale.alert_sent_at is not None
    assert sale.alert_error is None


@pytest.mark.asyncio
async def test_a_dropped_alert_is_recorded_on_the_order(wired, monkeypatch):
    # Without this the shop has no way to learn the alert never arrived.
    session, _, _ = wired
    monkeypatch.setattr(ons, "_gateway_enabled", AsyncMock(return_value=True))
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
async def test_gateway_store_is_not_promised_a_customer_claim(wired, monkeypatch):
    # The old wording promised "when the customer says they've paid", which the
    # gateway path never sends.
    session, _, api = wired
    bodies: list[str] = []

    async def _capture(to, text, **kwargs):
        bodies.append(text)

    api.send_text = _capture
    monkeypatch.setattr(ons, "_gateway_enabled", AsyncMock(return_value=True))
    await ons.notify_new_web_order(session, _store(), _sale())
    assert "says they've paid" not in bodies[0]
    assert "payment is confirmed" in bodies[0]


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
