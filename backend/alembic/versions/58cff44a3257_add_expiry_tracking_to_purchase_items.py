"""add expiry_date and batch_number to purchase_items

Revision ID: 58cff44a3257
Revises: 58cff44a3256
Create Date: 2026-07-30 10:00:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "58cff44a3257"
down_revision: str | None = "58cff44a3256"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("purchase_items", sa.Column("expiry_date", sa.Date(), nullable=True))
    op.add_column("purchase_items", sa.Column("batch_number", sa.String(length=80), nullable=True))
    op.create_index("ix_purchase_items_expiry", "purchase_items", ["expiry_date"])
    op.create_index("ix_purchase_items_batch", "purchase_items", ["store_id", "batch_number"])


def downgrade() -> None:
    op.drop_index("ix_purchase_items_batch", table_name="purchase_items")
    op.drop_index("ix_purchase_items_expiry", table_name="purchase_items")
    op.drop_column("purchase_items", "batch_number")
    op.drop_column("purchase_items", "expiry_date")
