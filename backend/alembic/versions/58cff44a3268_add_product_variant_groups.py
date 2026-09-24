"""Add variant grouping to products.

A shop sells one product in several sizes, but each size is its own SKU, so the
storefront listed "Milmaghee 100g", "Milmaghee 200g" and "Milmaghee 500g" as
three separate products. These two columns let those rows present as one card
with a size to pick, while each size stays a real product with its own price,
stock and sales history.

Grouping is explicit rather than derived from the product name: the names in a
real catalogue are too inconsistent to parse ("Milmaghee 100g" next to "Milma
ghee 50g", "Disposable glass 210ml" next to "Dispossible glass 150ml"), and
deriving it would regroup the shop whenever somebody corrected a spelling.

Revision ID: 58cff44a3268
Revises: 58cff44a3267
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "58cff44a3268"
down_revision: str | None = "58cff44a3267"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("products", sa.Column("variant_group", sa.String(length=80), nullable=True))
    op.add_column("products", sa.Column("variant_label", sa.String(length=40), nullable=True))
    # The storefront groups a store's catalogue by this on every listing.
    op.create_index(
        "ix_products_store_variant_group",
        "products",
        ["store_id", "variant_group"],
    )


def downgrade() -> None:
    op.drop_index("ix_products_store_variant_group", table_name="products")
    op.drop_column("products", "variant_label")
    op.drop_column("products", "variant_group")
