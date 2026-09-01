from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.permissions import ensure_not_cashier
from app.db.session import get_session
from app.models.user import User
from app.repositories import store_repository
from app.schemas.store import StoreRead, StoreUpdate

router = APIRouter()


@router.get("", response_model=StoreRead)
async def read_store(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> StoreRead:
    store = await store_repository.get_store(session, current_user.store_id)
    if store is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")
    return StoreRead.model_validate(store)


@router.patch("", response_model=StoreRead)
async def patch_store(
    data: StoreUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> StoreRead:
    ensure_not_cashier(current_user)
    store = await store_repository.get_store(session, current_user.store_id)
    if store is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")
    updated = await store_repository.update_store(session, store, data)
    return StoreRead.model_validate(updated)
