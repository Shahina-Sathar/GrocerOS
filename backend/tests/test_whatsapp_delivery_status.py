"""Tests for Meta's delivery reports.

Meta's send response only ever says "accepted". What actually became of the
message - sent, delivered, read or failed - arrives later on the same webhook,
keyed by the message id. Those reports were being dropped, so an order alert
could be accepted by Meta, never reach the shop, and leave no trace anywhere.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services import whatsapp_webhook_service as wws


def _session(sale=None):
    session = MagicMock()
    result = MagicMock()
    result.scalars.return_value.first.return_value = sale
    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()
    return session


def _sale():
    sale = MagicMock()
    sale.id = 56
    sale.alert_error = None
    return sale


@pytest.mark.asyncio
async def test_a_failed_delivery_is_recorded_on_the_order():
    sale = _sale()
    session = _session(sale)
    await wws._handle_delivery_status(
        session,
        4,
        {
            "id": "wamid.ABC",
            "status": "failed",
            "errors": [{"code": 131047, "title": "Re-engagement message"}],
        },
    )
    assert "Re-engagement message" in sale.alert_error
    assert "131047" in sale.alert_error
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_a_failure_without_detail_still_records_something():
    sale = _sale()
    session = _session(sale)
    await wws._handle_delivery_status(session, 4, {"id": "wamid.ABC", "status": "failed"})
    assert sale.alert_error == "WhatsApp did not deliver: no reason given"


@pytest.mark.asyncio
@pytest.mark.parametrize("state", ["sent", "delivered", "read"])
async def test_a_successful_delivery_does_not_touch_the_order(state):
    sale = _sale()
    session = _session(sale)
    await wws._handle_delivery_status(session, 4, {"id": "wamid.ABC", "status": state})
    assert sale.alert_error is None
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_failure_for_an_unknown_message_is_ignored():
    # A reply to a customer, not an order alert - nothing to attach it to.
    session = _session(None)
    await wws._handle_delivery_status(session, 4, {"id": "wamid.XYZ", "status": "failed"})
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [{}, {"id": "wamid.ABC"}, {"status": "failed"}])
async def test_an_unusable_status_is_ignored(status):
    session = _session(_sale())
    await wws._handle_delivery_status(session, 4, status)
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_a_database_problem_never_escapes():
    # Raising here would make us return non-200, and Meta would retry the whole
    # payload including any real customer messages in it.
    sale = _sale()
    session = _session(sale)
    session.commit = AsyncMock(side_effect=RuntimeError("db gone"))
    await wws._handle_delivery_status(session, 4, {"id": "wamid.ABC", "status": "failed"})


@pytest.mark.asyncio
async def test_statuses_are_picked_out_of_a_webhook_payload(monkeypatch):
    seen = []

    async def _capture(session, store_id, status):
        seen.append(status)

    monkeypatch.setattr(wws, "_handle_delivery_status", _capture)
    payload = {
        "entry": [
            {"changes": [{"value": {"statuses": [{"id": "wamid.A", "status": "delivered"}]}}]}
        ]
    }
    await wws.handle_webhook_payload(_session(), 4, payload)
    assert seen == [{"id": "wamid.A", "status": "delivered"}]
