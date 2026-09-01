"""Meta integration admin endpoints.

Provides catalog synchronization and feed generation for store admins.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.permissions import ensure_not_cashier
from app.db.session import get_session
from app.integrations.meta.catalog_sync import sync_all_products
from app.models.user import User

router = APIRouter()


@router.post("/catalog/sync")
async def sync_catalog(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Trigger a full product sync to the Meta catalog (owner/manager only)."""
    ensure_not_cashier(current_user)
    result = await sync_all_products(session, current_user.store_id)
    if not result.get("success"):
        raise HTTPException(status_code=400, detail=result.get("error", "Sync failed"))
    return result


@router.get("/catalog/status")
async def catalog_status(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """Get catalog sync status for the current store."""
    from sqlalchemy import func, select

    from app.models.product import Product
    from app.models.store_whatsapp_config import StoreWhatsAppConfig

    config_result = await session.execute(
        select(StoreWhatsAppConfig).where(StoreWhatsAppConfig.store_id == current_user.store_id)
    )
    config = config_result.scalar_one_or_none()

    total_result = await session.execute(
        select(func.count()).select_from(Product).where(
            Product.store_id == current_user.store_id,
            Product.is_active.is_(True),
        )
    )
    synced_result = await session.execute(
        select(func.count()).select_from(Product).where(
            Product.store_id == current_user.store_id,
            Product.is_active.is_(True),
            Product.synced_to_whatsapp.is_(True),
        )
    )

    return {
        "catalog_id": config.catalog_id if config else None,
        "is_whatsapp_enabled": config.is_whatsapp_enabled if config else False,
        "total_products": total_result.scalar() or 0,
        "synced_products": synced_result.scalar() or 0,
    }
