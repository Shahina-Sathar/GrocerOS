"""Per-store payment gateway credentials.

Each store holds its own aggregator keys and settles to its own bank account,
so GrocerOS never touches anyone's money. That follows the shape of
`store_whatsapp_configs`: a unique row per store, the secret encrypted at rest,
the non-secret identifier in plaintext, and two flags for live-vs-test.
"""

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin

CASHFREE = "cashfree"


class StorePaymentConfig(TimestampMixin, Base):
    __tablename__ = "store_payment_configs"

    id: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    # Which aggregator these credentials belong to. Stored rather than assumed
    # so a store can be moved to another provider without a migration.
    provider: Mapped[str] = mapped_column(String(20), default=CASHFREE, nullable=False)
    # Cashfree calls this the App ID. Not a secret — it is sent as a header and
    # identifies the merchant, so it stays readable for support and debugging.
    app_id: Mapped[str] = mapped_column(String(100), nullable=False)
    # The client secret: signs API calls AND verifies inbound webhooks.
    # Encrypted at rest; ciphertext is longer than the plaintext, hence Text.
    secret_key: Mapped[str] = mapped_column(Text, nullable=False)
    # Off until a merchant has tested their own keys. While false the storefront
    # keeps using the QR flow, so a half-finished setup cannot strand a shopper.
    is_payments_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Sandbox keys by default: going live has to be a deliberate act.
    is_test_mode: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    store: Mapped["Store"] = relationship(back_populates="payment_config")
