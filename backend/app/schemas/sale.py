from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import Field

from app.schemas.common import BaseSchema

# The payment states a web order moves through. "claimed" means the shopper has
# told us they paid and given a reference; only the shopkeeper sets "paid".
PaymentStatus = Literal["pending", "claimed", "paid", "failed", "refunded"]


class SaleItemCreate(BaseSchema):
    product_id: int
    quantity: Decimal = Field(gt=0, decimal_places=3)
    unit_price: Decimal = Field(ge=0, decimal_places=2)


class SaleCreate(BaseSchema):
    customer_name: str | None = Field(default=None, max_length=120)
    customer_phone: str | None = Field(default=None, max_length=30)
    sale_date: date
    payment_method: str | None = Field(default=None, max_length=30)
    discount: Decimal = Field(default=0, ge=0, decimal_places=2)
    notes: str | None = None
    items: list[SaleItemCreate] = Field(min_length=1)


class SaleItemRead(BaseSchema):
    id: int
    store_id: int
    sale_id: int
    product_id: int
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal


class PaymentStatusUpdate(BaseSchema):
    # Constrained, not a free string: the storefront decides "is it paid?" with
    # an exact `payment_status === "paid"` comparison, so a typo here would
    # strand an order in a state nothing will ever match.
    payment_status: PaymentStatus


class SaleRead(BaseSchema):
    id: int
    store_id: int
    customer_name: str | None
    customer_phone: str | None
    sale_date: date
    subtotal: Decimal
    discount: Decimal
    total_amount: Decimal
    payment_method: str | None
    notes: str | None
    created_by_id: int | None
    delivery_status: str
    delivery_fee: Decimal
    expected_delivery_minutes: int
    order_source: str = "pos"
    delivery_address: str | None = None
    delivery_distance_km: Decimal | None = None
    payment_status: str = "pending"
    payment_reference: str | None = None
    payment_utr: str | None = None
    #: The code the customer sees for this order. Shown in the admin so that a
    #: customer quoting it on the phone can be matched to a row - without it
    #: the reference would be a number only one side of the conversation has.
    public_reference: str | None = None
    payment_claimed_at: datetime | None = None
    paid_at: datetime | None = None
    # Whether the shopkeeper's alert for this order actually got out. Shown in
    # the admin so a dropped alert is noticed on screen rather than when a
    # customer rings up asking where their groceries are.
    alert_sent_at: datetime | None = None
    alert_error: str | None = None
    # Set only when a payment gateway confirmed the money. Lets the admin say
    # "confirmed, nothing to check" instead of asking the shopkeeper to verify
    # a reference the customer typed in themselves.
    gateway_payment_id: str | None = None
    items: list[SaleItemRead]


class SaleReturnItem(BaseSchema):
    product_id: int
    quantity: Decimal = Field(gt=0, decimal_places=3)


class SaleReturnCreate(BaseSchema):
    items: list[SaleReturnItem] = Field(min_length=1)
    reason: str = Field(min_length=1, max_length=500)


class WebOrdersRead(BaseSchema):
    """What the admin app polls for: the web orders plus what to badge.

    Counts are computed server-side so the client does not have to hold every
    order to know how many need attention.
    """

    orders: list[SaleRead]
    # Orders where someone has to act now: paid or owed at the door, not yet
    # delivered. Orders still waiting for payment are excluded on purpose.
    needs_attention: int
    # Highest order id in the list. The client compares it against the last one
    # it saw, so the new-order chime fires once per order, not on every poll.
    latest_order_id: int
    # Orders whose WhatsApp alert never got out.
    alerts_failed: int
