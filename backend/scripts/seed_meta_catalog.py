"""Seed / update the Meta Commerce catalog configuration for a store.

Idempotent: safe to run repeatedly.

- Finds the target store (by store_id, or by name "Greenland Supermarket").
- If a store_whatsapp_configs row exists, updates only the catalog_id (and
  phone_number_id if it is empty). Never touches an existing access token.
- If no row exists, creates one with placeholder credentials (mock mode) so
  the Meta integration can be exercised before real credentials are entered
  via the WhatsApp Setup page.

Usage:
    cd backend
    .venv/bin/python scripts/seed_meta_catalog.py            # store 12 / Greenland
    .venv/bin/python scripts/seed_meta_catalog.py --store 5  # specific store
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
from decimal import Decimal
from pathlib import Path

# Ensure the backend root is importable when run as a plain script.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.encryption import encrypt_value
from app.db.session import AsyncSessionLocal
from app.models.store import Store
from app.models.store_whatsapp_config import StoreWhatsAppConfig

logger = logging.getLogger(__name__)

# Catalog ID for Greenland Supermarket (from Meta Commerce Manager).
DEFAULT_CATALOG_ID = "2056406215238982"
# Phone Number ID for the WhatsApp Business number.
DEFAULT_PHONE_NUMBER_ID = "1301005069758010"
DEFAULT_STORE_NAME = "Greenland Supermarket"


async def _find_store(session: AsyncSession, store_id: int | None) -> Store | None:
    if store_id is not None:
        return await session.get(Store, store_id)
    result = await session.execute(select(Store).where(Store.name == DEFAULT_STORE_NAME))
    return result.scalar_one_or_none()


async def upsert_config(session: AsyncSession, store: Store, catalog_id: str, phone_number_id: str) -> tuple[StoreWhatsAppConfig, bool]:
    """Return (config, created_flag). Never overwrites an existing access token."""
    result = await session.execute(
        select(StoreWhatsAppConfig).where(StoreWhatsAppConfig.store_id == store.id)
    )
    config = result.scalar_one_or_none()

    if config is None:
        config = StoreWhatsAppConfig(
            store_id=store.id,
            phone_number_id=phone_number_id,
            # Placeholder token; replace via WhatsApp Setup page with the real
            # system-user token (encrypted at rest with SECRET_KEY).
            access_token=encrypt_value("placeholder_system_user_token"),
            business_account_id="placeholder_waba_id",
            verify_token="groceros_verify_token_dev",
            catalog_id=catalog_id,
            delivery_radius_km=Decimal("7.0"),
            is_whatsapp_enabled=False,
            is_mock_mode=True,
        )
        session.add(config)
        await session.commit()
        await session.refresh(config)
        return config, True

    # Row exists: update only catalog_id (and phone_number_id if empty).
    changed = False
    if config.catalog_id != catalog_id:
        config.catalog_id = catalog_id
        changed = True
    if not config.phone_number_id:
        config.phone_number_id = phone_number_id
        changed = True
    if changed:
        await session.commit()
        await session.refresh(config)
    return config, False


async def main(store_id: int | None) -> None:
    async with AsyncSessionLocal() as session:
        store = await _find_store(session, store_id)
        if store is None:
            logger.error("Store not found (store_id=%s, name=%r). Aborting.", store_id, DEFAULT_STORE_NAME)
            return

        config, created = await upsert_config(session, store, DEFAULT_CATALOG_ID, DEFAULT_PHONE_NUMBER_ID)
        action = "created" if created else "updated"
        logger.info(
            "%s whatsapp config for store %s (%s): catalog_id=%s phone=%s mock=%s enabled=%s",
            action,
            store.id,
            store.name,
            config.catalog_id,
            config.phone_number_id,
            config.is_mock_mode,
            config.is_whatsapp_enabled,
        )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=int, default=None, help="Target store_id (default: Greenland Supermarket by name)")
    args = parser.parse_args()
    asyncio.run(main(args.store))