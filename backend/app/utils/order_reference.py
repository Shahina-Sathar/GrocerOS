"""The order number a customer is allowed to see.

A sale's primary key counts every sale the shop has ever rung up, so showing it
to a customer hands them the shop's order volume and lets them watch it move:
order #59 today and #66 next week says more about the business than any shop
would choose to publish. It is useful inside GrocerOS and nowhere else.

So customers get one of these instead - a short code with no sequence in it.

The alphabet leaves out 0/O, 1/I/L and U. The first two because a customer
reads this code down the phone to the shop and over a bad line "zero" and "oh"
are the same sound; U because it is the one letter that turns random strings
into words someone has to read out.

Six characters of a thirty-character alphabet is about 730 million codes. That
is not a security boundary and is not meant to be - the order page is
authorised by the cart token, and this code only has to be unguessable enough
that nobody stumbles onto a stranger's order, and short enough to say aloud.
"""

from __future__ import annotations

import secrets

#: No 0, O, 1, I, L or U. See the module docstring.
ALPHABET = "23456789ABCDEFGHJKMNPQRSTVWXYZ"
LENGTH = 6


def new_reference() -> str:
    """A fresh customer-facing order code.

    `secrets` rather than `random`: the codes appear in links sent over
    WhatsApp, and a predictable sequence would undo the point of having them.
    Uniqueness is enforced by the column's index, not here - a collision is a
    one-in-730-million retry, not something to coordinate over.
    """
    return "".join(secrets.choice(ALPHABET) for _ in range(LENGTH))


def looks_like_reference(value: str) -> bool:
    """Whether `value` has the shape of one of these codes.

    Used to tell a reference apart from a numeric sale id in a URL, so links
    already sent to customers keep working.
    """
    return (
        len(value) == LENGTH
        and not value.isdigit()
        and all(char in ALPHABET for char in value.upper())
    )
