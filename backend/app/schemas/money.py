"""Response shapes for the money page.

Amounts are `Decimal` and Pydantic v2 serialises them as JSON *strings*, which
is deliberate: a rupee figure that has been through a float is a rupee figure
you cannot compare for equality, and this page exists to compare amounts. The
frontend types them as strings and converts at the point of display.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from app.schemas.common import BaseSchema


class SettlementRow(BaseSchema):
    """One credit into the shop's bank account."""

    cf_settlement_id: str | None = None
    status: str = "UNKNOWN"
    settlement_utr: str | None = None
    gross_amount: Decimal | None = None
    amount_settled: Decimal | None = None
    adjustment: Decimal | None = None
    fees: Decimal = Decimal("0.00")
    settled_on: datetime | None = None
    initiated_on: datetime | None = None


class MoneyOrderRow(BaseSchema):
    """One web order and where its money has got to.

    `order_amount` is ours; `paid_amount` is Cashfree's. They are kept apart
    rather than reconciled into one number precisely so a difference between
    them can be shown — that difference is what `issue` describes.
    """

    sale_id: int
    sale_date: date
    customer_name: str | None = None
    payment_method: str | None = None
    payment_status: str
    order_amount: Decimal
    paid_amount: Decimal | None = None
    gateway_confirmed: bool = False
    settlement_state: str
    settlement_utr: str | None = None
    #: What the shop receives for this order after Cashfree's cut. Known as
    #: soon as the payment succeeds, so its presence says nothing about
    #: whether the money has been paid out - `settled_on` says that.
    net_amount: Decimal | None = None
    fees: Decimal | None = None
    settled_on: datetime | None = None
    refunded: bool = False
    issue: str | None = None


class MoneyOverview(BaseSchema):
    """The whole page.

    The two groups of figures count different things and are not meant to add
    up, which the page says out loud:

    - the order-side figures cover orders *placed* in this range;
    - `bank_credited` and `bank_fees` cover money *settled* in it, which
      includes orders placed before the range began.
    """

    start_date: date
    end_date: date

    # Orders placed in this range.
    online_confirmed: Decimal = Decimal("0.00")
    online_confirmed_count: int = 0
    awaiting_settlement: Decimal = Decimal("0.00")
    awaiting_settlement_count: int = 0
    cod_to_collect: Decimal = Decimal("0.00")
    cod_to_collect_count: int = 0
    needs_attention_count: int = 0

    # Money that reached the bank in this range.
    bank_credited: Decimal = Decimal("0.00")
    bank_fees: Decimal = Decimal("0.00")
    last_settlement: SettlementRow | None = None

    # Why the figures might be empty, so the page can say so rather than
    # showing a confident zero.
    gateway_configured: bool = False
    payments_enabled: bool = False
    is_test_mode: bool = False
    cashfree_error: str | None = None

    orders: list[MoneyOrderRow] = []
    settlements: list[SettlementRow] = []
