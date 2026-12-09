"""Give every web order a reference the customer can be shown.

Until now the customer saw the sale's primary key - "Order #59" on the order
page, in the tracking link, in their WhatsApp updates and in the note on their
own UPI app. That number counts every sale the shop has ever made, so it tells
a customer the shop's order volume and lets them watch it climb between visits.
It belongs inside GrocerOS and nowhere else.

Backfills existing web orders so that an order already in a customer's hands
gets a code too; a till sale is never shown to anyone and is left null. The
column stays nullable for that reason rather than because a web order may go
without one.

The unique index is what actually enforces uniqueness - the generator does not
coordinate, it just retries.

Revision ID: 58cff44a3273
Revises: 58cff44a3272
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.utils.order_reference import new_reference

revision: str = "58cff44a3273"
down_revision: str | None = "58cff44a3272"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("sales", sa.Column("public_reference", sa.String(length=12), nullable=True))

    # Backfill before the unique index exists, so a collision inside the batch
    # is caught by the retry below rather than by a half-applied migration.
    #
    # Codes come from the real generator rather than from SQL, which cannot
    # produce a per-row random string without risking the same value on every
    # row. That means the backfill needs a live connection: `alembic --sql`
    # has none, so it emits the DDL and says the rows were left alone.
    if op.get_context().as_sql:
        op.execute("-- backfill of sales.public_reference skipped: needs a live connection")
    else:
        bind = op.get_bind()
        rows = bind.execute(
            sa.text(
                "SELECT id FROM sales WHERE order_source = 'web' AND public_reference IS NULL"
            )
        ).fetchall()
        used: set[str] = set()
        for (sale_id,) in rows:
            reference = new_reference()
            while reference in used:
                reference = new_reference()
            used.add(reference)
            bind.execute(
                sa.text("UPDATE sales SET public_reference = :ref WHERE id = :id"),
                {"ref": reference, "id": sale_id},
            )

    op.create_index(
        "ix_sales_public_reference", "sales", ["public_reference"], unique=True
    )


def downgrade() -> None:
    op.drop_index("ix_sales_public_reference", table_name="sales")
    op.drop_column("sales", "public_reference")
