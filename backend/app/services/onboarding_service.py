from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, get_password_hash
from app.models.category import Category
from app.models.store import Store
from app.models.unit import Unit
from app.models.user import User, UserRole
from app.repositories.user_repository import get_user_by_email
from app.schemas.onboarding import StoreRegistration
from app.schemas.token import Token

default_categories = ["Grains", "Staples", "Dairy", "Snacks", "Cleaning", "General"]
default_units = [
    ("Kilogram", "kg", True),
    ("Gram", "g", True),
    ("Litre", "l", True),
    ("Piece", "pcs", False),
    ("Packet", "pkt", False),
]


async def register_store_with_owner(session: AsyncSession, data: StoreRegistration) -> tuple[Store, User, Token]:
    existing_user = await get_user_by_email(session, data.owner_email)
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists",
        )

    store = Store(
        name=data.store_name.strip(),
        phone=_clean_optional(data.store_phone),
        address=_clean_optional(data.store_address),
    )
    session.add(store)
    await session.flush()

    owner = User(
        store_id=store.id,
        email=data.owner_email.lower(),
        full_name=data.owner_name.strip(),
        hashed_password=get_password_hash(data.owner_password),
        role=UserRole.OWNER,
    )
    session.add(owner)

    session.add_all(Category(store_id=store.id, name=name) for name in default_categories)
    session.add_all(
        Unit(store_id=store.id, name=name, symbol=symbol, allows_decimal=allows_decimal)
        for name, symbol, allows_decimal in default_units
    )

    await session.commit()
    await session.refresh(store)
    await session.refresh(owner)

    token = Token(access_token=create_access_token(str(owner.id)), token_type="bearer")
    return store, owner, token


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None
