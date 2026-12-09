"""Where the shop's web money is, read straight from Cashfree.

Cashfree settles T+2, so money a customer pays on Monday reaches the bank on
Wednesday. Their dashboard answers "what did Cashfree pay out"; it cannot
answer "which of my orders was that, and did the amount match", and it knows
nothing at all about cash on delivery. This module answers both by putting our
order list beside Cashfree's settlement data.

**Nothing here is stored.** Cashfree is the system of record for money that
moved, and a copy in our database would be one more thing to get out of step
for no benefit the shopkeeper can see. The only persistence is a short
in-process cache so reloading the page does not re-ask Cashfree.

Two facts make the join free, and both were nearly missed:

- Our Cashfree order id is ``gos-{store_id}-{sale_id}``, so a settlement row
  names the sale it belongs to with no stored mapping.
- ``GET /pg/orders/{id}/settlements`` returns the order amount and the amount
  actually paid side by side, so a mismatch is visible without recording one.

The two Cashfree sources are not interchangeable, which is the main subtlety:

``reconcile()``   bulk, one call for everything **already settled**. Returns
                  nothing for a payment still awaiting settlement — confirmed
                  against the live account while two real payments sat unsettled.
``get_order_settlement()``  one call per order, and the only way to see an
                  order that has not settled yet. Capped, because it is per-order.
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.cashfree.client import CashfreeError
from app.models.sale import Sale
from app.services.payment_gateway_service import (
    ORDER_ID_PREFIX,
    build_client,
    get_payment_config,
)
from app.services.storefront_service import (
    COD_PAYMENT_METHOD,
    PAYMENT_STATUS_PAID,
    WEB_ORDER_SOURCE,
)

logger = logging.getLogger(__name__)

CENTS = Decimal("0.01")

# How many orders we will ask Cashfree about one at a time. Everything already
# settled arrives in one bulk call; this covers the rest. A shop with more than
# this many unsettled orders at once has a bigger problem than a stale tile,
# and an uncapped loop would hold the single worker open for one HTTP call per
# order.
MAX_PER_ORDER_LOOKUPS = 20
PER_ORDER_CONCURRENCY = 5

# Cashfree's own settlement states. Anything else is treated as unsettled.
SETTLED = "SUCCESS"
PENDING_STATES = ("PENDING", "PENDING_WITH_CASHFREE", "PENDING_WITH_BANK")

CACHE_TTL_SECONDS = 180
_cache: dict[tuple[int, date, date], tuple[float, dict[str, Any]]] = {}


# ── pure helpers, so the awkward parts are testable without a database ───────


def sale_id_from_order_id(order_id: object, store_id: int) -> int | None:
    """Recover our sale id from a Cashfree order id.

    ``gos-4-57`` is sale 57 of store 4. The store segment is checked rather
    than skipped: tenancy here is manual, and a row belonging to someone else's
    shop must be dropped, not silently attributed to this one.
    """
    if not isinstance(order_id, str):
        return None
    parts = order_id.split("-")
    if len(parts) != 3 or parts[0] != ORDER_ID_PREFIX:
        return None
    try:
        if int(parts[1]) != store_id:
            return None
        return int(parts[2])
    except ValueError:
        return None


def money(value: object) -> Decimal | None:
    """Cashfree sends amounts as JSON numbers; we do arithmetic in Decimal.

    Going through ``str`` is deliberate — ``Decimal(7.1)`` from a float carries
    the binary rounding error with it, and these numbers are compared against
    an order total for an exact match.
    """
    if value is None or isinstance(value, bool):
        return None
    try:
        return Decimal(str(value)).quantize(CENTS)
    except (InvalidOperation, ValueError, TypeError):
        return None


def text(value: object) -> str | None:
    """An absent value from Cashfree is sometimes null and sometimes ``""``.

    Verified on the live account: an unsettled order returns
    ``"status": ""`` and ``"cf_settlement_id": null`` in the same object. Both
    mean "not settled", so both must become None or the page would show a
    settlement with a blank status.
    """
    if value is None:
        return None
    out = str(value).strip()
    return out or None


def when(value: object) -> datetime | None:
    """Parse a Cashfree timestamp, e.g. ``2026-12-01T13:26:35+05:30``."""
    raw = text(value)
    if raw is None:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def _sum(values: Iterable[Decimal | None]) -> Decimal:
    total = Decimal("0.00")
    for value in values:
        if value is not None:
            total += value
    return total.quantize(CENTS)


def facts_from_order_settlement(payload: dict[str, Any]) -> dict[str, Any]:
    """Normalise ``GET /pg/orders/{id}/settlements`` into our flat shape."""
    order = payload.get("order_details") or {}
    payment = payload.get("payment_details") or {}
    settlement = payload.get("settlement_details") or {}
    return {
        "order_amount": money(order.get("order_amount")),
        "paid_amount": money(payment.get("payment_amount")),
        "fees": _sum(
            [money(payment.get("pg_service_charge")), money(payment.get("pg_service_tax"))]
        ),
        "net": money(payment.get("settlement_amount")),
        "settlement_status": text(settlement.get("status")),
        "settlement_utr": text(settlement.get("settlement_utr")),
        "cf_settlement_id": text(settlement.get("cf_settlement_id")),
        "settled_on": when(settlement.get("settlement_processed_on")),
    }


def facts_from_recon_row(row: dict[str, Any]) -> dict[str, Any]:
    """Normalise one ``POST /pg/settlement/recon`` event into the same shape.

    Recon is event-level: a single order can produce a PAYMENT row and, later,
    a REFUND or CHARGEBACK row in a different batch. ``event_type`` is carried
    through so the caller can keep them apart instead of letting a refund look
    like a second payment.
    """
    order = row.get("order_details") or {}
    payment = row.get("payment_details") or {}
    settlement = row.get("settlement_details") or {}
    event = row.get("event_details") or {}
    # Recon carries no settlement status field, so it has to be inferred - and
    # the honest inference is the processed date, not the presence of a
    # settlement id. A batch that has been initiated but not yet processed
    # already has an id, so keying off the id would report money as banked
    # while it is still in flight. That is the one lie this page must not tell.
    processed_on = when(settlement.get("settlement_date"))
    return {
        "order_amount": money(order.get("order_amount")),
        "paid_amount": money(payment.get("payment_amount")),
        "fees": _sum(
            [money(settlement.get("service_charge")), money(settlement.get("service_tax"))]
        ),
        "net": money(event.get("event_settlement_amount")),
        "settlement_status": SETTLED if processed_on else "PENDING",
        "settlement_utr": text(settlement.get("settlement_utr")),
        "cf_settlement_id": text(settlement.get("cf_settlement_id")),
        "settled_on": processed_on,
        "event_type": text(event.get("event_type")),
        "sale_type": text(event.get("sale_type")),
    }


def settlement_batch_row(row: dict[str, Any]) -> dict[str, Any]:
    """Normalise one settlement batch — a single credit into the bank."""
    fees = _sum(
        [
            money(row.get("pg_service_charge")),
            money(row.get("pg_service_tax")),
            money(row.get("settlement_charge")),
            money(row.get("settlement_tax")),
        ]
    )
    return {
        "cf_settlement_id": text(row.get("cf_settlement_id")),
        "status": text(row.get("status")) or "UNKNOWN",
        "settlement_utr": text(row.get("settlement_utr")),
        "gross_amount": money(row.get("payment_amount")),
        "amount_settled": money(row.get("amount_settled")),
        "adjustment": money(row.get("adjustment")),
        "fees": fees,
        "settled_on": when(row.get("settlement_processed_on")),
        "initiated_on": when(row.get("settlement_initiated_on")),
    }


def describe_issue(order_amount: Decimal, facts: dict[str, Any] | None) -> str | None:
    """The shopkeeper-facing sentence for an order whose money looks wrong.

    Only an amount difference counts. A payment that simply has not settled is
    not a problem, and calling it one would train the shop to ignore the tile.
    """
    if not facts:
        return None
    paid = facts.get("paid_amount")
    if paid is None or paid == order_amount:
        return None
    return f"Rs {paid} was paid against an order for Rs {order_amount}"


def settlement_state(sale: Sale, facts: dict[str, Any] | None) -> str:
    """One word for where this order's money has got to."""
    if (sale.payment_method or "").lower() == COD_PAYMENT_METHOD:
        return "cash on delivery"
    status = (facts or {}).get("settlement_status")
    if status == SETTLED:
        return "settled"
    if status in PENDING_STATES:
        return "settling"
    if sale.payment_status == PAYMENT_STATUS_PAID:
        return "awaiting settlement"
    return "not paid"


# ── the read ─────────────────────────────────────────────────────────────────


async def _web_orders(session: AsyncSession, store_id: int, start: date, end: date) -> list[Sale]:
    result = await session.execute(
        select(Sale)
        .where(
            Sale.store_id == store_id,
            Sale.order_source == WEB_ORDER_SOURCE,
            Sale.sale_date >= start,
            Sale.sale_date <= end,
        )
        .order_by(Sale.sale_date.desc(), Sale.id.desc())
    )
    return list(result.scalars().all())


async def _lookup_each(client: Any, order_ids: list[str]) -> dict[str, dict[str, Any]]:
    """Ask Cashfree about orders the bulk call did not cover.

    Run with a small amount of concurrency: sequentially this is one round trip
    per order on a single worker, and the page would visibly hang. One order
    failing must not lose the others, so each result is taken on its own.
    """
    semaphore = asyncio.Semaphore(PER_ORDER_CONCURRENCY)

    async def one(order_id: str) -> tuple[str, dict[str, Any] | None]:
        async with semaphore:
            try:
                return order_id, facts_from_order_settlement(
                    await client.get_order_settlement(order_id)
                )
            except CashfreeError:
                # Expected for an order the customer abandoned before paying:
                # Cashfree has no settlement view of it. Not worth a warning.
                logger.debug("No Cashfree settlement view for %s", order_id)
                return order_id, None

    pairs = await asyncio.gather(*(one(order_id) for order_id in order_ids))
    return {order_id: facts for order_id, facts in pairs if facts is not None}


async def money_overview(
    session: AsyncSession,
    store_id: int,
    start: date,
    end: date,
) -> dict[str, Any]:
    """Everything the money page shows, for one store and one date range."""
    sales = await _web_orders(session, store_id, start, end)

    cod_due = [
        sale
        for sale in sales
        if (sale.payment_method or "").lower() == COD_PAYMENT_METHOD
        and sale.payment_status != PAYMENT_STATUS_PAID
        and sale.delivery_status != "cancelled"
    ]

    overview: dict[str, Any] = {
        "start_date": start,
        "end_date": end,
        "cod_to_collect": _sum(Decimal(s.total_amount) for s in cod_due),
        "cod_to_collect_count": len(cod_due),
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
        "orders": [],
        "settlements": [],
    }

    config = await get_payment_config(session, store_id)
    if config is None:
        # A shop with no gateway still has COD, and must get a working page
        # rather than an error. Every new tenant starts here.
        overview["orders"] = [_row(sale, None) for sale in sales]
        return overview

    overview["gateway_configured"] = True
    overview["payments_enabled"] = config.is_payments_enabled
    overview["is_test_mode"] = config.is_test_mode

    facts_by_sale: dict[int, dict[str, Any]] = {}
    try:
        client = build_client(config)
        window_start = datetime.combine(start, datetime.min.time(), tzinfo=UTC)
        # Settlement of an order placed at the end of the range happens after
        # it, so the settlement window runs past the order window - otherwise
        # the most recent orders would never show as settled.
        window_end = datetime.combine(end, datetime.max.time(), tzinfo=UTC) + timedelta(days=7)

        for row in await client.reconcile(start=window_start, end=window_end):
            order_id = (row.get("order_details") or {}).get("order_id")
            sale_id = sale_id_from_order_id(order_id, store_id)
            if sale_id is None:
                continue
            facts = facts_from_recon_row(row)
            # A refund or chargeback is a separate event against the same
            # order. Keep the payment as the order's state and never let a
            # later DEBIT row overwrite it.
            if facts.get("event_type") not in (None, "PAYMENT") and sale_id in facts_by_sale:
                facts_by_sale[sale_id]["refunded"] = True
                continue
            facts_by_sale[sale_id] = facts

        unresolved = [
            sale
            for sale in sales
            if sale.gateway_order_id and sale.id not in facts_by_sale
        ][:MAX_PER_ORDER_LOOKUPS]
        if unresolved:
            by_order_id = {sale.gateway_order_id: sale.id for sale in unresolved}
            for order_id, facts in (await _lookup_each(client, list(by_order_id))).items():
                facts_by_sale[by_order_id[order_id]] = facts

        batches = [
            settlement_batch_row(row)
            for row in await client.list_settlements(start=window_start, end=window_end)
        ]
        settled_batches = [b for b in batches if b["status"] == SETTLED]
        overview["settlements"] = batches
        overview["bank_credited"] = _sum(b["amount_settled"] for b in settled_batches)
        overview["bank_fees"] = _sum(b["fees"] for b in settled_batches)
        dated = [b for b in settled_batches if b["settled_on"]]
        if dated:
            overview["last_settlement"] = max(dated, key=lambda b: b["settled_on"])
    except CashfreeError as exc:
        # The page must still render. A shop that cannot see its COD position
        # because Cashfree is down is worse off than one told plainly that the
        # settlement figures are missing.
        logger.warning("Could not read settlements for store %s: %s", store_id, exc)
        overview["cashfree_error"] = "Could not reach Cashfree, so settlement figures are missing"

    rows = [_row(sale, facts_by_sale.get(sale.id)) for sale in sales]
    overview["orders"] = rows

    confirmed = [r for r in rows if r["gateway_confirmed"]]
    overview["online_confirmed"] = _sum(r["order_amount"] for r in confirmed)
    overview["online_confirmed_count"] = len(confirmed)
    awaiting = [r for r in confirmed if r["settlement_state"] != "settled"]
    overview["awaiting_settlement"] = _sum(r["order_amount"] for r in awaiting)
    overview["awaiting_settlement_count"] = len(awaiting)
    overview["needs_attention_count"] = sum(1 for r in rows if r["issue"])
    return overview


def _row(sale: Sale, facts: dict[str, Any] | None) -> dict[str, Any]:
    order_amount = Decimal(sale.total_amount).quantize(CENTS)
    facts = facts or {}
    return {
        "sale_id": sale.id,
        "sale_date": sale.sale_date,
        "customer_name": sale.customer_name,
        "payment_method": sale.payment_method,
        "payment_status": sale.payment_status,
        "order_amount": order_amount,
        "paid_amount": facts.get("paid_amount"),
        "gateway_confirmed": bool(
            sale.payment_status == PAYMENT_STATUS_PAID and sale.gateway_payment_id
        ),
        "settlement_state": settlement_state(sale, facts),
        "settlement_utr": facts.get("settlement_utr") or sale.payment_utr,
        "net_amount": facts.get("net"),
        "fees": facts.get("fees"),
        "settled_on": facts.get("settled_on"),
        "refunded": bool(facts.get("refunded")),
        "issue": describe_issue(order_amount, facts),
    }


# ── cache ────────────────────────────────────────────────────────────────────


async def cached_money_overview(
    session: AsyncSession,
    store_id: int,
    start: date,
    end: date,
    *,
    refresh: bool = False,
) -> dict[str, Any]:
    """`money_overview` with a short memory, because it calls someone else.

    A page reload should not re-ask Cashfree. One uvicorn worker, so a plain
    dict is the whole mechanism — Redis for this would be a second thing to
    run on a 1GB box for no gain.
    """
    key = (store_id, start, end)
    now = time.monotonic()
    if not refresh:
        hit = _cache.get(key)
        if hit and now - hit[0] < CACHE_TTL_SECONDS:
            return hit[1]

    overview = await money_overview(session, store_id, start, end)

    # Never cache a failure: the next load should try Cashfree again rather
    # than repeat an error for three minutes.
    if overview.get("cashfree_error") is None:
        _cache[key] = (now, overview)
        for stale in [k for k, (at, _) in _cache.items() if now - at > CACHE_TTL_SECONDS]:
            _cache.pop(stale, None)
    return overview
