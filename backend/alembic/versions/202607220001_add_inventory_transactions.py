"""add inventory transactions

Revision ID: 202607220001
Revises: 202607170001
Create Date: 2026-07-22
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "202607220001"
down_revision: str | None = "202607170001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    transaction_type = sa.Enum(
        "opening_stock",
        "purchase",
        "sale",
        "return",
        "damage",
        "adjustment",
        name="inventorytransactiontype",
    )

    op.create_table(
        "inventory_transactions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("store_id", sa.Integer(), sa.ForeignKey("stores.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "product_id",
            sa.Integer(),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("transaction_type", transaction_type, nullable=False),
        sa.Column("quantity", sa.Numeric(12, 3), nullable=False),
        sa.Column("stock_before", sa.Numeric(12, 3), nullable=False),
        sa.Column("stock_after", sa.Numeric(12, 3), nullable=False),
        sa.Column("source_type", sa.String(length=40), nullable=True),
        sa.Column("source_id", sa.Integer(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(
        "ix_inventory_transactions_store_product_created",
        "inventory_transactions",
        ["store_id", "product_id", "created_at"],
    )
    op.create_index(
        "ix_inventory_transactions_store_type_created",
        "inventory_transactions",
        ["store_id", "transaction_type", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_inventory_transactions_store_type_created", table_name="inventory_transactions")
    op.drop_index("ix_inventory_transactions_store_product_created", table_name="inventory_transactions")
    op.drop_table("inventory_transactions")
    op.execute("DROP TYPE inventorytransactiontype")
