"""Pydantic schemas for user management."""

from pydantic import Field

from app.models.user import UserRole
from app.schemas.common import BaseSchema


class UserCreate(BaseSchema):
    email: str = Field(max_length=255)
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=6, max_length=128)
    role: UserRole


class UserRead(BaseSchema):
    id: int
    store_id: int
    email: str
    full_name: str
    role: UserRole
    is_active: bool


class UserUpdate(BaseSchema):
    role: UserRole | None = None
    is_active: bool | None = None
