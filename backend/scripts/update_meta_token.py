"""Update the encrypted Meta access token for a store's WhatsApp config.

Idempotent: safe to run repeatedly. Only touches `access_token` — all other
fields (catalog_id, phone_number_id, verify_token, etc.) are left untouched.

The new token is read from the environment variable `META_ACCESS_TOKEN` so it
never appears on the command line or in git history.

Usage:
    cd backend
    META_ACCESS_TOKEN=EAAG... .venv/bin/python scripts/update_meta_token.py
    META_ACCESS_TOKEN=EAAG... .venv/bin/python scripts/update_meta_token.py --store 5
    META_ACCESS_TOKEN=EAAG... .venv/bin/python scripts/update_meta_token.py --dry-run
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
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

DEFAULT_STORE_NAME = "Greenland Supermarket"


async def _find_store(session: AsyncSession, store_id: int | None) -> Store | None:
    if store_id is not None:
        return await session.get(Store, store_id)
    result = await session.execute(select(Store).where(Store.name == DEFAULT_STORE_NAME))
    return result.scalar_one_or_none()


async def update_token(session: AsyncSession, store: Store, token: str, dry_run: bool) -> tuple[StoreWhatsAppConfig, bool]:
    """Encrypt and store the new access token. Returns (config, would_change)."""
    result = await session.execute(
        select(StoreWhatsAppConfig).where(StoreWhatsAppConfig.store_id == store.id)
    )
    config = result.scalar_one_or_none()
    if config is None:
        logger.error("No whatsapp config row for store %s (%s). Run seed_meta_catalog.py first.", store.id, store.name)
        raise SystemExit(1)

    new_encrypted = encrypt_value(token)
    changed = config.access_token != new_encrypted

    if dry_run:
        logger.info("DRY-RUN: would update access_token for store %s (%s)", store.id, store.name)
        return config, changed

    config.access_token = new_encrypted
    await session.commit()
    await session.refresh(config)
    return config, changed


async def main(store_id: int | None, token: str, dry_run: bool) -> None:
    async with AsyncSessionLocal() as session:
        store = await _find_store(session, store_id)
        if store is None:
            logger.error("Store not found (store_id=%s, name=%r). Aborting.", store_id, DEFAULT_STORE_NAME)
            raise SystemExit(1)

        config, changed = await update_token(session, store, token, dry_run)
        action = "updated" if changed else "unchanged (same token already stored)"
        if dry_run:
            action = "would update" if changed else "no change needed"
        logger.info(
            "%s access_token for store %s (%s): phone=%s catalog=%s mock=%s enabled=%s",
            action,
            store.id,
            store.name,
            config.phone_number_id,
            config.catalog_id,
            config.is_mock_mode,
            config.is_whatsapp_enabled,
        )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=int, default=None, help="Target store_id (default: Greenland Supermarket by name)")
    parser.add_argument("--dry-run", action="store_true", help="Encrypt and report without writing to the database")
    args = parser.parse_args()

    token = os.environ.get("META_ACCESS_TOKEN", "").strip()
    if not token:
        logger.error("META_ACCESS_TOKEN environment variable is required.")
        raise SystemExit(1)

    asyncio.run(main(args.store, token, args.dry_run))