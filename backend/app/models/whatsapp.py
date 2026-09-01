"""WhatsApp customer, address, and conversation models."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin


class WhatsAppCustomer(TimestampMixin, Base):
    __tablename__ = "whatsapp_customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str | None] = mapped_column(String(120))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    store: Mapped["Store"] = relationship(back_populates="whatsapp_customers")
    addresses: Mapped[list["WhatsAppCustomerAddress"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )
    conversations: Mapped[list["WhatsAppConversation"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )


class WhatsAppCustomerAddress(TimestampMixin, Base):
    __tablename__ = "whatsapp_customer_addresses"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("whatsapp_customers.id", ondelete="CASCADE"), nullable=False
    )
    label: Mapped[str | None] = mapped_column(String(50))
    address: Mapped[str] = mapped_column(Text, nullable=False)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 8))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(11, 8))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    customer: Mapped["WhatsAppCustomer"] = relationship(back_populates="addresses")


class WhatsAppConversation(TimestampMixin, Base):
    __tablename__ = "whatsapp_conversations"

    id: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("whatsapp_customers.id", ondelete="CASCADE"), nullable=False
    )
    state: Mapped[str] = mapped_column(String(30), default="welcome", nullable=False)
    cart_data: Mapped[dict] = mapped_column(JSON, default=list, nullable=False)
    selected_address_id: Mapped[int | None] = mapped_column(
        ForeignKey("whatsapp_customer_addresses.id"), nullable=True
    )
    delivery_address: Mapped[str | None] = mapped_column(Text)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 8))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(11, 8))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    customer: Mapped["WhatsAppCustomer"] = relationship(back_populates="conversations")
