from decimal import Decimal

from sqlalchemy import Boolean, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin


class Store(TimestampMixin, Base):
    __tablename__ = "stores"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30))
    address: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 8))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(11, 8))
    open_hour: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    close_hour: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # Where order alerts go. Two numbers so the shop is still reached when one
    # phone is unattended - typically the owner and whoever is on shift.
    notification_phone: Mapped[str | None] = mapped_column(String(30))
    notification_phone_2: Mapped[str | None] = mapped_column(String(30))
    # Base URL of the tenant's own storefront/shopping app (no trailing slash).
    # Used for WhatsApp deep links and product catalog links; no domain is
    # hardcoded so every tenant points at its own shop.
    storefront_url: Mapped[str | None] = mapped_column(Text)
    # Public storefront identity (e.g. "greenland") used by the web storefront.
    slug: Mapped[str | None] = mapped_column(String(50), unique=True)
    # Manual UPI payee used to build upi:// pay intents at checkout.
    upi_id: Mapped[str | None] = mapped_column(String(100))
    upi_name: Mapped[str | None] = mapped_column(String(120))
    # Storefront branding — every tenant shows its own logo and tagline.
    logo_url: Mapped[str | None] = mapped_column(Text)
    tagline: Mapped[str | None] = mapped_column(String(200))

    users: Mapped[list["User"]] = relationship(back_populates="store", cascade="all, delete-orphan")
    categories: Mapped[list["Category"]] = relationship(
        back_populates="store",
        cascade="all, delete-orphan",
    )
    units: Mapped[list["Unit"]] = relationship(back_populates="store", cascade="all, delete-orphan")
    products: Mapped[list["Product"]] = relationship(back_populates="store", cascade="all, delete-orphan")
    suppliers: Mapped[list["Supplier"]] = relationship(back_populates="store", cascade="all, delete-orphan")
    purchases: Mapped[list["Purchase"]] = relationship(back_populates="store", cascade="all, delete-orphan")
    inventory_items: Mapped[list["Inventory"]] = relationship(
        back_populates="store",
        cascade="all, delete-orphan",
    )
    inventory_transactions: Mapped[list["InventoryTransaction"]] = relationship(
        back_populates="store",
        cascade="all, delete-orphan",
    )
    sales: Mapped[list["Sale"]] = relationship(back_populates="store", cascade="all, delete-orphan")
    whatsapp_customers: Mapped[list["WhatsAppCustomer"]] = relationship(
        back_populates="store", cascade="all, delete-orphan"
    )
    whatsapp_config: Mapped["StoreWhatsAppConfig | None"] = relationship(
        back_populates="store",
        cascade="all, delete-orphan",
        uselist=False,
    )
    payment_config: Mapped["StorePaymentConfig | None"] = relationship(
        back_populates="store",
        cascade="all, delete-orphan",
        uselist=False,
    )
