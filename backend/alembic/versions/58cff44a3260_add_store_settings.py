"""add store settings (coordinates, hours, notification phone)

Revision ID: 58cff44a3260
Revises: 58cff44a3259
Create Date: 2026-08-10 12:00:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "58cff44a3260"
down_revision: str | None = "58cff44a3259"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("stores", sa.Column("latitude", sa.Numeric(10, 8), nullable=True))
    op.add_column("stores", sa.Column("longitude", sa.Numeric(11, 8), nullable=True))
    op.add_column("stores", sa.Column("open_hour", sa.Integer(), server_default="7", nullable=False))
    op.add_column("stores", sa.Column("close_hour", sa.Integer(), server_default="0", nullable=False))
    op.add_column("stores", sa.Column("notification_phone", sa.String(length=30), nullable=True))


def downgrade() -> None:
    op.drop_column("stores", "notification_phone")
    op.drop_column("stores", "close_hour")
    op.drop_column("stores", "open_hour")
    op.drop_column("stores", "longitude")
    op.drop_column("stores", "latitude")
