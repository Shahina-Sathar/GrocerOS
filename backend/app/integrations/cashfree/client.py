"""Cashfree Payment Gateway client.

The only place that talks to Cashfree's HTTP API. No SQLAlchemy models here —
callers pass plain values and get plain dictionaries back, as in the Meta
catalog client.

Why an aggregator at all: Google Pay and PhonePe refuse `upi://pay` links to
ordinary merchant VPAs on policy grounds, whoever the merchant's bank is. A
registered aggregator originates the payment instead, and the apps accept it.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx

logger = logging.getLogger(__name__)

SANDBOX_BASE = "https://sandbox.cashfree.com"
PRODUCTION_BASE = "https://api.cashfree.com"

# Cashfree versions its API by date and requires the header on every call.
# Pinned deliberately: their docs default it, but an unpinned default would let
# a server-side change alter our request shape without a deploy.
API_VERSION = "2026-01-01"

# Their published limits. Checked here so a bad order fails with our message
# rather than an opaque 400 from them.
MIN_ORDER_AMOUNT = Decimal("1.00")
MAX_URL_LENGTH = 250

# Cashfree caps a page at 1000. The page cap is ours: a settlement listing is
# read on a user-facing request, and an unbounded cursor loop on a 1GB box with
# one worker is an outage waiting for a wide date range.
MAX_PAGE_SIZE = 1000
MAX_PAGES = 10

# Cashfree rejects a reconciliation range wider than this, so any longer span
# is asked for in instalments.
MAX_RANGE_DAYS = 30


def _iso(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _windows(start: datetime, end: datetime) -> list[tuple[datetime, datetime]]:
    """Cut a date range into pieces Cashfree will accept."""
    if end < start:
        return []
    out: list[tuple[datetime, datetime]] = []
    cursor = start
    while cursor < end:
        stop = min(cursor + timedelta(days=MAX_RANGE_DAYS), end)
        out.append((cursor, stop))
        cursor = stop
    return out or [(start, end)]


class CashfreeError(Exception):
    """A Cashfree API call failed, or returned something unusable."""


class CashfreeClient:
    def __init__(
        self,
        app_id: str,
        secret_key: str,
        *,
        test_mode: bool = True,
        timeout: float = 20.0,
    ) -> None:
        self.app_id = app_id
        self.secret_key = secret_key
        self.base_url = SANDBOX_BASE if test_mode else PRODUCTION_BASE
        self.timeout = timeout

    @property
    def _headers(self) -> dict[str, str]:
        return {
            "x-api-version": API_VERSION,
            "x-client-id": self.app_id,
            "x-client-secret": self.secret_key,
            "content-type": "application/json",
        }

    async def create_order(
        self,
        *,
        order_id: str,
        amount: Decimal,
        customer_id: str,
        customer_phone: str,
        customer_name: str | None = None,
        return_url: str | None = None,
        notify_url: str | None = None,
    ) -> dict[str, Any]:
        """Create an order and return Cashfree's response.

        The useful field is `payment_session_id`, which the storefront hands to
        Cashfree's checkout to actually collect the money.
        """
        if amount < MIN_ORDER_AMOUNT:
            raise CashfreeError(
                f"Cashfree rejects orders under {MIN_ORDER_AMOUNT}; this one is {amount}"
            )

        order_meta: dict[str, str] = {}
        for key, url in (("return_url", return_url), ("notify_url", notify_url)):
            if not url:
                continue
            if len(url) > MAX_URL_LENGTH:
                raise CashfreeError(f"{key} exceeds {MAX_URL_LENGTH} characters")
            order_meta[key] = url

        payload: dict[str, Any] = {
            "order_id": order_id,
            # Their schema wants a number, and two decimals is the documented
            # precision; Decimal would not serialise to JSON on its own.
            "order_amount": float(round(amount, 2)),
            "order_currency": "INR",
            "customer_details": {
                "customer_id": customer_id,
                "customer_phone": customer_phone,
            },
        }
        if customer_name:
            payload["customer_details"]["customer_name"] = customer_name
        if order_meta:
            payload["order_meta"] = order_meta

        data = await self._post("/pg/orders", payload)

        # Their prose calls it payment_sessions_id in one place and
        # payment_session_id in the schema, so accept either rather than fail
        # on a docs inconsistency.
        session_id = data.get("payment_session_id") or data.get("payment_sessions_id")
        if not session_id:
            raise CashfreeError("Cashfree returned no payment_session_id")
        data["payment_session_id"] = session_id
        return data

    async def get_order_settlement(self, order_id: str) -> dict[str, Any]:
        """What Cashfree knows about one order's money, in a single call.

        The richest endpoint we have for reconciliation: it returns the order
        amount, the amount actually paid, the fee, the net, and the settlement
        status and UTR together. Verified against the live account on
        2026-12-02 for order gos-4-56.

        Two shapes matter, both seen in that response. Before a settlement
        exists, `settlement_details` comes back populated but blank —
        `cf_settlement_id` null and `status` an empty string, not a missing
        key. And a mismatch is visible here without storing anything, because
        `order_details.order_amount` and `payment_details.payment_amount` sit
        side by side.
        """
        return await self._get(f"/pg/orders/{order_id}/settlements")

    async def list_settlements(
        self,
        *,
        start: datetime,
        end: datetime,
        limit: int = 100,
        max_pages: int = MAX_PAGES,
    ) -> list[dict[str, Any]]:
        """Settlement batches - what actually reached the bank, and when."""
        rows: list[dict[str, Any]] = []
        for chunk_start, chunk_end in _windows(start, end):
            rows.extend(
                await self._paginate(
                    "/pg/settlements",
                    filters={"start_date": _iso(chunk_start), "end_date": _iso(chunk_end)},
                    limit=limit,
                    max_pages=max_pages,
                )
            )
        return rows

    async def reconcile(
        self,
        *,
        start: datetime,
        end: datetime,
        limit: int = 100,
        max_pages: int = MAX_PAGES,
    ) -> list[dict[str, Any]]:
        """Settled events, one row per order, with the settlement attached.

        This is the only bulk endpoint that links an order to the money that
        reached the bank. It returns nothing for a payment that has not settled
        yet - confirmed against the live account while two real payments were
        awaiting their first settlement - so it cannot be the only source for
        an order's state. Pair it with `get_order_settlement` for the rest.

        Split into 30-day windows because Cashfree refuses anything wider:

            "The max no. of days allow b/w startDateInitiatedOn and
             endDateInitiatedOn is 30 for this report."

        which a default 30-day page hits as soon as the settlement lag is added
        to the end of the range. Found against the live account, not the docs.
        """
        rows: list[dict[str, Any]] = []
        for chunk_start, chunk_end in _windows(start, end):
            rows.extend(
                await self._paginate(
                    "/pg/settlement/recon",
                    filters={
                        "start_date_initiated_on": _iso(chunk_start),
                        "end_date_initiated_on": _iso(chunk_end),
                    },
                    limit=limit,
                    max_pages=max_pages,
                )
            )
        return rows

    async def _paginate(
        self,
        path: str,
        *,
        filters: dict[str, Any],
        limit: int,
        max_pages: int,
    ) -> list[dict[str, Any]]:
        """Follow Cashfree's cursor until it runs out, or until the page cap.

        The cap is not politeness. This runs on a 1GB box with a single worker,
        and a date range wider than expected would otherwise hold that worker
        open for one request per page.
        """
        rows: list[dict[str, Any]] = []
        cursor: str | None = None
        for _ in range(max_pages):
            payload = {
                "pagination": {"limit": min(limit, MAX_PAGE_SIZE), "cursor": cursor},
                "filters": filters,
            }
            data = await self._post(path, payload)
            page = data.get("data")
            if isinstance(page, list):
                rows.extend(row for row in page if isinstance(row, dict))
            cursor = data.get("cursor") or None
            if not cursor:
                return rows
        logger.warning("Cashfree %s hit the %s page cap; results are partial", path, max_pages)
        return rows

    async def get_order(self, order_id: str) -> dict[str, Any]:
        """Fetch an order's current state.

        This is the reconciliation path: webhooks can be missed, and an order
        stuck at pending needs a way to learn the truth.
        """
        return await self._get(f"/pg/orders/{order_id}")

    # ── transport ─────────────────────────────────────────────────────────────

    async def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}{path}", json=payload, headers=self._headers
            )
        return self._unwrap(response, path)

    async def _get(self, path: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(f"{self.base_url}{path}", headers=self._headers)
        return self._unwrap(response, path)

    @staticmethod
    def _unwrap(response: httpx.Response, path: str) -> dict[str, Any]:
        if response.status_code >= 400:
            # Their body carries the real reason; the status alone is useless
            # for support. Never log the request, which holds the secret key.
            logger.warning(
                "Cashfree %s failed: HTTP %s %s", path, response.status_code, response.text[:400]
            )
            raise CashfreeError(f"Cashfree {path} returned HTTP {response.status_code}")
        try:
            data = response.json()
        except ValueError as exc:
            raise CashfreeError(f"Cashfree {path} returned a non-JSON body") from exc
        if not isinstance(data, dict):
            raise CashfreeError(f"Cashfree {path} returned {type(data).__name__}, expected object")
        return data
