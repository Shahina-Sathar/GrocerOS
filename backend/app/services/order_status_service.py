"""The stages an order passes through, and what the customer is told at each.

Before this, an order's progress existed only as a word in `delivery_status`
that the shop could change and the customer could not see: the public order
payload did not carry it at all, so the storefront showed "We're preparing your
order" from the moment of checkout until the groceries arrived at the door.

Everything about the stages lives here - their order, their customer-facing
wording, which of them are worth a WhatsApp message, and which column stamps
each one - because the alternative is that wording drifts apart between the
admin, the storefront and the message, and the customer gets three different
accounts of the same order.

`ready` is the awkward one. It predates this module and some orders are sitting
on it, so it is still accepted and still has a label, but it is no longer
offered as a step: it shares an index with `PACKING`, which means an old order
resting on it renders in the right place on a five-step timeline instead of
falling off the end.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from app.models.sale import Sale

logger = logging.getLogger(__name__)

PLACED = "pending"
ACCEPTED = "accepted"
PACKING = "packing"
READY = "ready"  # Legacy; see the module docstring.
OUT_FOR_DELIVERY = "out_for_delivery"
DELIVERED = "delivered"
CANCELLED = "cancelled"

#: The stages shown to the customer, in order. `pending` is included because an
#: order being received is itself news worth showing as done.
STAGES: tuple[str, ...] = (PLACED, ACCEPTED, PACKING, OUT_FOR_DELIVERY, DELIVERED)

#: Every value `delivery_status` may hold, including the ones not in `STAGES`.
ALL_STATUSES: tuple[str, ...] = (*STAGES, READY, CANCELLED)

#: How far along each status is. `READY` deliberately shares `PACKING`'s index
#: so that an order left on it still lands on a real step.
_INDEX: dict[str, int] = {status: i for i, status in enumerate(STAGES)}
_INDEX[READY] = _INDEX[PACKING]

#: Which column records when a stage was reached. `PLACED` has none - an order
#: is placed when it is created, which `created_at` already records.
_STAMP: dict[str, str] = {
    ACCEPTED: "accepted_at",
    PACKING: "packing_at",
    READY: "packing_at",
    OUT_FOR_DELIVERY: "out_for_delivery_at",
    DELIVERED: "delivered_at",
    CANCELLED: "cancelled_at",
}

#: Short label for the stage, as the customer sees it.
LABELS: dict[str, str] = {
    PLACED: "Order placed",
    ACCEPTED: "Accepted by the store",
    PACKING: "Collecting your items",
    READY: "Packed and ready",
    OUT_FOR_DELIVERY: "Out for delivery",
    DELIVERED: "Delivered",
    CANCELLED: "Cancelled",
}

#: The line under the label on the storefront's timeline. Written in the present
#: tense for the stage the order is on, because that is the one being read.
DESCRIPTIONS: dict[str, str] = {
    PLACED: "We have your order and the store has been told.",
    ACCEPTED: "The store has accepted your order.",
    PACKING: "Your items are being picked off the shelves.",
    READY: "Your order is packed and waiting to leave.",
    OUT_FOR_DELIVERY: "On its way to you now.",
    DELIVERED: "Handed over. Thank you for shopping with us!",
    CANCELLED: "This order was cancelled. Contact the store if that is unexpected.",
}

#: What the customer's WhatsApp message says. One sentence, no newlines and no
#: runs of spaces: it goes into a template parameter, which Meta rejects if it
#: contains either.
MESSAGES: dict[str, str] = {
    ACCEPTED: "The store has accepted your order and will start packing it shortly.",
    PACKING: "Good news - your items are being collected off the shelves now.",
    READY: "Your order is packed and waiting to leave the store.",
    OUT_FOR_DELIVERY: "Your order is out for delivery and on its way to you.",
    DELIVERED: "Your order has been delivered. Thank you for shopping with us!",
    CANCELLED: "Your order has been cancelled. Please contact the store if this is unexpected.",
}

#: Which status changes are worth a WhatsApp message. Every one of these costs
#: the shop a utility message, so this list is the dial to turn if the updates
#: ever feel like too many - removing a status here stops the message and
#: changes nothing else, because the storefront timeline reads the stamps.
#:
#: `PLACED` is absent on purpose: the customer is looking at the order page at
#: the moment they place it. Their first message is the confirmation sent from
#: order_notification_service, which is also what gives them the tracking link.
NOTIFY_ON: frozenset[str] = frozenset(
    {ACCEPTED, PACKING, READY, OUT_FOR_DELIVERY, CANCELLED, DELIVERED}
)

#: What the shop may move an order to from where it is now. Mirrored in the
#: admin as buttons; enforced nowhere, because a shop that needs to correct a
#: mistap should not have to ring support to do it.
NEXT_STATUSES: dict[str, tuple[str, ...]] = {
    PLACED: (ACCEPTED, CANCELLED),
    ACCEPTED: (PACKING, CANCELLED),
    PACKING: (OUT_FOR_DELIVERY, CANCELLED),
    READY: (OUT_FOR_DELIVERY, CANCELLED),
    OUT_FOR_DELIVERY: (DELIVERED,),
}


def label(status: str) -> str:
    return LABELS.get(status, status.replace("_", " ").capitalize())


def stamp_field(status: str) -> str | None:
    """The column that records when `status` was reached, if any."""
    return _STAMP.get(status)


def reached_at(sale: Sale, status: str) -> datetime | None:
    """When this order reached `status`, as far as we recorded it.

    `PLACED` falls back to `created_at`, which is the same fact under another
    name and saves a column that could only ever hold a copy of it.
    """
    if status == PLACED:
        return sale.created_at
    field = _STAMP.get(status)
    return getattr(sale, field, None) if field else None


def advance(sale: Sale, status: str, *, now: datetime | None = None) -> bool:
    """Move an order to `status`, stamping when it got there.

    Returns whether this was a real change. The shop taps these buttons on a
    phone, so the same status arriving twice is a double-tap or a retry, not a
    second event - and treating it as one would send the customer the same
    message again. Every caller that notifies keys off this return value.

    An existing stamp is not overwritten: the first time a stage was reached is
    the truth, and a shop stepping an order backwards to fix a mistap should not
    rewrite history while doing it.
    """
    if sale.delivery_status == status:
        return False
    sale.delivery_status = status
    field = _STAMP.get(status)
    if field and getattr(sale, field, None) is None:
        setattr(sale, field, now or datetime.now(UTC))
    return True


def timeline(sale: Sale) -> list[dict]:
    """The five steps, each marked done / current / still to come.

    Built from the stamps rather than from `delivery_status` alone, so a step
    the shop skipped (tapping "out for delivery" without "collecting") still
    shows as passed. The customer cares that their order moved on, not that the
    shop missed a button.
    """
    if sale.delivery_status == CANCELLED:
        # A cancelled order has no future steps to promise. Showing the ones it
        # did reach, and then the cancellation, is the honest shape.
        steps = [
            _step(sale, status, done=True, current=False)
            for status in STAGES
            if reached_at(sale, status) is not None
        ]
        steps.append(
            {
                "status": CANCELLED,
                "label": LABELS[CANCELLED],
                "description": DESCRIPTIONS[CANCELLED],
                "at": reached_at(sale, CANCELLED),
                "done": True,
                "current": True,
            }
        )
        return steps

    position = _INDEX.get(sale.delivery_status, 0)
    return [
        _step(sale, status, done=index <= position, current=index == position)
        for index, status in enumerate(STAGES)
    ]


def _step(sale: Sale, status: str, *, done: bool, current: bool) -> dict:
    return {
        "status": status,
        "label": LABELS[status],
        "description": DESCRIPTIONS[status],
        "at": reached_at(sale, status),
        "done": done,
        "current": current,
    }
