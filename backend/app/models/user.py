from enum import StrEnum

from sqlalchemy import Boolean, Enum as SqlEnum, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin


class UserRole(StrEnum):
    OWNER = "owner"
    MANAGER = "manager"
    CASHIER = "cashier"


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("store_id", "email", name="uq_users_store_email"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        SqlEnum(UserRole, values_callable=lambda enum: [item.value for item in enum]),
        default=UserRole.CASHIER,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    store: Mapped["Store"] = relationship(back_populates="users")
    inventory_transactions: Mapped[list["InventoryTransaction"]] = relationship(
        back_populates="created_by",
    )
    purchases: Mapped[list["Purchase"]] = relationship(back_populates="created_by")
    sales: Mapped[list["Sale"]] = relationship(back_populates="created_by", foreign_keys="Sale.created_by_id")
    updated_sales: Mapped[list["Sale"]] = relationship(
        back_populates="updated_by", foreign_keys="Sale.updated_by_id"
    )
