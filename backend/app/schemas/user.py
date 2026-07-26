from app.models.user import UserRole
from app.schemas.common import BaseSchema


class UserRead(BaseSchema):
    id: int
    store_id: int
    email: str
    full_name: str
    role: UserRole
    is_active: bool
