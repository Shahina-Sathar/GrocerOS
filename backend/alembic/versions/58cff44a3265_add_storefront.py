"""add storefront support: store slug/upi, sale payment status, server-side carts

Revision ID: 58cff44a3265
Revises: 58cff44a3264
Create Date: 2026-09-14 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "58cff44a3265"
down_revision: str | None = "58cff44a3264"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Stores: public storefront identity + manual UPI payee.
    op.add_column("stores", sa.Column("slug", sa.String(length=50), nullable=True))
    op.add_column("stores", sa.Column("upi_id", sa.String(length=100), nullable=True))
    op.add_column("stores", sa.Column("upi_name", sa.String(length=120), nullable=True))
    op.create_unique_constraint("uq_stores_slug", "stores", ["slug"])

    # Sales: track manual UPI payment status.
    op.add_column(
        "sales",
        sa.Column("payment_status", sa.String(length=20), server_default="pending", nullable=False),
    )
    op.add_column("sales", sa.Column("payment_reference", sa.String(length=255), nullable=True))

    # Server-side carts (web storefront).
    op.create_table(
        "carts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "store_id",
            sa.Integer(),
            sa.ForeignKey("stores.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("phone", sa.String(length=30), nullable=False),
        sa.Column("token", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="active", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_carts_store_phone", "carts", ["store_id", "phone"])

    op.create_table(
        "cart_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "cart_id",
            sa.Integer(),
            sa.ForeignKey("carts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "product_id",
            sa.Integer(),
            sa.ForeignKey("products.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_cart_items_cart_id", "cart_items", ["cart_id"])


def downgrade() -> None:
    op.drop_index("ix_cart_items_cart_id", table_name="cart_items")
    op.drop_table("cart_items")
    op.drop_index("ix_carts_store_phone", table_name="carts")
    op.drop_table("carts")
    op.drop_column("sales", "payment_reference")
    op.drop_column("sales", "payment_status")
    op.drop_constraint("uq_stores_slug", "stores", type_="unique")
    op.drop_column("stores", "upi_name")
    op.drop_column("stores", "upi_id")
    op.drop_column("stores", "slug")