from app.schemas.common import BaseSchema


class SupplierBase(BaseSchema):
    name: str
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    notes: str | None = None


class SupplierCreate(SupplierBase):
    pass


class SupplierUpdate(BaseSchema):
    name: str | None = None
    phone: str | None = None
    email: str | None = None
    address: str | None = None
    notes: str | None = None
    is_active: bool | None = None


class SupplierRead(SupplierBase):
    id: int
    store_id: int
    is_active: bool
