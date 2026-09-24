from decimal import Decimal
from enum import StrEnum

from sqlalchemy import Boolean, Enum as SqlEnum, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base, TimestampMixin


class ProductType(StrEnum):
    LOOSE = "loose"
    PACKAGED = "packaged"


class Product(TimestampMixin, Base):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("store_id", "sku", name="uq_products_store_sku"),
        UniqueConstraint("store_id", "barcode", name="uq_products_store_barcode"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id", ondelete="CASCADE"), nullable=False)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
    )
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.id", ondelete="RESTRICT"), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    sku: Mapped[str | None] = mapped_column(String(64))
    barcode: Mapped[str | None] = mapped_column(String(64))
    product_type: Mapped[ProductType] = mapped_column(
        SqlEnum(ProductType, values_callable=lambda enum: [item.value for item in enum]),
        nullable=False,
    )
    purchase_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    selling_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    low_stock_threshold: Mapped[Decimal] = mapped_column(Numeric(12, 3), default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Clearance fields
    is_clearance: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    clearance_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    clearance_discount_percent: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    clearance_image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    clearance_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Sizes of one shopper-facing product. `variant_group` is the name the shop
    # shows ("Milma Ghee"); `variant_label` is the size on the button ("200g").
    # Both must be set for a product to join a group — half-filled rows stay
    # standalone rather than forming a nameless group.
    #
    # Deliberately a free-text name rather than a groups table: the catalogue is
    # small, this needs no second screen to manage, and the admin form offers the
    # existing names so a typo cannot quietly split a group. Grouping is never
    # inferred from the product name — the names are too inconsistent for that
    # ("Milmaghee 100g" alongside "Milma ghee 50g"), and inferring would silently
    # regroup the shop every time somebody fixed a spelling.
    # Indexed with store_id as ix_products_store_variant_group (see migration
    # 58cff44a3268) — every storefront listing groups within a single store.
    variant_group: Mapped[str | None] = mapped_column(String(80), nullable=True)
    variant_label: Mapped[str | None] = mapped_column(String(40), nullable=True)

    synced_to_whatsapp: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    whatsapp_retailer_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    store: Mapped["Store"] = relationship(back_populates="products")
    category: Mapped["Category"] = relationship(back_populates="products")
    unit: Mapped["Unit"] = relationship(back_populates="products")
    inventory: Mapped["Inventory"] = relationship(
        back_populates="product",
        cascade="all, delete-orphan",
        uselist=False,
    )
    inventory_transactions: Mapped[list["InventoryTransaction"]] = relationship(
        back_populates="product",
        cascade="all, delete-orphan",
    )
    purchase_items: Mapped[list["PurchaseItem"]] = relationship(back_populates="product")
    sale_items: Mapped[list["SaleItem"]] = relationship(back_populates="product")
