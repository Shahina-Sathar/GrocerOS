"""Validation tests for the store settings update schema.

These cover `upi_id` specifically. It is the one settings field whose value is
interpolated raw into a URL (the `pa=` slot of every `upi://pay?…` link and QR),
so a bad paste here does not fail loudly — it produces a link that charges the
wrong amount or drops the payee. The API is where that should be caught, while
the admin still has the form open.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas.store import StoreUpdate


@pytest.mark.parametrize(
    "vpa",
    [
        "9947885883@okbizaxis",  # the handle actually in production
        "greenland@okhdfcbank",
        "greenland5943@fbl",
        "some.name-1_2@ybl",  # dots, hyphens and underscores are ordinary
    ],
)
def test_accepts_ordinary_vpas(vpa):
    assert StoreUpdate(upi_id=vpa).upi_id == vpa


@pytest.mark.parametrize(
    ("vpa", "expected_hint"),
    [
        ("greenland@okbizaxis&am=1.00", "ampersand"),
        ("greenland@okbizaxis#frag", "hash"),
        ("greenland@okbizaxis?x=1", "question mark"),
        ("greenland@okbizaxis/pay", "slash"),
        ("greenland%40okbizaxis", "percent"),
        ("greenland@okbiz axis", "space"),
        ("greenland@okbizaxis\nx", "line breaks"),
        ("greenland-okbizaxis", "exactly one @"),
        ("greenland@okbiz@axis", "exactly one @"),
        ("@okbizaxis", "both sides"),
        ("greenland@", "both sides"),
    ],
)
def test_rejects_a_vpa_that_would_corrupt_the_link(vpa, expected_hint):
    with pytest.raises(ValidationError) as excinfo:
        StoreUpdate(upi_id=vpa)
    # The message reaches the admin form, so it has to name the actual problem.
    assert expected_hint in str(excinfo.value)


def test_strips_surrounding_whitespace():
    assert StoreUpdate(upi_id="  greenland@upi  ").upi_id == "greenland@upi"


@pytest.mark.parametrize("cleared", ["", "   ", None])
def test_clearing_the_field_means_no_payee_not_an_error(cleared):
    # The admin form sends "" when the box is emptied; that is "no UPI payee",
    # which is legitimate for a store that only takes cash on delivery.
    assert StoreUpdate(upi_id=cleared).upi_id is None


def test_upi_id_is_optional_and_unset_stays_unset():
    # The endpoint patches with exclude_unset, so an untouched field must not
    # appear in the dump and overwrite a good stored value with None.
    assert "upi_id" not in StoreUpdate(name="Greenland").model_dump(exclude_unset=True)
