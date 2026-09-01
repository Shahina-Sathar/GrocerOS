"""API endpoints for analytics and dashboard."""

from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.analytics.schemas import (
    AnalyticsConfig,
    CategoryBreakdown,
    DemandForecast,
    ExpiryAlertItem,
    LowStockAlert,
    OverviewMetrics,
    PeriodParams,
    ProductAffinity,
    ProfitabilityMetrics,
    ReorderSuggestion,
    SalesTrendPoint,
    SeasonalTrends,
    StockOutPrediction,
    TopProductItem,
)
from app.analytics.service import AnalyticsService
from app.auth.dependencies import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.services.expiry_alert_service import get_expiring_soon

router = APIRouter()


async def _service(
    session: AsyncSession = Depends(get_session),
    user: User = Depends(get_current_user),
) -> AnalyticsService:
    return AnalyticsService(session, user.store_id)


@router.get("/overview", response_model=OverviewMetrics)
async def overview(
    period: str = Query(default="30d", pattern=r"^(today|7d|30d|yearly)$"),
    svc: AnalyticsService = Depends(_service),
):
    """Aggregate overview metrics for the given period."""
    return await svc.get_overview(PeriodParams(period=period))


@router.get("/sales-trend", response_model=list[SalesTrendPoint])
async def sales_trend(
    period: str = Query(default="30d", pattern=r"^(today|7d|30d|yearly)$"),
    svc: AnalyticsService = Depends(_service),
):
    """Daily sales trend for the period."""
    return await svc.get_sales_trend(PeriodParams(period=period))


@router.get("/top-products", response_model=list[TopProductItem])
async def top_products(
    period: str = Query(default="30d", pattern=r"^(today|7d|30d|yearly)$"),
    limit: int = Query(default=10, ge=1, le=100),
    svc: AnalyticsService = Depends(_service),
):
    """Top-selling products by quantity sold."""
    return await svc.get_top_products(PeriodParams(period=period), limit=limit)


@router.get("/low-stock", response_model=list[LowStockAlert])
async def low_stock(
    svc: AnalyticsService = Depends(_service),
):
    """Products with current stock at or below threshold."""
    return await svc.get_low_stock_alerts()


@router.get("/profitability", response_model=ProfitabilityMetrics)
async def profitability(
    period: str = Query(default="30d", pattern=r"^(today|7d|30d|yearly)$"),
    svc: AnalyticsService = Depends(_service),
):
    """Profitability for the period."""
    return await svc.get_profitability(PeriodParams(period=period))


@router.get("/categories", response_model=list[CategoryBreakdown])
async def category_breakdown(
    period: str = Query(default="30d", pattern=r"^(today|7d|30d|yearly)$"),
    svc: AnalyticsService = Depends(_service),
):
    """Revenue and profit breakdown by category."""
    return await svc.get_category_breakdown(PeriodParams(period=period))


@router.get("/demand-forecast", response_model=list[DemandForecast])
async def demand_forecast(
    product_id: int | None = Query(default=None),
    days: int = Query(default=30, ge=7, le=365),
    forecast_horizon: int = Query(default=7, ge=1, le=30),
    svc: AnalyticsService = Depends(_service),
):
    """AI-powered demand forecast using weighted moving average + trend."""
    return await svc.get_demand_forecast(
        product_id=product_id, days=days, forecast_horizon=forecast_horizon,
    )


@router.get("/stockout-predictions", response_model=list[StockOutPrediction])
async def stockout_predictions(
    days: int = Query(default=30, ge=7, le=365),
    svc: AnalyticsService = Depends(_service),
):
    """Predict stock-out risk based on current inventory and demand rate."""
    return await svc.get_stockout_predictions(days=days)


@router.get("/reorder-suggestions", response_model=list[ReorderSuggestion])
async def reorder_suggestions(
    days: int = Query(default=30, ge=7, le=365),
    lead_time_days: int = Query(default=3, ge=1, le=30),
    ordering_cost: Decimal = Query(default=Decimal("50.00"), ge=0),
    carrying_cost_pct: Decimal = Query(default=Decimal("25.00"), ge=0, le=100),
    svc: AnalyticsService = Depends(_service),
):
    """EOQ-based reorder suggestions. All parameters configurable."""
    return await svc.get_reorder_suggestions(
        days=days,
        lead_time_days=lead_time_days,
        ordering_cost=ordering_cost,
        carrying_cost_pct=carrying_cost_pct,
    )


@router.get("/seasonal-trends", response_model=SeasonalTrends)
async def seasonal_trends(
    period: str = Query(default="yearly", pattern=r"^(today|7d|30d|yearly)$"),
    svc: AnalyticsService = Depends(_service),
):
    """Monthly sales patterns with year-over-year comparison."""
    return await svc.get_seasonal_trends(PeriodParams(period=period))


@router.get("/product-affinity", response_model=ProductAffinity)
async def product_affinity(
    period: str = Query(default="30d", pattern=r"^(today|7d|30d|yearly)$"),
    min_occurrences: int = Query(default=1, ge=1, le=1000),
    limit: int = Query(default=20, ge=1, le=100),
    svc: AnalyticsService = Depends(_service),
):
    """Market basket analysis — products frequently bought together."""
    return await svc.get_product_affinity(
        PeriodParams(period=period),
        min_occurrences=min_occurrences,
        limit=limit,
    )


@router.get("/expiring-soon", response_model=list[ExpiryAlertItem])
async def expiring_soon(
    within_days: int = Query(default=7, ge=1, le=90),
    session: AsyncSession = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    """Products with batches expiring within `within_days` days."""
    return await get_expiring_soon(session, current_user.store_id, within_days=within_days)


@router.get("/config", response_model=AnalyticsConfig)
async def analytics_config():
    """Return current analytics configuration defaults."""
    return AnalyticsService.get_config()
