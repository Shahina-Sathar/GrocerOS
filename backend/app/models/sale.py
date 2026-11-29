from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin


class Sale(TimestampMixin, Base):
    __tablename__ = "sales"

    id: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    customer_name: Mapped[str | None] = mapped_column(String(120))
    customer_phone: Mapped[str | None] = mapped_column(String(30))
    sale_date: Mapped[date] = mapped_column(Date, nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    discount: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_method: Mapped[str | None] = mapped_column(String(30))
    notes: Mapped[str | None] = mapped_column(Text)
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    delivery_status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    delivery_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    expected_delivery_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    order_source: Mapped[str] = mapped_column(String(20), default="pos", nullable=False)
    delivery_address: Mapped[str | None] = mapped_column(Text)
    whatsapp_conversation_id: Mapped[int | None] = mapped_column(
        ForeignKey("whatsapp_conversations.id", ondelete="SET NULL"), nullable=True
    )
    whatsapp_customer_id: Mapped[int | None] = mapped_column(
        ForeignKey("whatsapp_customers.id", ondelete="SET NULL"), nullable=True
    )
    delivery_distance_km: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    updated_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    meta_order_reference: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    # Web storefront orders track manual UPI payment state (no PSP):
    # pending -> claimed (shopper says they paid) -> paid | failed | refunded.
    payment_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    # For web orders this holds the unguessable cart token so the customer can
    # poll their order without logging in. It is the shopper's bearer
    # credential, NOT a spare field: `get_sale_by_cart_token` authenticates
    # every public order endpoint against it. A gateway reference written here
    # would lock the customer out of their own order — gateway identifiers get
    # their own columns below.
    payment_reference: Mapped[str | None] = mapped_column(String(255))
    # The UPI reference/UTR the shopper reads off their own app after paying.
    # Evidence for the shopkeeper to match against, not proof of payment.
    payment_utr: Mapped[str | None] = mapped_column(String(64))
    payment_claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set once the stock held at checkout has been returned, so a release can
    # never run twice for the same order.
    stock_released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Whether the shopkeeper's alert for this order actually got out. The send
    # path gives up quietly for several reasons and every caller swallows
    # exceptions, so without this a dropped alert is invisible and the shop
    # believes it is covered.
    alert_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    alert_error: Mapped[str | None] = mapped_column(String(200))

    # ── Payment gateway (Cashfree) ────────────────────────────────────────────
    # Which aggregator took the money, so a store that switches provider can
    # still have its history read correctly.
    gateway_provider: Mapped[str | None] = mapped_column(String(20))
    # Our order id as the gateway knows it, for looking a payment up in their
    # dashboard and for polling status when a webhook never arrives.
    gateway_order_id: Mapped[str | None] = mapped_column(String(100))
    # The gateway's own payment id, unique because it is the idempotency key:
    # webhook delivery is at-least-once, so the same success can arrive twice
    # and must only ever be applied once. Follows meta_order_reference.
    gateway_payment_id: Mapped[str | None] = mapped_column(
        String(100), unique=True, nullable=True
    )

    store: Mapped["Store"] = relationship(back_populates="sales")
    items: Mapped[list["SaleItem"]] = relationship(
        back_populates="sale",
        cascade="all, delete-orphan",
    )
    created_by: Mapped["User"] = relationship(back_populates="sales", foreign_keys=[created_by_id])
    updated_by: Mapped["User | None"] = relationship(back_populates="updated_sales", foreign_keys=[updated_by_id])


class SaleItem(TimestampMixin, Base):
    __tablename__ = "sale_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    sale_id: Mapped[int] = mapped_column(
        ForeignKey("sales.id", ondelete="CASCADE"),
        nullable=False,
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    sale: Mapped["Sale"] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship(back_populates="sale_items")
