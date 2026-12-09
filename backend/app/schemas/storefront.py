"""Public storefront schemas (catalog, server-side cart, guest checkout)."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import Field

from app.schemas.common import BaseSchema


class StorefrontStore(BaseSchema):
    slug: str | None
    name: str
    logo_url: str | None = None
    tagline: str | None = None
    open_hour: int
    close_hour: int
    timezone: str
    delivery_radius_km: Decimal | None = None
    storefront_url: str | None = None
    upi_name: str | None = None
    phone: str | None = None
    address: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None


class StorefrontCategory(BaseSchema):
    id: int
    name: str


class StorefrontProduct(BaseSchema):
    id: int
    name: str
    category_id: int
    category_name: str
    unit_name: str
    unit_symbol: str
    allows_decimal: bool
    selling_price: Decimal
    image_url: str | None = None
    current_stock: Decimal
    is_clearance: bool = False
    clearance_price: Decimal | None = None
    clearance_discount_percent: Decimal | None = None
    clearance_description: str | None = None
    # Set together, or not at all: this product is one size of `variant_group`,
    # shown on its button as `variant_label`.
    variant_group: str | None = None
    variant_label: str | None = None


class CartCreate(BaseSchema):
    phone: str = Field(min_length=8, max_length=20)


class CartItemInput(BaseSchema):
    product_id: int
    quantity: Decimal = Field(gt=0, le=999, decimal_places=3)


class CartItemUpdate(BaseSchema):
    quantity: Decimal = Field(gt=0, le=999, decimal_places=3)


class CartItemRead(BaseSchema):
    id: int
    product_id: int
    name: str
    image_url: str | None = None
    unit_symbol: str
    unit_price: Decimal
    quantity: Decimal
    line_total: Decimal
    current_stock: Decimal


class CartTotals(BaseSchema):
    subtotal: Decimal
    item_count: int


class CartRead(BaseSchema):
    cart_id: int
    cart_token: str
    status: str
    items: list[CartItemRead]
    totals: CartTotals


class CheckoutIn(BaseSchema):
    name: str = Field(min_length=1, max_length=120)
    delivery_address: str = Field(min_length=5, max_length=500)
    phone: str | None = Field(default=None, max_length=20)
    notes: str | None = Field(default=None, max_length=500)
    # "upi" pays online before delivery; "cod" pays the delivery person.
    payment_method: Literal["upi", "cod"] = "upi"


class PaymentClaimIn(BaseSchema):
    """The shopper telling us they have paid, with the reference from their app.

    This is evidence for the shopkeeper to match against, never proof: without
    a payment gateway nothing here can confirm money actually moved.
    """

    reference: str = Field(min_length=4, max_length=64)


class OrderTimelineStep(BaseSchema):
    """One stage of an order's progress, as the customer sees it.

    `done` and `current` are computed here rather than left to the storefront
    so that the admin, the WhatsApp message and the page cannot disagree about
    how far along an order is. `at` is null for a stage not yet reached - and
    also for one the shop skipped past, which still shows as `done`.
    """

    status: str
    label: str
    description: str
    at: datetime | None = None
    done: bool = False
    current: bool = False


class OrderRead(BaseSchema):
    #: The order number the customer sees. Deliberately not the sale's primary
    #: key, which would tell them how many orders the shop has ever taken.
    reference: str
    total_amount: Decimal
    payment_status: str
    payment_method: str
    upi_intent: str
    upi_id: str
    upi_name: str | None = None
    payment_utr: str | None = None
    note: str
    created_at: datetime
    #: Fulfilment progress, which is separate from payment: a pay-on-delivery
    #: order is unpaid right up to the doorstep and still moves through every
    #: stage below.
    delivery_status: str = "pending"
    delivery_status_label: str = "Order placed"
    timeline: list[OrderTimelineStep] = []