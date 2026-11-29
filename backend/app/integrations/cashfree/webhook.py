"""Verifying and reading Cashfree webhooks.

This is a security boundary: an unverified webhook is an attacker telling us an
order was paid. Everything here treats the payload as hostile until the HMAC
says otherwise, and the HMAC is computed over the bytes as received.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import time
from decimal import Decimal, InvalidOperation
from typing import Any

logger = logging.getLogger(__name__)

SIGNATURE_HEADER = "x-webhook-signature"
TIMESTAMP_HEADER = "x-webhook-timestamp"

# How far out of date a delivery may be. Cashfree retries, so a legitimate one
# can be a little late, but an hour-old replay is not something to act on.
MAX_TIMESTAMP_SKEW_SECONDS = 300

PAYMENT_SUCCESS = "PAYMENT_SUCCESS_WEBHOOK"
PAYMENT_FAILED = "PAYMENT_FAILED_WEBHOOK"
PAYMENT_USER_DROPPED = "PAYMENT_USER_DROPPED_WEBHOOK"


def signature_is_valid(
    raw_body: bytes,
    timestamp: str | None,
    signature: str | None,
    secret_key: str,
) -> bool:
    """Whether this is really Cashfree, for exactly these bytes.

    Cashfree signs ``timestamp + raw_body`` with the client secret, HMAC-SHA256,
    base64-encoded. The raw body matters: parsing and re-serialising the JSON
    reorders keys and changes whitespace, so the digest would never match.
    """
    if not signature or not timestamp or not secret_key:
        return False

    expected = base64.b64encode(
        hmac.new(
            secret_key.encode(),
            (timestamp + raw_body.decode("utf-8", errors="strict")).encode(),
            hashlib.sha256,
        ).digest()
    ).decode()

    try:
        # Constant-time: a plain == leaks how much of the digest matched.
        return hmac.compare_digest(expected, signature)
    except TypeError:
        # Non-ASCII in the header; a rejection, not a 500.
        return False


def timestamp_is_fresh(
    timestamp: str | None, *, now: float | None = None, max_skew: int = MAX_TIMESTAMP_SKEW_SECONDS
) -> bool:
    """Whether the delivery is recent enough to act on.

    A valid signature stays valid forever, so without this a captured delivery
    could be replayed at any point. The unique `gateway_payment_id` already
    stops a replay doing damage; this stops it being processed at all.
    """
    if not timestamp:
        return False
    try:
        sent_at = float(timestamp)
    except (TypeError, ValueError):
        return False
    # Cashfree sends seconds; tolerate milliseconds rather than reject.
    if sent_at > 1e11:
        sent_at /= 1000.0
    reference = time.time() if now is None else now
    return abs(reference - sent_at) <= max_skew


def parse_payment_event(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Pull the few fields we act on out of a webhook body.

    Returns None for anything that is not a payment event we handle, so an
    unknown event type is ignored rather than guessed at.

    Nothing in here is trusted as truth — the amount in particular is only
    returned so the caller can compare it against our own record and refuse a
    mismatch.
    """
    event_type = payload.get("type")
    if event_type not in (PAYMENT_SUCCESS, PAYMENT_FAILED, PAYMENT_USER_DROPPED):
        return None

    data = payload.get("data")
    if not isinstance(data, dict):
        return None

    order = data.get("order") if isinstance(data.get("order"), dict) else {}
    payment = data.get("payment") if isinstance(data.get("payment"), dict) else {}

    order_id = order.get("order_id")
    # Their samples show this as a quoted string in one version and a bare
    # number in another, so normalise instead of assuming.
    raw_payment_id = payment.get("cf_payment_id")
    if order_id is None or raw_payment_id is None:
        return None

    amount: Decimal | None
    try:
        amount = Decimal(str(payment.get("payment_amount")))
    except (InvalidOperation, TypeError, ValueError):
        amount = None

    return {
        "event_type": event_type,
        "order_id": str(order_id),
        "payment_id": str(raw_payment_id),
        "payment_status": payment.get("payment_status"),
        "amount": amount,
        # The UTR, when the rail provides one. Useful evidence for the merchant.
        "bank_reference": payment.get("bank_reference"),
    }
