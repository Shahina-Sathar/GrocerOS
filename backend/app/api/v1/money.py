"""The money page: where the shop's web takings are, right now."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.permissions import ensure_not_cashier
from app.db.session import get_session
from app.models.user import User
from app.schemas.money import MoneyOverview
from app.services.money_service import cached_money_overview

router = APIRouter()

DEFAULT_DAYS = 30
# Each extra day is more for Cashfree to page through on a 1GB box, and no
# shopkeeper reconciles a year at a sitting.
MAX_SPAN_DAYS = 92


@router.get("/overview", response_model=MoneyOverview)
async def money_overview_endpoint(
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    refresh: bool = Query(default=False, description="Skip the cache and re-ask Cashfree"),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> MoneyOverview:
    """Settled, awaiting settlement, cash to collect, and anything that looks wrong.

    Cashiers are excluded for the same reason they cannot mark an order paid:
    this is the shop's bank position, not till data.
    """
    ensure_not_cashier(current_user)

    today = datetime.now(UTC).date()
    end = end or today
    start = start or end - timedelta(days=DEFAULT_DAYS)
    if start > end:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The start date must not be after the end date",
        )
    if (end - start).days > MAX_SPAN_DAYS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Please choose a range of {MAX_SPAN_DAYS} days or less",
        )

    overview = await cached_money_overview(
        session, current_user.store_id, start, end, refresh=refresh
    )
    return MoneyOverview.model_validate(overview)
