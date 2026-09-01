"""add meta catalog fields

Revision ID: 58cff44a3262
Revises: 58cff44a3261
Create Date: 2026-08-11 20:00:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "58cff44a3262"
down_revision: str | None = "58cff44a3261"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Add catalog_id to store_whatsapp_configs
    op.add_column("store_whatsapp_configs", sa.Column("catalog_id", sa.String(length=100), nullable=True))

    # Add meta_order_reference to sales for idempotency
    op.add_column("sales", sa.Column("meta_order_reference", sa.String(length=255), nullable=True))
    op.create_unique_constraint("uq_sales_meta_order_reference", "sales", ["meta_order_reference"])


def downgrade() -> None:
    op.drop_constraint("uq_sales_meta_order_reference", "sales", type_="unique")
    op.drop_column("sales", "meta_order_reference")
    op.drop_column("store_whatsapp_configs", "catalog_id")
