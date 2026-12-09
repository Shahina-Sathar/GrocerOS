"""Record when each stage of an order's fulfilment happened.

An order already had a `delivery_status`, but only the latest one — the column
is overwritten on every change, so the order could say "out for delivery" and
nothing could say when it was accepted. That is fine for the shop, which is
looking at the order as it works on it, and useless for the customer, who wants
to see progress rather than a single word.

These stamps are what turn that one word into a timeline. They are
deliberately plain columns rather than a status-history table: the stages are a
short fixed list that only moves forwards, so a row per stage would buy
ordering and auditing nobody has asked for and cost a join on the shop's
busiest page.

`pending` needs no column of its own — an order is placed when it is created,
which `created_at` already records. `cancelled_at` does get one, even though
`updated_at` would usually hold the same moment: any later write to the row
moves `updated_at`, and a cancellation time that silently drifts is exactly the
kind of small lie that makes a customer stop believing the rest of the page.

The two customer-alert columns mirror `alert_sent_at` / `alert_error`, which
exist for the shopkeeper's alert, and for the same reason: the send path gives
up quietly for several reasons and every caller swallows exceptions, so without
somewhere to write the outcome a customer who was never told is invisible. Only
the most recent attempt is kept, which is the one worth acting on.

Revision ID: 58cff44a3272
Revises: 58cff44a3271
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "58cff44a3272"
down_revision: str | None = "58cff44a3271"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_STAMPS = (
    "accepted_at",
    "packing_at",
    "out_for_delivery_at",
    "delivered_at",
    "cancelled_at",
)


def upgrade() -> None:
    for column in _STAMPS:
        op.add_column("sales", sa.Column(column, sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "sales", sa.Column("customer_alerted_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "sales", sa.Column("customer_alert_error", sa.String(length=200), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("sales", "customer_alert_error")
    op.drop_column("sales", "customer_alerted_at")
    for column in reversed(_STAMPS):
        op.drop_column("sales", column)
