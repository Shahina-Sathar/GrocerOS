"""Diagnose Meta catalog + WhatsApp access using the stored store credentials.

Read-only: never writes to Meta or the database. Prints what the stored
access token can and cannot reach, so permission problems are easy to spot.

Usage:
    cd backend
    .venv/bin/python scripts/check_meta_catalog.py
    .venv/bin/python scripts/check_meta_catalog.py --store 5
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

# Ensure the backend root is importable when run as a plain script.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.encryption import decrypt_value
from app.db.session import AsyncSessionLocal
from app.models.store import Store
from app.models.store_whatsapp_config import StoreWhatsAppConfig

logger = logging.getLogger(__name__)

DEFAULT_STORE_NAME = "Greenland Supermarket"
GRAPH_API_BASE = "https://graph.facebook.com/v21.0"


async def _find_store(session: AsyncSession, store_id: int | None) -> Store | None:
    if store_id is not None:
        return await session.get(Store, store_id)
    result = await session.execute(select(Store).where(Store.name == DEFAULT_STORE_NAME))
    return result.scalar_one_or_none()


async def _probe(client: httpx.AsyncClient, token: str, path: str, label: str, fields: str | None = None) -> None:
    params = {"access_token": token}
    if fields:
        params["fields"] = fields
    try:
        resp = await client.get(f"{GRAPH_API_BASE}/{path}", params=params, timeout=20)
        data = resp.json()
        if resp.status_code == 200:
            print(f"✅ {label}: OK -> {json.dumps(data)[:300]}")
        else:
            err = data.get("error", {})
            print(
                f"❌ {label}: {err.get('code')}/{err.get('error_subcode')} "
                f"{err.get('message', '')[:200]}"
            )
    except Exception as e:  # noqa: BLE001
        print(f"❌ {label}: request failed: {e}")


async def main(store_id: int | None) -> None:
    async with AsyncSessionLocal() as session:
        store = await _find_store(session, store_id)
        if store is None:
            logger.error("Store not found (store_id=%s, name=%r).", store_id, DEFAULT_STORE_NAME)
            raise SystemExit(1)

        result = await session.execute(
            select(StoreWhatsAppConfig).where(StoreWhatsAppConfig.store_id == store.id)
        )
        config = result.scalar_one_or_none()
        if config is None:
            logger.error("No whatsapp config for store %s (%s).", store.id, store.name)
            raise SystemExit(1)

        try:
            token = decrypt_value(config.access_token)
        except Exception:
            logger.exception("Failed to decrypt access token for store %s", store.id)
            raise SystemExit(1)

        print(f"Store: {store.id} ({store.name})")
        print(f"Catalog ID:      {config.catalog_id}")
        print(f"Phone Number ID: {config.phone_number_id}")
        print(f"WABA ID:         {config.business_account_id}")
        print(f"Token: len={len(token)} prefix={token[:6]}... (never printed in full)\n")

    async with httpx.AsyncClient() as client:
        await _probe(client, token, "me", "Token identity")
        await _probe(client, token, config.phone_number_id, "Phone Number (business profile)")
        await _probe(client, token, config.business_account_id, "WABA", "name,id")
        if config.catalog_id:
            await _probe(client, token, config.catalog_id, "Catalog (product_count)", "name,id,product_count")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", type=int, default=None, help="Target store_id (default: Greenland Supermarket by name)")
    args = parser.parse_args()
    asyncio.run(main(args.store))