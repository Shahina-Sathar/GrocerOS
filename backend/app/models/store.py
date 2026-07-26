from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin


class Store(TimestampMixin, Base):
    __tablename__ = "stores"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30))
    address: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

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
