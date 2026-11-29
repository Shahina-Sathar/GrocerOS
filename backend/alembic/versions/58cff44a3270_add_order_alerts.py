"""Add a second notification number, and record whether an order alert got out.

Two problems, one migration.

A shop has one notification number, so an alert reaches nobody when that phone
is unattended. `notification_phone_2` lets the owner and whoever is on shift
both be told. Two columns rather than a recipients table because two is what is
actually wanted; the table can come later if a third is.

And an alert that fails currently fails invisibly. The send path gives up
quietly for several reasons (no number, WhatsApp disabled, an undecryptable
token) and every caller swallows exceptions so a messaging problem can never
break a checkout. The result is a shop that believes it is covered. These two
columns record the outcome against the order, so the admin can show it.

Revision ID: 58cff44a3270
Revises: 58cff44a3269
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "58cff44a3270"
down_revision: str | None = "58cff44a3269"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("stores", sa.Column("notification_phone_2", sa.String(length=30), nullable=True))
    op.add_column("sales", sa.Column("alert_sent_at", sa.DateTime(timezone=True), nullable=True))
    # Short on purpose: it is a reason to show a shopkeeper, not a stack trace.
    op.add_column("sales", sa.Column("alert_error", sa.String(length=200), nullable=True))


def downgrade() -> None:
    op.drop_column("sales", "alert_error")
    op.drop_column("sales", "alert_sent_at")
    op.drop_column("stores", "notification_phone_2")
