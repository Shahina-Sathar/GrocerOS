"""WhatsApp webhook endpoints.

- GET /webhook: Meta verification handshake (multi-tenant by verify_token)
- POST /webhook: Receive incoming WhatsApp messages (multi-tenant by phone_number_id)
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.session import get_session
from app.models.store_whatsapp_config import StoreWhatsAppConfig
from app.services.whatsapp_webhook_service import handle_webhook_payload

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/webhook")
async def verify_webhook(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """Meta verification handshake — route by verify_token to the correct store."""
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge")

    if mode != "subscribe" or not token:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid verification request")

    # Look up store by verify_token
    result = await session.execute(
        select(StoreWhatsAppConfig).where(StoreWhatsAppConfig.verify_token == token)
    )
    config = result.scalar_one_or_none()
    if not config:
        logger.warning("WhatsApp webhook verification failed for token: %s...", token[:10] if token else "none")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verification failed")

    logger.info("WhatsApp webhook verified for store %s", config.store_id)
    return int(challenge) if challenge else 200


@router.post("/webhook")
async def receive_webhook(
    request: Request,
    session: AsyncSession = Depends(get_session),
):
    """Receive incoming WhatsApp messages — route by phone_number_id in the payload."""
    # Platform-level kill switch
    if not settings.whatsapp_platform_enabled:
        logger.info("WhatsApp platform globally disabled, returning 200 OK")
        return {"status": "ok"}

    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload")

    logger.debug("WhatsApp webhook received: %s", payload)

    # Extract phone_number_id from payload and look up store
    phone_number_id = _extract_phone_number_id(payload)
    if not phone_number_id:
        logger.warning("No phone_number_id found in webhook payload")
        return {"status": "ok"}

    result = await session.execute(
        select(StoreWhatsAppConfig).where(StoreWhatsAppConfig.phone_number_id == phone_number_id)
    )
    config = result.scalar_one_or_none()
    if not config:
        logger.warning("No store found for phone_number_id: %s", phone_number_id)
        return {"status": "ok"}

    if not config.is_whatsapp_enabled:
        logger.info("WhatsApp disabled for store %s", config.store_id)
        return {"status": "ok"}

    store_id = config.store_id

    try:
        await handle_webhook_payload(session, store_id, payload)
    except Exception:
        logger.exception("Failed to process WhatsApp webhook for store %s", store_id)

    # Meta requires a 200 OK response quickly
    return {"status": "ok"}


def _extract_phone_number_id(payload: dict) -> str | None:
    """Extract phone_number_id from Meta webhook payload."""
    try:
        for entry in payload.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})
                metadata = value.get("metadata", {})
                pnid = metadata.get("phone_number_id")
                if pnid:
                    return str(pnid)
    except Exception:
        pass
    return None
