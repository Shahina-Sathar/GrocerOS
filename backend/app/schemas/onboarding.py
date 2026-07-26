from pydantic import EmailStr, Field

from app.schemas.common import BaseSchema
from app.schemas.store import StoreRead
from app.schemas.token import Token
from app.schemas.user import UserRead


class StoreRegistration(BaseSchema):
    store_name: str = Field(min_length=1, max_length=120)
    store_phone: str | None = Field(default=None, max_length=30)
    store_address: str | None = Field(default=None, max_length=255)
    owner_name: str = Field(min_length=1, max_length=120)
    owner_email: EmailStr
    owner_password: str = Field(min_length=8, max_length=128)


class StoreRegistrationRead(BaseSchema):
    store: StoreRead
    owner: UserRead
    token: Token
