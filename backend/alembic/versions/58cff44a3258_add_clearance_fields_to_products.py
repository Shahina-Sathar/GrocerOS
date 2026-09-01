"""add clearance fields to products

Revision ID: 58cff44a3258
Revises: 58cff44a3257
Create Date: 2026-07-30 11:00:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "58cff44a3258"
down_revision: str | None = "58cff44a3257"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("products", sa.Column("is_clearance", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("products", sa.Column("clearance_price", sa.Numeric(12, 2), nullable=True))
    op.add_column("products", sa.Column("clearance_discount_percent", sa.Numeric(5, 2), nullable=True))
    op.add_column("products", sa.Column("clearance_image_url", sa.Text(), nullable=True))
    op.add_column("products", sa.Column("clearance_description", sa.Text(), nullable=True))
    op.add_column("products", sa.Column("synced_to_whatsapp", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("products", sa.Column("whatsapp_retailer_id", sa.String(length=64), nullable=True))
    op.create_index("ix_products_clearance", "products", ["is_clearance"], postgresql_where=sa.text("is_clearance = TRUE"))


def downgrade() -> None:
    op.drop_index("ix_products_clearance", table_name="products", postgresql_where=sa.text("is_clearance = TRUE"))
    op.drop_column("products", "whatsapp_retailer_id")
    op.drop_column("products", "synced_to_whatsapp")
    op.drop_column("products", "clearance_description")
    op.drop_column("products", "clearance_image_url")
    op.drop_column("products", "clearance_discount_percent")
    op.drop_column("products", "clearance_price")
    op.drop_column("products", "is_clearance")
