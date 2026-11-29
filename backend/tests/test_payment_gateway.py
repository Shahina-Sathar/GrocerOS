"""Tests for the Cashfree payment gateway integration.

The webhook is the part that matters most: it is unauthenticated by design, and
a payload it believes marks an order paid. So the signature check, the replay
window, idempotency and the amount comparison each get their own test.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.integrations.cashfree.client import (
    MIN_ORDER_AMOUNT,
    CashfreeClient,
    CashfreeError,
)
from app.integrations.cashfree.webhook import (
    PAYMENT_SUCCESS,
    parse_payment_event,
    signature_is_valid,
    timestamp_is_fresh,
)
from app.services import order_notification_service as ons
from app.services import payment_gateway_service as pgs

SECRET = "cashfree-test-secret"


def _body(
    *,
    order_id: str = "gos-4-38",
    payment_id: str = "cfpay_1",
    amount: float = 7.00,
    event: str = PAYMENT_SUCCESS,
) -> bytes:
    return json.dumps(
        {
            "type": event,
            "data": {
                "order": {"order_id": order_id, "order_amount": amount},
                "payment": {
                    "cf_payment_id": payment_id,
                    "payment_status": "SUCCESS",
                    "payment_amount": amount,
                    "bank_reference": "418812345678",
                },
            },
        }
    ).encode()


def _sign(raw: bytes, timestamp: str, secret: str = SECRET) -> str:
    return base64.b64encode(
        hmac.new(secret.encode(), (timestamp + raw.decode()).encode(), hashlib.sha256).digest()
    ).decode()


# ── Signature verification ────────────────────────────────────────────────────


def test_accepts_a_correct_signature():
    raw, ts = _body(), str(int(time.time()))
    assert signature_is_valid(raw, ts, _sign(raw, ts), SECRET) is True


def test_rejects_a_tampered_body():
    raw, ts = _body(), str(int(time.time()))
    signature = _sign(raw, ts)
    tampered = _body(amount=70000.00)
    assert signature_is_valid(tampered, ts, signature, SECRET) is False


def test_rejects_the_wrong_secret():
    raw, ts = _body(), str(int(time.time()))
    assert signature_is_valid(raw, ts, _sign(raw, ts, "other-secret"), SECRET) is False


def test_rejects_a_reused_signature_under_a_different_timestamp():
    # The timestamp is part of the signed string, so moving it must invalidate.
    raw = _body()
    signature = _sign(raw, "1700000000")
    assert signature_is_valid(raw, "1700000001", signature, SECRET) is False


@pytest.mark.parametrize(
    ("timestamp", "signature", "secret"),
    [
        (None, "sig", SECRET),
        ("1700000000", None, SECRET),
        ("1700000000", "sig", ""),
    ],
)
def test_rejects_missing_inputs(timestamp, signature, secret):
    assert signature_is_valid(_body(), timestamp, signature, secret) is False


def test_rejects_a_non_ascii_signature_without_raising():
    raw, ts = _body(), str(int(time.time()))
    assert signature_is_valid(raw, ts, "é" * 44, SECRET) is False


# ── Replay window ─────────────────────────────────────────────────────────────


def test_a_current_timestamp_is_fresh():
    assert timestamp_is_fresh(str(int(time.time()))) is True


def test_an_old_timestamp_is_stale():
    assert timestamp_is_fresh(str(int(time.time()) - 3600)) is False


def test_a_future_timestamp_is_stale():
    # Clock skew cuts both ways; a far-future stamp is just as suspect.
    assert timestamp_is_fresh(str(int(time.time()) + 3600)) is False


def test_millisecond_timestamps_are_tolerated():
    assert timestamp_is_fresh(str(int(time.time() * 1000))) is True


@pytest.mark.parametrize("value", [None, "", "not-a-number"])
def test_unusable_timestamps_are_stale(value):
    assert timestamp_is_fresh(value) is False


# ── Payload parsing ───────────────────────────────────────────────────────────


def test_parses_a_success_event():
    event = parse_payment_event(json.loads(_body()))
    assert event["order_id"] == "gos-4-38"
    assert event["payment_id"] == "cfpay_1"
    assert event["amount"] == Decimal("7.0")
    assert event["bank_reference"] == "418812345678"


def test_parses_a_numeric_payment_id_as_a_string():
    # Their docs show this quoted in one version and bare in another.
    payload = json.loads(_body())
    payload["data"]["payment"]["cf_payment_id"] = 1234567
    assert parse_payment_event(payload)["payment_id"] == "1234567"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"type": "SOME_OTHER_WEBHOOK", "data": {}},
        {"type": PAYMENT_SUCCESS},
        {"type": PAYMENT_SUCCESS, "data": "not-an-object"},
        {"type": PAYMENT_SUCCESS, "data": {"order": {}, "payment": {}}},
    ],
)
def test_unusable_payloads_parse_to_none(payload):
    assert parse_payment_event(payload) is None


# ── Applying the event ────────────────────────────────────────────────────────


def _sale(**overrides):
    sale = MagicMock()
    sale.id = 38
    sale.store_id = 4
    sale.total_amount = Decimal("7.00")
    sale.order_source = "web"
    sale.payment_status = "pending"
    sale.payment_utr = None
    sale.paid_at = None
    sale.gateway_payment_id = None
    for key, value in overrides.items():
        setattr(sale, key, value)
    return sale


def _session():
    """A session mock whose .get() is awaitable and yields a store."""
    session = MagicMock()
    session.get = AsyncMock(return_value=MagicMock(id=4))
    return session


@pytest.fixture
def applied(monkeypatch):
    """Capture what apply_payment_status was called with."""
    calls = []

    async def _apply(session, sale, payment_status):
        calls.append((sale, payment_status))
        sale.payment_status = payment_status
        return sale

    monkeypatch.setattr(pgs, "apply_payment_status", _apply)
    return calls


@pytest.fixture
def alerts(monkeypatch):
    """Capture the shopkeeper alerts, without sending anything.

    Patched on the notification module rather than on pgs, because
    handle_payment_event imports them inside the function to avoid a cycle -
    so the name it calls is resolved at call time, from there.
    """
    sent = []

    async def _confirmed(session, store, sale):
        sent.append(("confirmed", sale))

    async def _problem(session, store, sale, reason):
        sent.append(("problem", sale, reason))

    monkeypatch.setattr(ons, "notify_payment_confirmed", _confirmed)
    monkeypatch.setattr(ons, "notify_payment_problem", _problem)
    return sent


def _wire(monkeypatch, *, sale, already=False):
    monkeypatch.setattr(pgs, "_already_applied", AsyncMock(return_value=already))
    monkeypatch.setattr(pgs, "_find_sale_by_gateway_order", AsyncMock(return_value=sale))


@pytest.mark.asyncio
async def test_marks_the_sale_paid(monkeypatch, applied, alerts):
    sale = _sale()
    _wire(monkeypatch, sale=sale)
    outcome = await pgs.handle_payment_event(_session(), json.loads(_body()))
    assert "marked paid" in outcome
    assert applied == [(sale, "paid")]
    # The alert that authorises handing the order over - absent until now.
    assert alerts == [("confirmed", sale)]
    assert sale.gateway_payment_id == "cfpay_1"
    # The UTR the merchant would otherwise have keyed in by hand.
    assert sale.payment_utr == "418812345678"


@pytest.mark.asyncio
async def test_a_duplicate_delivery_is_ignored(monkeypatch, applied, alerts):
    # Cashfree delivers at least once, so the same success can arrive twice.
    _wire(monkeypatch, sale=_sale(), already=True)
    outcome = await pgs.handle_payment_event(_session(), json.loads(_body()))
    assert "already applied" in outcome
    assert applied == []


@pytest.mark.asyncio
async def test_an_unknown_order_is_ignored(monkeypatch, applied, alerts):
    _wire(monkeypatch, sale=None)
    outcome = await pgs.handle_payment_event(_session(), json.loads(_body()))
    assert "no sale for order" in outcome
    assert applied == []


@pytest.mark.asyncio
async def test_an_amount_mismatch_is_refused(monkeypatch, applied, alerts):
    # The whole point of re-reading the amount from our own record.
    _wire(monkeypatch, sale=_sale(total_amount=Decimal("700.00")))
    outcome = await pgs.handle_payment_event(_session(), json.loads(_body(amount=7.00)))
    assert "amount mismatch" in outcome
    assert applied == []
    # Security-relevant, so it must reach a person and not just a log file.
    assert alerts and alerts[0][0] == "problem"


@pytest.mark.asyncio
async def test_a_missing_amount_is_refused(monkeypatch, applied, alerts):
    payload = json.loads(_body())
    del payload["data"]["payment"]["payment_amount"]
    _wire(monkeypatch, sale=_sale())
    outcome = await pgs.handle_payment_event(_session(), payload)
    assert "amount mismatch" in outcome
    assert applied == []


@pytest.mark.asyncio
async def test_a_non_web_sale_is_ignored(monkeypatch, applied, alerts):
    _wire(monkeypatch, sale=_sale(order_source="pos"))
    outcome = await pgs.handle_payment_event(_session(), json.loads(_body()))
    assert "not a web order" in outcome
    assert applied == []


@pytest.mark.asyncio
async def test_a_failure_event_marks_the_sale_failed(monkeypatch, applied, alerts):
    sale = _sale()
    _wire(monkeypatch, sale=sale)
    outcome = await pgs.handle_payment_event(
        _session(), json.loads(_body(event="PAYMENT_FAILED_WEBHOOK"))
    )
    assert "marked failed" in outcome
    assert applied == [(sale, "failed")]
    assert alerts == [("problem", sale, "The customer's payment did not go through.")]


# ── Client guardrails ─────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_create_order_refuses_an_amount_below_the_gateway_minimum():
    client = CashfreeClient("app", "secret")
    with pytest.raises(CashfreeError, match="under"):
        await client.create_order(
            order_id="gos-4-1",
            amount=MIN_ORDER_AMOUNT - Decimal("0.01"),
            customer_id="cust1",
            customer_phone="9999999999",
        )


@pytest.mark.asyncio
async def test_create_order_refuses_an_over_long_url():
    client = CashfreeClient("app", "secret")
    with pytest.raises(CashfreeError, match="250"):
        await client.create_order(
            order_id="gos-4-1",
            amount=Decimal("7.00"),
            customer_id="cust1",
            customer_phone="9999999999",
            notify_url="https://example.com/" + "x" * 250,
        )


def test_sandbox_and_production_hit_different_hosts():
    assert "sandbox" in CashfreeClient("a", "b", test_mode=True).base_url
    assert "sandbox" not in CashfreeClient("a", "b", test_mode=False).base_url


def test_gateway_order_id_is_stable_and_within_cashfree_limits():
    sale = _sale()
    order_id = pgs.gateway_order_id(sale)
    assert order_id == "gos-4-38"
    assert 3 <= len(order_id) <= 45
    assert all(c.isalnum() or c in "-_" for c in order_id)
