from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.encryption import decrypt_value, encrypt_value
from app.models.store_whatsapp_config import StoreWhatsAppConfig
from app.schemas.store_whatsapp_config import WhatsAppConfigCreate, WhatsAppConfigUpdate


async def get_config_by_store_id(session: AsyncSession, store_id: int) -> StoreWhatsAppConfig | None:
    result = await session.execute(
        select(StoreWhatsAppConfig).where(StoreWhatsAppConfig.store_id == store_id)
    )
    return result.scalar_one_or_none()


async def get_config_by_phone_number_id(session: AsyncSession, phone_number_id: str) -> StoreWhatsAppConfig | None:
    result = await session.execute(
        select(StoreWhatsAppConfig).where(StoreWhatsAppConfig.phone_number_id == phone_number_id)
    )
    return result.scalar_one_or_none()


async def create_config(
    session: AsyncSession, store_id: int, data: WhatsAppConfigCreate
) -> StoreWhatsAppConfig:
    config = StoreWhatsAppConfig(
        store_id=store_id,
        phone_number_id=data.phone_number_id,
        access_token=encrypt_value(data.access_token),
        business_account_id=data.business_account_id,
        verify_token=data.verify_token,
        catalog_id=data.catalog_id,
        delivery_radius_km=data.delivery_radius_km,
        is_mock_mode=data.is_mock_mode,
    )
    session.add(config)
    await session.commit()
    await session.refresh(config)
    return config


async def update_config(
    session: AsyncSession, config: StoreWhatsAppConfig, data: WhatsAppConfigUpdate
) -> StoreWhatsAppConfig:
    update_data = data.model_dump(exclude_unset=True)

    if "access_token" in update_data and update_data["access_token"] is not None:
        update_data["access_token"] = encrypt_value(update_data["access_token"])

    for field, value in update_data.items():
        setattr(config, field, value)
    await session.commit()
    await session.refresh(config)
    return config


async def delete_config(session: AsyncSession, config: StoreWhatsAppConfig) -> None:
    await session.delete(config)
    await session.commit()
