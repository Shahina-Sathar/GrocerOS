"""WhatsApp webhook endpoints.

- GET /webhook: Meta verification handshake (multi-tenant by verify_token)
- POST /webhook: Receive incoming WhatsApp messages (multi-tenant by phone_number_id)
"""

from __future__ import annotations

import hashlib
import hmac
import json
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

# Meta signs every webhook POST with the app secret and sends the digest here.
SIGNATURE_HEADER = "X-Hub-Signature-256"


def signature_is_valid(raw_body: bytes, header_value: str | None, app_secret: str) -> bool:
    """Whether `header_value` is Meta's HMAC of exactly these body bytes.

    Meta sends ``sha256=<hex digest>``, the digest being HMAC-SHA256 of the raw
    request body keyed by the app secret. It has to be checked against the bytes
    as received: re-serialising the parsed JSON reorders keys and changes
    whitespace, so the digest would never match.
    """
    if not header_value or not app_secret:
        return False
    algorithm, _, received = header_value.partition("=")
    if algorithm != "sha256":
        return False
    # Header values decode as latin-1, and compare_digest raises TypeError on
    # anything non-ASCII — so reject what cannot be a hex digest up front
    # rather than letting a hostile header turn into a 500.
    if len(received) != hashlib.sha256().digest_size * 2:
        return False
    if any(char not in "0123456789abcdefABCDEF" for char in received):
        return False
    expected = hmac.new(app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    # Constant-time: a plain == leaks how much of the digest matched.
    return hmac.compare_digest(expected, received.lower())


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
    """Receive incoming WhatsApp messages — route by phone_number_id in the payload.

    The payload is authenticated by its `X-Hub-Signature-256` HMAC before any of
    it is believed. That matters because the tenant is chosen by a
    `phone_number_id` read out of the body: without the signature check, anyone
    who learned a store's phone_number_id could post messages that the system
    would act on as if that store's customer had sent them.
    """
    # Platform-level kill switch, checked before doing any crypto.
    if not settings.whatsapp_platform_enabled:
        logger.info("WhatsApp platform globally disabled, returning 200 OK")
        return {"status": "ok"}

    # Bytes, not request.json(): the signature covers exactly what Meta sent.
    raw_body = await request.body()

    # Fail closed. An unverified payload is an unauthenticated stranger telling
    # us a customer placed an order, and the tenant it would be attributed to
    # is read straight out of that same unverified body.
    #
    # This used to fail open when META_APP_SECRET was unset, so that enabling
    # verification could not take a live integration down on deploy. The secret
    # is set now, so that allowance is gone: no secret means no webhook, which
    # is a loud, obvious failure rather than a silent open door.
    app_secret = settings.meta_app_secret
    if not app_secret:
        logger.error(
            "META_APP_SECRET is not set, so no WhatsApp webhook can be verified "
            "and all of them are being rejected. Set it in the environment and "
            "restart to restore WhatsApp ordering."
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Webhook verification is not configured",
        )

    if not signature_is_valid(raw_body, request.headers.get(SIGNATURE_HEADER), app_secret):
        # Deliberately not 200: a rejected payload is never "received".
        logger.warning("Rejected a WhatsApp webhook with a bad or missing %s", SIGNATURE_HEADER)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Invalid webhook signature"
        )

    try:
        payload = json.loads(raw_body)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON payload")
    if not isinstance(payload, dict):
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
