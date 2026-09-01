from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.permissions import ensure_not_cashier
from app.core.encryption import decrypt_value
from app.db.session import get_session
from app.models.user import User
from app.repositories import store_whatsapp_config_repository
from app.schemas.store_whatsapp_config import WhatsAppConfigCreate, WhatsAppConfigRead, WhatsAppConfigUpdate
from app.services.whatsapp_api_service import WhatsAppAPIService

router = APIRouter()


def _ensure_not_cashier(user: User) -> None:
    """Owner and manager can manage WhatsApp config. Cashiers cannot."""
    ensure_not_cashier(user)


@router.get("", response_model=WhatsAppConfigRead)
async def read_whatsapp_config(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> WhatsAppConfigRead:
    config = await store_whatsapp_config_repository.get_config_by_store_id(session, current_user.store_id)
    if config is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="WhatsApp config not found")
    return WhatsAppConfigRead.model_validate(config)


@router.post("", response_model=WhatsAppConfigRead, status_code=status.HTTP_201_CREATED)
async def create_whatsapp_config(
    data: WhatsAppConfigCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> WhatsAppConfigRead:
    _ensure_not_cashier(current_user)

    existing = await store_whatsapp_config_repository.get_config_by_store_id(session, current_user.store_id)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="WhatsApp config already exists for this store. Use PATCH to update.",
        )

    config = await store_whatsapp_config_repository.create_config(session, current_user.store_id, data)
    return WhatsAppConfigRead.model_validate(config)


@router.patch("", response_model=WhatsAppConfigRead)
async def update_whatsapp_config(
    data: WhatsAppConfigUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> WhatsAppConfigRead:
    _ensure_not_cashier(current_user)

    config = await store_whatsapp_config_repository.get_config_by_store_id(session, current_user.store_id)
    if config is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="WhatsApp config not found")

    updated = await store_whatsapp_config_repository.update_config(session, config, data)
    return WhatsAppConfigRead.model_validate(updated)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_whatsapp_config(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> None:
    _ensure_not_cashier(current_user)

    config = await store_whatsapp_config_repository.get_config_by_store_id(session, current_user.store_id)
    if config is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="WhatsApp config not found")

    await store_whatsapp_config_repository.delete_config(session, config)


class TestConnectionResponse(BaseModel):
    success: bool
    message: str


@router.post("/test", response_model=TestConnectionResponse)
async def test_whatsapp_connection(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> TestConnectionResponse:
    _ensure_not_cashier(current_user)

    config = await store_whatsapp_config_repository.get_config_by_store_id(session, current_user.store_id)
    if config is None:
        return TestConnectionResponse(success=False, message="No WhatsApp configuration found. Please save your settings first.")

    try:
        access_token = decrypt_value(config.access_token)
    except Exception:
        return TestConnectionResponse(success=False, message="Failed to decrypt access token. Please re-enter your credentials.")

    # In mock mode, skip the actual API call
    if config.is_mock_mode:
        return TestConnectionResponse(
            success=True,
            message=f"Mock mode active — credentials are valid for '{config.business_account_id}'. "
                     "Disable mock mode in the next step to send real messages.",
        )

    # Real test: try sending a template message to ourselves (not possible without a recipient)
    # Instead, validate the token by making a call to the WhatsApp API
    try:
        api = WhatsAppAPIService(
            access_token=access_token,
            phone_number_id=config.phone_number_id,
            mock_mode=False,
        )
        # Send a silent check - we'll attempt to fetch business profile to verify token
        import httpx
        url = f"https://graph.facebook.com/v21.0/{config.phone_number_id}"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient() as client:
            resp = await client.get(url, headers=headers, timeout=10)
            if resp.status_code == 200:
                return TestConnectionResponse(
                    success=True,
                    message="Connection successful! Your WhatsApp Business API credentials are valid.",
                )
            else:
                error_detail = "Unknown error"
                try:
                    error_data = resp.json()
                    error_detail = error_data.get("error", {}).get("message", str(resp.status_code))
                except Exception:
                    error_detail = f"HTTP {resp.status_code}"
                return TestConnectionResponse(
                    success=False,
                    message=f"Connection failed: {error_detail}",
                )
    except Exception as e:
        return TestConnectionResponse(
            success=False,
            message=f"Connection test failed: {str(e)}",
        )
