"""The money page: the parts where a wrong answer would be believed.

A reconciliation page is trusted or it is useless, so these tests concentrate
on the places where a plausible-looking wrong number could get onto the screen:
amount coercion, Cashfree's two different ways of saying "nothing here", the
order-id to sale-id mapping that crosses a tenant boundary, and the inference
of whether money has actually been banked.

There is no database in this suite, so everything here is either a pure
function or a MagicMock, matching tests/test_payment_gateway.py.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import money_service as ms

# The literal body returned by GET /pg/orders/gos-4-56/settlements on the live
# account on 2026-12-02, for a real Rs 7 payment that had not yet settled.
# Kept verbatim: it is the only sample of the unsettled shape we have, and the
# empty strings in it are exactly what the normaliser exists to handle.
LIVE_UNSETTLED = {
    "order_details": {
        "order_amount": 7.0,
        "order_currency": "INR",
        "order_id": "gos-4-56",
        "order_tags": None,
    },
    "payment_details": {
        "cf_payment_id": "7144261453",
        "payment_amount": 7.0,
        "payment_time": "2026-12-01T13:26:35+05:30",
        "pg_service_charge": 0.0,
        "pg_service_tax": 0.0,
        "settlement_amount": 7.0,
    },
    "settlement_details": {
        "cf_settlement_id": None,
        "settlement_initiated_on": None,
        "settlement_processed_on": None,
        "settlement_type": "",
        "settlement_utr": None,
        "status": "",
        "status_description": "",
    },
}


def _sale(**overrides):
    """A Sale stand-in with every attribute this module reads set explicitly.

    MagicMock auto-creates attributes as truthy Mocks, so an unset field would
    make a test pass for the wrong reason - e.g. `gateway_payment_id` would be
    truthy and every order would look gateway-confirmed.
    """
    sale = MagicMock()
    sale.id = 56
    sale.sale_date = date(2026, 12, 1)
    sale.customer_name = "A Customer"
    sale.payment_method = "upi"
    sale.payment_status = "paid"
    sale.total_amount = Decimal("7.00")
    sale.payment_utr = None
    sale.gateway_payment_id = "7144261453"
    sale.gateway_order_id = "gos-4-56"
    sale.delivery_status = "pending"
    for key, value in overrides.items():
        setattr(sale, key, value)
    return sale


# ── mapping a Cashfree order id back to our sale ─────────────────────────────


def test_our_order_id_maps_to_the_sale():
    assert ms.sale_id_from_order_id("gos-4-57", 4) == 57


def test_another_store_s_order_is_refused():
    # Tenancy here is manual. Attributing store 9's money to store 4 would be
    # the worst bug this page could have, so it is pinned.
    assert ms.sale_id_from_order_id("gos-9-57", 4) is None


@pytest.mark.parametrize(
    "order_id",
    ["", "gos-4", "gos-4-57-extra", "xyz-4-57", "gos-four-57", "gos-4-fifty", None, 4],
)
def test_anything_else_maps_to_nothing(order_id):
    assert ms.sale_id_from_order_id(order_id, 4) is None


# ── amounts ──────────────────────────────────────────────────────────────────


def test_a_json_number_becomes_an_exact_decimal():
    # Cashfree sends 7.0 as a JSON float. Decimal(7.1) direct from a float
    # carries binary error, and these amounts are compared for equality.
    assert ms.money(7.0) == Decimal("7.00")
    assert ms.money(7.1) == Decimal("7.10")
    assert ms.money("1234.56") == Decimal("1234.56")


def test_a_missing_or_unusable_amount_is_none_not_zero():
    # None must not become 0.00: "we do not know" and "nothing" are different
    # answers on a money page.
    for value in [None, "", "abc", {}, [], True, False]:
        assert ms.money(value) is None, value


# ── Cashfree's two ways of saying "nothing" ──────────────────────────────────


def test_an_empty_string_means_absent():
    # Verified live: an unsettled order returns status "" and
    # cf_settlement_id null in the same object.
    assert ms.text("") is None
    assert ms.text("   ") is None
    assert ms.text(None) is None
    assert ms.text("  SUCCESS ") == "SUCCESS"


def test_timestamps_parse_with_their_offset():
    parsed = ms.when("2026-12-01T13:26:35+05:30")
    assert parsed is not None and parsed.hour == 13
    assert ms.when("") is None
    assert ms.when("not a date") is None


# ── the live payload ─────────────────────────────────────────────────────────


def test_the_real_unsettled_payload_reads_as_paid_but_not_settled():
    facts = ms.facts_from_order_settlement(LIVE_UNSETTLED)
    assert facts["order_amount"] == Decimal("7.00")
    assert facts["paid_amount"] == Decimal("7.00")
    assert facts["fees"] == Decimal("0.00")
    assert facts["settlement_status"] is None
    assert facts["settlement_utr"] is None
    assert facts["settled_on"] is None


def test_a_settled_order_carries_its_utr_and_fee():
    payload = {
        "order_details": {"order_amount": 500.0},
        "payment_details": {
            "payment_amount": 500.0,
            "pg_service_charge": 8.0,
            "pg_service_tax": 1.44,
            "settlement_amount": 490.56,
        },
        "settlement_details": {
            "cf_settlement_id": "12345",
            "status": "SUCCESS",
            "settlement_utr": "CF2026120400112",
            "settlement_processed_on": "2026-12-04T11:00:00+05:30",
        },
    }
    facts = ms.facts_from_order_settlement(payload)
    assert facts["fees"] == Decimal("9.44")
    assert facts["net"] == Decimal("490.56")
    assert facts["settlement_utr"] == "CF2026120400112"
    assert facts["settlement_status"] == "SUCCESS"


# ── recon rows ───────────────────────────────────────────────────────────────


def _recon_row(settlement_date):
    return {
        "order_details": {"order_id": "gos-4-56", "order_amount": 7.0},
        "payment_details": {"payment_amount": 7.0},
        "event_details": {
            "event_type": "PAYMENT",
            "sale_type": "CREDIT",
            "event_settlement_amount": 7.0,
        },
        "settlement_details": {
            "cf_settlement_id": "900",
            "settlement_utr": "UTR900",
            "settlement_date": settlement_date,
            "service_charge": 0.0,
            "service_tax": 0.0,
        },
    }


def test_a_settlement_with_no_processed_date_is_not_reported_as_banked():
    # A batch that has been initiated already has an id, so keying "settled"
    # off the id would show money as banked while it is still in flight.
    facts = ms.facts_from_recon_row(_recon_row(None))
    assert facts["settlement_status"] == "PENDING"
    assert facts["settled_on"] is None


def test_a_processed_settlement_is_reported_as_banked():
    facts = ms.facts_from_recon_row(_recon_row("2026-12-04T11:00:00+05:30"))
    assert facts["settlement_status"] == "SUCCESS"
    assert facts["settled_on"] is not None
    assert facts["event_type"] == "PAYMENT"


# ── what the shopkeeper is told ──────────────────────────────────────────────


def test_a_matching_payment_is_not_an_issue():
    assert ms.describe_issue(Decimal("7.00"), {"paid_amount": Decimal("7.00")}) is None


def test_an_unsettled_payment_is_not_an_issue():
    # Waiting for T+2 is normal. Flagging it would teach the shop to ignore
    # the tile that matters.
    assert ms.describe_issue(Decimal("7.00"), {"paid_amount": Decimal("7.00")}) is None
    assert ms.describe_issue(Decimal("7.00"), None) is None
    assert ms.describe_issue(Decimal("7.00"), {}) is None


def test_a_short_payment_is_described_in_rupees():
    issue = ms.describe_issue(Decimal("500.00"), {"paid_amount": Decimal("480.00")})
    assert issue is not None
    assert "480.00" in issue and "500.00" in issue


def test_an_overpayment_is_also_flagged():
    assert ms.describe_issue(Decimal("500.00"), {"paid_amount": Decimal("520.00")}) is not None


@pytest.mark.parametrize(
    ("sale_kwargs", "facts", "expected"),
    [
        ({"payment_method": "cod"}, None, "cash on delivery"),
        ({"payment_method": "COD"}, None, "cash on delivery"),
        ({}, {"settlement_status": "SUCCESS"}, "settled"),
        ({}, {"settlement_status": "PENDING_WITH_BANK"}, "settling"),
        ({}, None, "awaiting settlement"),
        ({"payment_status": "pending"}, None, "not paid"),
        ({"payment_status": "failed"}, None, "not paid"),
    ],
)
def test_settlement_state_reads_as_one_plain_phrase(sale_kwargs, facts, expected):
    assert ms.settlement_state(_sale(**sale_kwargs), facts) == expected


# ── settlement batches ───────────────────────────────────────────────────────


def test_a_batch_sums_all_four_charges_into_one_fee():
    row = ms.settlement_batch_row(
        {
            "cf_settlement_id": "900",
            "status": "SUCCESS",
            "settlement_utr": "UTR900",
            "payment_amount": 1000.0,
            "amount_settled": 900.0,
            "adjustment": -100.0,
            "pg_service_charge": 8.0,
            "pg_service_tax": 1.44,
            "settlement_charge": 2.0,
            "settlement_tax": 0.36,
            "settlement_processed_on": "2026-12-04T11:00:00+05:30",
        }
    )
    assert row["fees"] == Decimal("11.80")
    assert row["amount_settled"] == Decimal("900.00")
    assert row["adjustment"] == Decimal("-100.00")


def test_a_batch_with_nothing_in_it_does_not_crash_or_invent_zeroes():
    row = ms.settlement_batch_row({})
    assert row["status"] == "UNKNOWN"
    assert row["amount_settled"] is None
    assert row["fees"] == Decimal("0.00")


# ── rows ─────────────────────────────────────────────────────────────────────


def test_a_row_is_only_gateway_confirmed_when_the_payment_actually_succeeded():
    # The failure branch of handle_payment_event also sets gateway_payment_id,
    # so its presence alone does not mean the money arrived.
    assert ms._row(_sale(), None)["gateway_confirmed"] is True
    assert ms._row(_sale(payment_status="failed"), None)["gateway_confirmed"] is False


def test_a_row_prefers_the_gateway_utr_over_the_one_the_customer_typed():
    row = ms._row(_sale(payment_utr="typed-by-customer"), {"settlement_utr": "UTR900"})
    assert row["settlement_utr"] == "UTR900"


def test_a_row_falls_back_to_the_customer_s_utr_when_the_gateway_has_none():
    row = ms._row(_sale(payment_utr="typed-by-customer"), None)
    assert row["settlement_utr"] == "typed-by-customer"


# ── the route ────────────────────────────────────────────────────────────────


def test_the_money_route_exists_and_requires_a_login():
    # 401 proves the route resolved and auth ran. 404 would mean it was never
    # mounted; 422 would mean another route swallowed it.
    response = TestClient(app).get("/api/v1/money/overview")
    assert response.status_code == 401


# ── cursor paging ────────────────────────────────────────────────────────────


class _FakeCashfree:
    """A CashfreeClient with its transport replaced, to drive the cursor loop."""

    def __init__(self, pages):
        self.pages = list(pages)
        self.calls: list[dict] = []

    async def _post(self, path, payload):
        self.calls.append(payload)
        return self.pages[len(self.calls) - 1]


def _client_with(pages):
    from app.integrations.cashfree.client import CashfreeClient

    client = CashfreeClient(app_id="x", secret_key="y", test_mode=True)
    fake = _FakeCashfree(pages)
    client._post = fake._post  # type: ignore[method-assign]
    return client, fake


WINDOW_START = datetime(2026, 11, 2, tzinfo=UTC)
WINDOW_END = datetime(2026, 12, 2, tzinfo=UTC)


async def test_paging_follows_the_cursor_and_stops_when_it_empties():
    client, fake = _client_with(
        [
            {"data": [{"a": 1}], "cursor": "next"},
            {"data": [{"a": 2}], "cursor": None},
        ]
    )
    rows = await client.reconcile(start=WINDOW_START, end=WINDOW_END)
    assert rows == [{"a": 1}, {"a": 2}]
    assert fake.calls[0]["pagination"]["cursor"] is None
    assert fake.calls[1]["pagination"]["cursor"] == "next"


async def test_paging_gives_up_at_the_cap_instead_of_looping_for_ever():
    # A cursor Cashfree never clears would otherwise hold the single worker
    # open indefinitely on a user-facing request.
    endless = [{"data": [{"a": 1}], "cursor": "same"}] * 50
    client, fake = _client_with(endless)
    rows = await client.reconcile(start=WINDOW_START, end=WINDOW_END, max_pages=3)
    assert len(fake.calls) == 3
    assert len(rows) == 3


async def test_paging_clamps_the_page_size_to_cashfree_s_limit():
    client, fake = _client_with([{"data": [], "cursor": None}])
    await client.list_settlements(start=WINDOW_START, end=WINDOW_END, limit=99999)
    assert fake.calls[0]["pagination"]["limit"] == 1000


async def test_a_page_that_is_not_a_list_is_ignored_rather_than_crashing():
    client, _ = _client_with([{"data": None, "cursor": None}])
    assert await client.reconcile(start=WINDOW_START, end=WINDOW_END) == []


async def test_the_two_endpoints_send_their_own_filter_names():
    client, fake = _client_with([{"data": [], "cursor": None}])
    await client.reconcile(start=WINDOW_START, end=WINDOW_END)
    assert set(fake.calls[0]["filters"]) == {
        "start_date_initiated_on",
        "end_date_initiated_on",
    }

    client, fake = _client_with([{"data": [], "cursor": None}])
    await client.list_settlements(start=WINDOW_START, end=WINDOW_END)
    assert set(fake.calls[0]["filters"]) == {"start_date", "end_date"}


def test_a_wide_range_is_split_into_windows_cashfree_will_accept():
    # Cashfree: "The max no. of days allow b/w startDateInitiatedOn and
    # endDateInitiatedOn is 30 for this report." A default 30-day page plus the
    # settlement lag exceeds that, so the un-chunked version 400s on the very
    # first real page load.
    from app.integrations.cashfree.client import MAX_RANGE_DAYS, _windows

    windows = _windows(datetime(2026, 9, 1, tzinfo=UTC), datetime(2026, 12, 8, tzinfo=UTC))
    assert len(windows) == 4
    assert all((b - a).days <= MAX_RANGE_DAYS for a, b in windows)
    # Contiguous and complete: no day may fall between two windows.
    assert windows[0][0] == datetime(2026, 9, 1, tzinfo=UTC)
    assert windows[-1][1] == datetime(2026, 12, 8, tzinfo=UTC)
    for (_, prev_end), (next_start, _) in zip(windows, windows[1:]):
        assert prev_end == next_start


def test_a_short_range_stays_a_single_call():
    from app.integrations.cashfree.client import _windows

    assert len(_windows(datetime(2026, 12, 1, tzinfo=UTC), datetime(2026, 12, 8, tzinfo=UTC))) == 1


def test_a_backwards_range_asks_cashfree_nothing():
    from app.integrations.cashfree.client import _windows

    assert _windows(datetime(2026, 12, 8, tzinfo=UTC), datetime(2026, 12, 1, tzinfo=UTC)) == []


# ── the service and the schema must agree ────────────────────────────────────


def test_a_row_validates_against_the_schema_it_is_sent_as():
    # The service builds plain dicts and the endpoint validates them into
    # MoneyOrderRow. A renamed or missing key is a 500 on the live page and
    # nothing else in this suite would catch it.
    from app.schemas.money import MoneyOrderRow

    facts = ms.facts_from_order_settlement(LIVE_UNSETTLED)
    row = MoneyOrderRow.model_validate(ms._row(_sale(), facts))
    assert row.sale_id == 56
    assert row.order_amount == Decimal("7.00")
    assert row.paid_amount == Decimal("7.00")
    # Known net, nothing banked: the pair that must not be conflated.
    assert row.net_amount == Decimal("7.00")
    assert row.settled_on is None


def test_the_overview_skeleton_validates_against_its_schema():
    from app.schemas.money import MoneyOverview

    # Exactly the dict money_overview returns when a store has no gateway -
    # the path a brand new tenant takes on their first visit.
    overview = {
        "start_date": date(2026, 11, 2),
        "end_date": date(2026, 12, 2),
        "cod_to_collect": Decimal("7.00"),
        "cod_to_collect_count": 1,
        "online_confirmed": Decimal("0.00"),
        "online_confirmed_count": 0,
        "awaiting_settlement": Decimal("0.00"),
        "awaiting_settlement_count": 0,
        "bank_credited": Decimal("0.00"),
        "bank_fees": Decimal("0.00"),
        "needs_attention_count": 0,
        "gateway_configured": False,
        "payments_enabled": False,
        "is_test_mode": False,
        "cashfree_error": None,
        "last_settlement": None,
        "orders": [ms._row(_sale(payment_method="cod", payment_status="pending"), None)],
        "settlements": [ms.settlement_batch_row({})],
    }
    parsed = MoneyOverview.model_validate(overview)
    assert parsed.gateway_configured is False
    assert parsed.orders[0].settlement_state == "cash on delivery"


def test_decimals_leave_as_strings_so_no_rupee_goes_through_a_float():
    from app.schemas.money import MoneyOrderRow

    row = MoneyOrderRow.model_validate(ms._row(_sale(), None))
    assert row.model_dump(mode="json")["order_amount"] == "7.00"
