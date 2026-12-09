"""Record the WhatsApp message id for each order alert.

Meta returns a `wamid` for every message it accepts, and later reports that
message's fate — sent, delivered, read or failed — through the same webhook the
store already receives. We were discarding the id, so the two halves could
never be joined: we could prove a message had been handed to Meta and nothing
about what became of it.

That gap cost an afternoon of guessing at a dashboard counter which, it turns
out, aggregates on a delay. With the id stored, a failed delivery lands on the
order it belongs to.

Wide enough for two ids: alerts fan out to two numbers, and a trace is worth
less if it only covers the first one.

Revision ID: 58cff44a3271
Revises: 58cff44a3270
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "58cff44a3271"
down_revision: str | None = "58cff44a3270"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("sales", sa.Column("alert_message_id", sa.String(length=255), nullable=True))
    # A delivery report arrives keyed only by the message id, so this is the
    # lookup path for matching one back to its order.
    op.create_index("ix_sales_alert_message_id", "sales", ["alert_message_id"])


def downgrade() -> None:
    op.drop_index("ix_sales_alert_message_id", table_name="sales")
    op.drop_column("sales", "alert_message_id")
