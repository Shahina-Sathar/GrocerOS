from app.schemas.common import BaseSchema


class CategoryCreate(BaseSchema):
    name: str


class CategoryRead(BaseSchema):
    id: int
    store_id: int
    name: str
