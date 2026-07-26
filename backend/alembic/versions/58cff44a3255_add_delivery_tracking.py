"""add_delivery_tracking

Revision ID: 58cff44a3255
Revises: 202607240001
Create Date: 2026-07-24 13:10:25.927427
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = '58cff44a3255'
down_revision: str | None = '202607240001'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('sales', sa.Column('delivery_status', sa.String(length=30), server_default='pending', nullable=False))
    op.add_column('sales', sa.Column('delivery_fee', sa.Numeric(precision=12, scale=2), server_default='0', nullable=False))
    op.add_column('sales', sa.Column('expected_delivery_minutes', sa.Integer(), server_default='30', nullable=False))


def downgrade() -> None:
    op.drop_column('sales', 'expected_delivery_minutes')
    op.drop_column('sales', 'delivery_fee')
    op.drop_column('sales', 'delivery_status')
