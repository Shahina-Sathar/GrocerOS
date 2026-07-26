"""add_analytics_indexes

Revision ID: 58cff44a3256
Revises: 58cff44a3255
Create Date: 2026-07-24 13:30:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = '58cff44a3256'
down_revision: str | None = '58cff44a3255'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Composite index for sales analytics queries (store_id + sale_date is the main filter)
    op.execute('CREATE INDEX IF NOT EXISTS ix_sales_store_date ON sales (store_id, sale_date)')

    # Index for low-stock / inventory queries
    op.execute('CREATE INDEX IF NOT EXISTS ix_inventory_store_stock ON inventory (store_id, current_stock)')

    # Index for sale_items product lookups (top products, affinity)
    op.execute('CREATE INDEX IF NOT EXISTS ix_sale_items_product_store ON sale_items (store_id, product_id)')

    # Index for sale_items sale lookups (already indexed by FK — only create if missing)
    op.execute('CREATE INDEX IF NOT EXISTS ix_sale_items_sale_id ON sale_items (sale_id)')

    # Index for products active status + low stock threshold
    op.execute('CREATE INDEX IF NOT EXISTS ix_products_active_low_stock ON products (store_id, is_active, low_stock_threshold)')


def downgrade() -> None:
    op.drop_index('ix_products_active_low_stock', table_name='products', if_exists=True)
    op.drop_index('ix_sale_items_sale_id', table_name='sale_items', if_exists=True)
    op.drop_index('ix_sale_items_product_store', table_name='sale_items', if_exists=True)
    op.drop_index('ix_inventory_store_stock', table_name='inventory', if_exists=True)
    op.drop_index('ix_sales_store_date', table_name='sales', if_exists=True)
