"""Add payment-claim and stock-hold columns to sales.

Web orders are paid by manual UPI with no gateway, so nothing can confirm a
payment automatically. These columns let the shopper hand over the UPI
reference from their own app, record when the shop confirmed it, and track
whether the stock a checkout held has been returned.

`payment_reference` is not reused: it already carries the unguessable cart
token that lets a customer look their order up without logging in.

Revision ID: 58cff44a3267
Revises: 58cff44a3266
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "58cff44a3267"
down_revision: str | None = "58cff44a3266"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("sales", sa.Column("payment_utr", sa.String(length=64), nullable=True))
    op.add_column("sales", sa.Column("payment_claimed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("sales", sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("sales", sa.Column("stock_released_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("sales", "stock_released_at")
    op.drop_column("sales", "paid_at")
    op.drop_column("sales", "payment_claimed_at")
    op.drop_column("sales", "payment_utr")
