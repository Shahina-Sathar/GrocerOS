"""Admin endpoints for a store's payment gateway credentials.

Owner and manager only — these keys move money. Mirrors the WhatsApp config
endpoints, including the credential self-test, which is how a merchant finds
out they pasted the wrong key before a customer does.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.permissions import ensure_not_cashier
from app.db.session import get_session
from app.integrations.cashfree.client import CashfreeError
from app.models.user import User
from app.repositories import store_payment_config_repository as repo
from app.schemas.store_payment_config import (
    PaymentConfigCreate,
    PaymentConfigRead,
    PaymentConfigUpdate,
)
from app.services import payment_gateway_service

logger = logging.getLogger(__name__)
router = APIRouter()


class PaymentConfigTestResult(BaseModel):
    ok: bool
    detail: str


@router.get("", response_model=PaymentConfigRead)
async def read_payment_config(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> PaymentConfigRead:
    config = await repo.get_config_by_store_id(session, current_user.store_id)
    if config is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Payment config not found"
        )
    return PaymentConfigRead.model_validate(config)


@router.post("", response_model=PaymentConfigRead, status_code=status.HTTP_201_CREATED)
async def create_payment_config(
    data: PaymentConfigCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> PaymentConfigRead:
    ensure_not_cashier(current_user)

    existing = await repo.get_config_by_store_id(session, current_user.store_id)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Payment config already exists for this store. Use PATCH to update.",
        )

    config = await repo.create_config(session, current_user.store_id, data)
    return PaymentConfigRead.model_validate(config)


@router.patch("", response_model=PaymentConfigRead)
async def update_payment_config(
    data: PaymentConfigUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> PaymentConfigRead:
    ensure_not_cashier(current_user)

    config = await repo.get_config_by_store_id(session, current_user.store_id)
    if config is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Payment config not found"
        )

    config = await repo.update_config(session, config, data)
    return PaymentConfigRead.model_validate(config)


@router.post("/test", response_model=PaymentConfigTestResult)
async def test_payment_config(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> PaymentConfigTestResult:
    """Check the stored keys against Cashfree before trusting them.

    Fetches a deliberately non-existent order. Valid credentials come back as a
    clean "not found"; bad ones fail authentication, and the two are
    distinguishable — which is the whole point.
    """
    ensure_not_cashier(current_user)

    config = await repo.get_config_by_store_id(session, current_user.store_id)
    if config is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Payment config not found"
        )

    try:
        client = payment_gateway_service.build_client(config)
    except Exception:
        logger.exception("Could not decrypt payment secret for store %s", config.store_id)
        return PaymentConfigTestResult(
            ok=False, detail="The stored secret key could not be read. Re-enter it."
        )

    probe = f"gos-cred-check-{config.store_id}"
    try:
        await client.get_order(probe)
    except CashfreeError as exc:
        message = str(exc)
        # A 404 means Cashfree accepted our credentials and simply had no such
        # order — exactly what we want. A 401/403 means the keys are wrong.
        if "404" in message:
            env = "test" if config.is_test_mode else "live"
            return PaymentConfigTestResult(
                ok=True, detail=f"Credentials accepted by Cashfree ({env} mode)."
            )
        if "401" in message or "403" in message:
            return PaymentConfigTestResult(
                ok=False,
                detail="Cashfree rejected these credentials. Check the App ID and Secret Key, "
                "and that they match the mode selected above.",
            )
        logger.warning("Cashfree credential check failed for store %s: %s", config.store_id, exc)
        return PaymentConfigTestResult(ok=False, detail=f"Could not reach Cashfree: {exc}")

    # No error at all would mean the probe order exists, which it should not.
    return PaymentConfigTestResult(ok=True, detail="Credentials accepted by Cashfree.")
