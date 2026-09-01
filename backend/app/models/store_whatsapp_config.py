from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin


class StoreWhatsAppConfig(TimestampMixin, Base):
    __tablename__ = "store_whatsapp_configs"

    id: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    phone_number_id: Mapped[str] = mapped_column(String(100), nullable=False)
    access_token: Mapped[str] = mapped_column(Text, nullable=False)  # encrypted at rest
    business_account_id: Mapped[str] = mapped_column(String(100), nullable=False)
    verify_token: Mapped[str] = mapped_column(String(100), nullable=False)
    catalog_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    delivery_radius_km: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=7.0, nullable=False)
    is_whatsapp_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_mock_mode: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    store: Mapped["Store"] = relationship(back_populates="whatsapp_config")
