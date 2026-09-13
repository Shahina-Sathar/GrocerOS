"""add storefront_url to stores

Revision ID: 58cff44a3264
Revises: 58cff44a3263
Create Date: 2026-09-13 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "58cff44a3264"
down_revision: str | None = "58cff44a3263"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("stores", sa.Column("storefront_url", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("stores", "storefront_url")
