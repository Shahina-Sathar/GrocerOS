"""Add payment gateway support: per-store credentials and gateway refs on sales.

Google Pay and PhonePe refuse `upi://pay` links to ordinary merchant VPAs as a
matter of payer-app policy — proven across four VPAs on four providers, including
one PhonePe issued itself. Only a registered payment aggregator can originate a
link payment those apps accept, so the storefront routes through Cashfree.

Two tables change:

`store_payment_configs` is new, and deliberately mirrors `store_whatsapp_configs`:
one row per store, the secret encrypted at rest, the non-secret app id readable,
and flags for enabled/test. Each store holds its own keys and settles to its own
bank account, so GrocerOS never becomes a money transmitter.

`sales` gains three gateway columns. `gateway_payment_id` is unique because it is
the idempotency key — Cashfree delivers webhooks at least once, so the same
success can arrive twice and must apply only once. The existing
`payment_reference` is deliberately NOT reused: it holds the shopper's cart token
and authenticates every public order endpoint.

Revision ID: 58cff44a3269
Revises: 58cff44a3268
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "58cff44a3269"
down_revision: str | None = "58cff44a3268"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "store_payment_configs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=20), nullable=False, server_default="cashfree"),
        sa.Column("app_id", sa.String(length=100), nullable=False),
        # Ciphertext, not the key itself — longer than the plaintext, hence Text.
        sa.Column("secret_key", sa.Text(), nullable=False),
        sa.Column(
            "is_payments_enabled", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column("is_test_mode", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        # One set of credentials per store.
        sa.UniqueConstraint("store_id"),
    )

    op.add_column("sales", sa.Column("gateway_provider", sa.String(length=20), nullable=True))
    op.add_column("sales", sa.Column("gateway_order_id", sa.String(length=100), nullable=True))
    op.add_column("sales", sa.Column("gateway_payment_id", sa.String(length=100), nullable=True))
    # Unique so a replayed webhook cannot mark the same payment twice.
    op.create_unique_constraint(
        "uq_sales_gateway_payment_id", "sales", ["gateway_payment_id"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_sales_gateway_payment_id", "sales", type_="unique")
    op.drop_column("sales", "gateway_payment_id")
    op.drop_column("sales", "gateway_order_id")
    op.drop_column("sales", "gateway_provider")
    op.drop_table("store_payment_configs")
