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
