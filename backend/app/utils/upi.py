"""Shared checks for UPI payee addresses (VPAs).

A store's `upi_id` is interpolated **raw** into the `pa=` slot of every
`upi://pay?…` link and QR we generate — deliberately, because percent-encoding
the "@" makes some UPI apps read `abc%40upi` as "abc 40upi" and refuse the
payment. Raw interpolation means a stray URL metacharacter in the stored value
silently corrupts the link instead of being escaped:

    "a@x&am=1"  ->  a second `am` parameter, so the app may charge the wrong sum
    "a@x#frag"  ->  everything after "#" becomes a fragment, dropping am/cu/tn
    "a@x y"     ->  a malformed link some apps reject and others truncate
    an embedded newline -> also written straight into the log line

None of that surfaces an error anywhere: checkout simply stops working. Hence a
check at both ends — rejected at the API when an admin saves it, and treated as
missing when building a link, for rows written before this existed or by hand.

This rejects what breaks a URL rather than matching a VPA grammar. Handles are
issued by banks and PSPs and new ones appear regularly, so an allowlist pattern
would eventually refuse a legitimate address; the real hole is a short list of
characters.
"""

from __future__ import annotations

# Characters that change the meaning of the query string they sit in, plus "%",
# which would make an already-raw value look partly encoded.
_FORBIDDEN = {
    "&": "an ampersand",
    "#": "a hash",
    "?": "a question mark",
    "/": "a slash",
    "%": "a percent sign",
    " ": "a space",
}


def vpa_problem(value: str) -> str | None:
    """Describe what is wrong with `value` as a UPI address, or None if it is fine.

    The return value is shown to whoever is editing store settings, so it names
    the offending character rather than restating the rules.
    """
    if not value:
        return "cannot be empty"

    for char in value:
        if char in _FORBIDDEN:
            return f"cannot contain {_FORBIDDEN[char]}"
        # Control characters (newlines and tabs especially) arrive via paste.
        if ord(char) < 0x20 or ord(char) == 0x7F:
            return "cannot contain line breaks or control characters"

    if value.count("@") != 1:
        return "must contain exactly one @, as in yourname@bank"

    name, _, handle = value.partition("@")
    if not name or not handle:
        return "needs text on both sides of the @, as in yourname@bank"

    return None


def is_valid_vpa(value: str) -> bool:
    """Whether `value` is safe to interpolate into a `upi://pay?pa=…` link."""
    return vpa_problem(value) is None
