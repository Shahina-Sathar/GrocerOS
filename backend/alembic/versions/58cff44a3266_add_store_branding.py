"""add store branding (logo url, tagline)

Revision ID: 58cff44a3266
Revises: 58cff44a3265
Create Date: 2026-09-14 16:00:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "58cff44a3266"
down_revision: str | None = "58cff44a3265"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("stores", sa.Column("logo_url", sa.Text(), nullable=True))
    op.add_column("stores", sa.Column("tagline", sa.String(length=200), nullable=True))


def downgrade() -> None:
    op.drop_column("stores", "tagline")
    op.drop_column("stores", "logo_url")