from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.db.session import get_session
from app.models.user import User, UserRole
from app.repositories.category_repository import list_categories
from app.schemas.category import CategoryCreate, CategoryRead
from app.services.catalog_service import create_category

router = APIRouter()


@router.get("", response_model=list[CategoryRead])
async def read_categories(
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return await list_categories(session, current_user.store_id)


@router.post("", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
async def create_category_endpoint(
    category_in: CategoryCreate,
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    _ensure_can_manage_catalog(current_user)
    return await create_category(session, current_user.store_id, category_in)


def _ensure_can_manage_catalog(user: User) -> None:
    if user.role == UserRole.CASHIER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")
