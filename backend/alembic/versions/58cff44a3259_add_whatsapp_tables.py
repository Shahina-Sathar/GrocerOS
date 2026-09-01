"""add whatsapp tables and extend sales for order source

Revision ID: 58cff44a3259
Revises: 58cff44a3258
Create Date: 2026-07-30 12:00:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "58cff44a3259"
down_revision: str | None = "58cff44a3258"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # ── WhatsApp Customers ────────────────────────────────────────────────────
    op.create_table(
        "whatsapp_customers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("store_id", sa.Integer(), sa.ForeignKey("stores.id", ondelete="CASCADE"), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("store_id", "phone", name="uq_whatsapp_customers_store_phone"),
    )
    op.create_index("ix_whatsapp_customers_store_phone", "whatsapp_customers", ["store_id", "phone"])

    # ── WhatsApp Customer Addresses ───────────────────────────────────────────
    op.create_table(
        "whatsapp_customer_addresses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "customer_id",
            sa.Integer(),
            sa.ForeignKey("whatsapp_customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("label", sa.String(length=50), nullable=True),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("latitude", sa.Numeric(10, 8), nullable=True),
        sa.Column("longitude", sa.Numeric(11, 8), nullable=True),
        sa.Column("is_default", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_whatsapp_addresses_customer", "whatsapp_customer_addresses", ["customer_id"])

    # ── WhatsApp Conversations ────────────────────────────────────────────────
    op.create_table(
        "whatsapp_conversations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("store_id", sa.Integer(), sa.ForeignKey("stores.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "customer_id",
            sa.Integer(),
            sa.ForeignKey("whatsapp_customers.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("state", sa.String(length=30), server_default="welcome", nullable=False),
        sa.Column("cart_data", sa.JSON(), server_default="[]", nullable=False),
        sa.Column("selected_address_id", sa.Integer(), sa.ForeignKey("whatsapp_customer_addresses.id"), nullable=True),
        sa.Column("delivery_address", sa.Text(), nullable=True),
        sa.Column("latitude", sa.Numeric(10, 8), nullable=True),
        sa.Column("longitude", sa.Numeric(11, 8), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_whatsapp_conversations_customer", "whatsapp_conversations", ["customer_id"])
    op.create_index("ix_whatsapp_conversations_expires", "whatsapp_conversations", ["expires_at"])

    # ── Extend sales table ────────────────────────────────────────────────────
    op.add_column("sales", sa.Column("order_source", sa.String(length=20), server_default="pos", nullable=False))
    op.add_column("sales", sa.Column("delivery_address", sa.Text(), nullable=True))
    op.add_column(
        "sales",
        sa.Column("whatsapp_conversation_id", sa.Integer(), sa.ForeignKey("whatsapp_conversations.id", ondelete="SET NULL"), nullable=True),
    )
    op.add_column(
        "sales",
        sa.Column("whatsapp_customer_id", sa.Integer(), sa.ForeignKey("whatsapp_customers.id", ondelete="SET NULL"), nullable=True),
    )
    op.add_column("sales", sa.Column("delivery_distance_km", sa.Numeric(5, 2), nullable=True))
    op.add_column("sales", sa.Column("updated_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))
    op.create_index("ix_sales_order_source", "sales", ["store_id", "order_source"])


def downgrade() -> None:
    op.drop_index("ix_sales_order_source", table_name="sales")
    op.drop_column("sales", "updated_by_id")
    op.drop_column("sales", "delivery_distance_km")
    op.drop_column("sales", "whatsapp_customer_id")
    op.drop_column("sales", "whatsapp_conversation_id")
    op.drop_column("sales", "delivery_address")
    op.drop_column("sales", "order_source")
    op.drop_index("ix_whatsapp_conversations_expires", table_name="whatsapp_conversations")
    op.drop_index("ix_whatsapp_conversations_customer", table_name="whatsapp_conversations")
    op.drop_table("whatsapp_conversations")
    op.drop_index("ix_whatsapp_addresses_customer", table_name="whatsapp_customer_addresses")
    op.drop_table("whatsapp_customer_addresses")
    op.drop_index("ix_whatsapp_customers_store_phone", table_name="whatsapp_customers")
    op.drop_table("whatsapp_customers")
