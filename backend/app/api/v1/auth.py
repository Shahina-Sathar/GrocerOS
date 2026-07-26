from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.schemas.onboarding import StoreRegistration, StoreRegistrationRead
from app.schemas.token import Token
from app.schemas.user import UserRead
from app.services.auth_service import authenticate_user, create_user_access_token
from app.services.onboarding_service import register_store_with_owner

router = APIRouter()


@router.post("/register-store", response_model=StoreRegistrationRead, status_code=status.HTTP_201_CREATED)
async def register_store(
    registration_in: StoreRegistration,
    session: AsyncSession = Depends(get_session),
) -> StoreRegistrationRead:
    store, owner, token = await register_store_with_owner(session, registration_in)
    return StoreRegistrationRead(store=store, owner=owner, token=token)


@router.post("/login", response_model=Token)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    session: AsyncSession = Depends(get_session),
) -> Token:
    user = await authenticate_user(session, form_data.username, form_data.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(access_token=create_user_access_token(user), token_type="bearer")


@router.get("/me", response_model=UserRead)
async def read_current_user(current_user: User = Depends(get_current_user)) -> User:
    return current_user
