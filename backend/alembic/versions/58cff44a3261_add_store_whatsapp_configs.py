"""add store whatsapp configs table

Revision ID: 58cff44a3261
Revises: 58cff44a3260
Create Date: 2026-08-10 13:00:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "58cff44a3261"
down_revision: str | None = "58cff44a3260"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "store_whatsapp_configs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("store_id", sa.Integer(), sa.ForeignKey("stores.id", ondelete="CASCADE"), unique=True, nullable=False),
        sa.Column("phone_number_id", sa.String(length=100), nullable=False),
        sa.Column("access_token", sa.Text(), nullable=False),
        sa.Column("business_account_id", sa.String(length=100), nullable=False),
        sa.Column("verify_token", sa.String(length=100), nullable=False),
        sa.Column("delivery_radius_km", sa.Numeric(5, 2), server_default="7.0", nullable=False),
        sa.Column("is_whatsapp_enabled", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("is_mock_mode", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_store_whatsapp_configs_store_id", "store_whatsapp_configs", ["store_id"])
    op.create_index("ix_store_whatsapp_configs_phone_number_id", "store_whatsapp_configs", ["phone_number_id"])


def downgrade() -> None:
    op.drop_index("ix_store_whatsapp_configs_phone_number_id", table_name="store_whatsapp_configs")
    op.drop_index("ix_store_whatsapp_configs_store_id", table_name="store_whatsapp_configs")
    op.drop_table("store_whatsapp_configs")
