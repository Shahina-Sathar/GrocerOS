"""Tests for the order number a customer is allowed to see.

The point of these codes is negative: what must *not* be derivable from them.
A sale's primary key counts every sale the shop has made, so showing it to a
customer publishes the shop's order volume and lets them watch it climb. So
the tests that matter here check the key is absent, not that the code is
pretty.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.services import storefront_service
from app.utils import order_reference as oref


def _sale(**overrides):
    sale = MagicMock()
    sale.id = 59
    sale.public_reference = "4K7M2P"
    for key, value in overrides.items():
        setattr(sale, key, value)
    return sale


# ── The code itself ───────────────────────────────────────────────────────────


def test_a_reference_carries_no_sequence():
    """Two codes made one after the other must not be adjacent in any sense."""
    codes = [oref.new_reference() for _ in range(200)]
    assert len(set(codes)) == len(codes), "generator repeated itself in 200 draws"


def test_a_reference_uses_only_the_unambiguous_alphabet():
    for _ in range(200):
        code = oref.new_reference()
        assert len(code) == oref.LENGTH
        assert set(code) <= set(oref.ALPHABET)


@pytest.mark.parametrize("char", ["0", "O", "1", "I", "L", "U"])
def test_the_alphabet_leaves_out_the_characters_people_mishear(char):
    """A customer reads this down the phone. "Zero" and "oh" sound the same,
    and U is what turns a random string into a word someone has to say."""
    assert char not in oref.ALPHABET


def test_a_reference_is_told_apart_from_a_sale_id():
    assert oref.looks_like_reference("4K7M2P")
    # A six-digit number is a plausible sale id one day, so it is not a code.
    assert not oref.looks_like_reference("123456")
    assert not oref.looks_like_reference("59")
    assert not oref.looks_like_reference("4K7M2")  # too short
    assert not oref.looks_like_reference("4K7M2PQ")  # too long
    # Excluded characters cannot appear in a real code.
    assert not oref.looks_like_reference("4K7M2O")


# ── Resolving a key from a URL ────────────────────────────────────────────────


def test_the_reference_resolves_its_order():
    assert storefront_service.order_key_matches(_sale(), "4K7M2P")


def test_a_lowercase_reference_still_resolves():
    """Shoppers retype these from a message, and phone keyboards help."""
    assert storefront_service.order_key_matches(_sale(), "4k7m2p")


def test_a_link_sent_before_references_existed_still_works():
    """Numeric links are already in customers' WhatsApp history. Accepting one
    leaks nothing - the caller needs the cart token either way - and the point
    was only ever to stop *emitting* the key."""
    assert storefront_service.order_key_matches(_sale(), "59")


def test_another_order_s_key_does_not_resolve():
    assert not storefront_service.order_key_matches(_sale(), "QQQQQQ")
    assert not storefront_service.order_key_matches(_sale(), "60")


def test_an_empty_key_never_resolves():
    """Guards the path where a router hands through a blank segment."""
    assert not storefront_service.order_key_matches(_sale(), "")
    assert not storefront_service.order_key_matches(_sale(), "   ")


def test_an_order_with_no_reference_yet_falls_back_to_its_id():
    """Till sales have no code, and nor would a web order from before the
    backfill. Such an order must stay reachable rather than 404."""
    sale = _sale(public_reference=None)
    assert storefront_service.order_key_matches(sale, "59")
    assert not storefront_service.order_key_matches(sale, "4K7M2P")


# ── The whole point: no customer-facing field carries the key ────────────────


def test_no_field_of_the_public_order_payload_contains_the_sale_id():
    """One test over the whole payload, rather than one per field.

    Fields get added to this payload - a timeline, a settlement note, whatever
    comes next - and each one is a chance to put the key back in front of a
    customer. Asserting over the serialised whole means a new field has to be
    clean to pass, instead of being quietly exempt.

    The id is chosen so it cannot appear by coincidence: the reference alphabet
    has no 0 or 1, and no amount or date here contains this run of digits.
    """
    import json

    from app.services import storefront_service

    store = MagicMock()
    store.name = "Greenland"
    store.upi_id = "shop@axis"
    store.upi_name = "Greenland"

    sale = MagicMock()
    sale.id = 1010101
    sale.public_reference = "4K7M2P"
    sale.total_amount = __import__("decimal").Decimal("191.00")
    sale.payment_method = "upi"
    sale.payment_status = "paid"
    sale.payment_utr = None
    sale.delivery_status = "packing"
    sale.accepted_at = None
    sale.packing_at = None
    sale.out_for_delivery_at = None
    sale.delivered_at = None
    sale.cancelled_at = None
    sale.created_at = None

    payload = storefront_service.sale_to_order_payload(store, sale)
    blob = json.dumps(payload, default=str)

    assert "1010101" not in blob, f"the sale id reached the customer: {blob}"
    assert payload["reference"] == "4K7M2P"
    # And the key is not merely renamed into the same payload.
    assert "order_id" not in payload


def test_the_upi_intent_shows_the_customer_the_reference():
    """`tn` and `tr` are rendered inside the payer's own UPI app."""
    from app.services import storefront_service

    store = MagicMock()
    store.name = "Greenland"
    store.upi_id = "shop@axis"
    store.upi_name = "Greenland"

    intent = storefront_service.build_upi_intent(
        store, __import__("decimal").Decimal("191.00"), "4K7M2P"
    )

    assert "tr=Order4K7M2P" in intent
    assert "Order%20%234K7M2P" in intent
