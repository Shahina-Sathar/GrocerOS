from decimal import Decimal

from pydantic import Field

from app.schemas.common import BaseSchema


class WhatsAppConfigCreate(BaseSchema):
    phone_number_id: str = Field(..., max_length=100)
    access_token: str = Field(..., min_length=10)
    business_account_id: str = Field(..., max_length=100)
    verify_token: str = Field(..., max_length=100)
    catalog_id: str | None = Field(None, max_length=100)
    delivery_radius_km: Decimal = Field(7.0, ge=0.1, le=100.0)
    is_mock_mode: bool = True


class WhatsAppConfigRead(BaseSchema):
    id: int
    store_id: int
    phone_number_id: str
    business_account_id: str
    verify_token: str
    catalog_id: str | None = None
    delivery_radius_km: Decimal
    is_whatsapp_enabled: bool
    is_mock_mode: bool


class WhatsAppConfigUpdate(BaseSchema):
    phone_number_id: str | None = Field(None, max_length=100)
    access_token: str | None = Field(None, min_length=10)
    business_account_id: str | None = Field(None, max_length=100)
    verify_token: str | None = Field(None, max_length=100)
    catalog_id: str | None = Field(None, max_length=100)
    delivery_radius_km: Decimal | None = Field(None, ge=0.1, le=100.0)
    is_whatsapp_enabled: bool | None = None
    is_mock_mode: bool | None = None
