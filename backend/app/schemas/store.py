from decimal import Decimal

from pydantic import Field, field_validator

from app.schemas.common import BaseSchema
from app.utils.upi import vpa_problem


def _check_vpa(value: str | None) -> str | None:
    """Reject a UPI address that would corrupt the links built from it.

    Cleared in the admin form arrives as "", which means "no UPI payee" rather
    than an invalid one, so it normalises to None alongside the real checks.
    """
    if value is None:
        return None
    trimmed = value.strip()
    if not trimmed:
        return None
    problem = vpa_problem(trimmed)
    if problem is not None:
        raise ValueError(f"UPI ID {problem}")
    return trimmed


class StoreRead(BaseSchema):
    id: int
    name: str
    phone: str | None = None
    address: str | None = None
    is_active: bool
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    open_hour: int
    close_hour: int
    notification_phone: str | None = None
    notification_phone_2: str | None = None
    storefront_url: str | None = None
    upi_id: str | None = None
    upi_name: str | None = None
    logo_url: str | None = None
    tagline: str | None = None


class StoreUpdate(BaseSchema):
    name: str | None = Field(None, min_length=1, max_length=120)
    phone: str | None = Field(None, max_length=30)
    address: str | None = Field(None, max_length=255)
    latitude: Decimal | None = Field(None, ge=-90, le=90)
    longitude: Decimal | None = Field(None, ge=-180, le=180)
    open_hour: int | None = Field(None, ge=0, le=23)
    close_hour: int | None = Field(None, ge=0, le=23)
    notification_phone: str | None = Field(None, max_length=30)
    notification_phone_2: str | None = Field(None, max_length=30)
    storefront_url: str | None = Field(None, max_length=500)
    upi_id: str | None = Field(None, max_length=100)
    upi_name: str | None = Field(None, max_length=120)
    logo_url: str | None = Field(None, max_length=500)
    tagline: str | None = Field(None, max_length=200)

    _validate_upi_id = field_validator("upi_id")(_check_vpa)
