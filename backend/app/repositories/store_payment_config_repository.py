"""Storage for per-store payment gateway credentials.

Encryption happens here, not in the model, matching
`store_whatsapp_config_repository`. Nothing above this layer ever handles
ciphertext, and nothing below it ever sees plaintext.
"""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.encryption import encrypt_value
from app.models.store_payment_config import StorePaymentConfig
from app.schemas.store_payment_config import PaymentConfigCreate, PaymentConfigUpdate


async def get_config_by_store_id(
    session: AsyncSession, store_id: int
) -> StorePaymentConfig | None:
    result = await session.execute(
        select(StorePaymentConfig).where(StorePaymentConfig.store_id == store_id)
    )
    return result.scalar_one_or_none()


async def create_config(
    session: AsyncSession, store_id: int, data: PaymentConfigCreate
) -> StorePaymentConfig:
    config = StorePaymentConfig(
        store_id=store_id,
        provider=data.provider,
        app_id=data.app_id.strip(),
        secret_key=encrypt_value(data.secret_key.strip()),
        is_test_mode=data.is_test_mode,
        # Never enabled on creation: a merchant tests the keys first.
        is_payments_enabled=False,
    )
    session.add(config)
    await session.commit()
    await session.refresh(config)
    return config


async def update_config(
    session: AsyncSession, config: StorePaymentConfig, data: PaymentConfigUpdate
) -> StorePaymentConfig:
    update_data = data.model_dump(exclude_unset=True)

    # An omitted secret means "leave it alone" — the form cannot read the
    # stored one back, so it has nothing to resubmit.
    secret = update_data.pop("secret_key", None)
    if secret:
        update_data["secret_key"] = encrypt_value(secret.strip())

    if "app_id" in update_data and update_data["app_id"]:
        update_data["app_id"] = update_data["app_id"].strip()

    for field, value in update_data.items():
        setattr(config, field, value)

    await session.commit()
    await session.refresh(config)
    return config


async def delete_config(session: AsyncSession, config: StorePaymentConfig) -> None:
    await session.delete(config)
    await session.commit()
