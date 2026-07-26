from app.schemas.common import BaseSchema


class UnitCreate(BaseSchema):
    name: str
    symbol: str
    allows_decimal: bool = False


class UnitRead(BaseSchema):
    id: int
    store_id: int
    name: str
    symbol: str
    allows_decimal: bool
