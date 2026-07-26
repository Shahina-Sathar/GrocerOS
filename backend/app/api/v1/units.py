from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.db.session import get_session
from app.models.user import User, UserRole
from app.repositories.unit_repository import list_units
from app.schemas.unit import UnitCreate, UnitRead
from app.services.catalog_service import create_unit

router = APIRouter()


@router.get("", response_model=list[UnitRead])
async def read_units(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return await list_units(session, current_user.store_id)


@router.post("", response_model=UnitRead, status_code=status.HTTP_201_CREATED)
async def create_unit_endpoint(
    unit_in: UnitCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    _ensure_can_manage_catalog(current_user)
    return await create_unit(session, current_user.store_id, unit_in)


def _ensure_can_manage_catalog(user: User) -> None:
    if user.role == UserRole.CASHIER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")
