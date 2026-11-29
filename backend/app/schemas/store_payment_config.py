"""Schemas for a store's payment gateway credentials.

The secret key is write-only throughout: it goes in, it is never read back out.
A merchant who loses it regenerates it in the Cashfree dashboard rather than
recovering it from here, which means a compromised admin session cannot be used
to harvest live payment credentials.
"""

from pydantic import Field

from app.schemas.common import BaseSchema

PROVIDERS = ("cashfree",)


class PaymentConfigCreate(BaseSchema):
    app_id: str = Field(..., min_length=3, max_length=100)
    secret_key: str = Field(..., min_length=10)
    provider: str = Field("cashfree", max_length=20)
    is_test_mode: bool = True


class PaymentConfigUpdate(BaseSchema):
    app_id: str | None = Field(None, min_length=3, max_length=100)
    # Omit to leave the stored secret untouched; send a new one to replace it.
    secret_key: str | None = Field(None, min_length=10)
    provider: str | None = Field(None, max_length=20)
    is_payments_enabled: bool | None = None
    is_test_mode: bool | None = None


class PaymentConfigRead(BaseSchema):
    """What the admin UI gets back. Note the absence of `secret_key`."""

    id: int
    store_id: int
    provider: str
    app_id: str
    is_payments_enabled: bool
    is_test_mode: bool
    # So the form can say "a key is saved" without revealing any of it.
    has_secret_key: bool = True
