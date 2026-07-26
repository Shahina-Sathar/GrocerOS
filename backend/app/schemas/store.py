from app.schemas.common import BaseSchema


class StoreRead(BaseSchema):
    id: int
    name: str
    phone: str | None = None
    address: str | None = None
    is_active: bool
