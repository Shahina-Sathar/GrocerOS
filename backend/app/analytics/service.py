"""Service layer for analytics — orchestrates repository queries and predictions."""

from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.analytics import predictions as pred
from app.analytics import repository as repo
from app.analytics.schemas import (
    AnalyticsConfig,
    CategoryBreakdown,
    DemandForecast,
    DemandForecastPoint,
    LowStockAlert,
    OverviewMetrics,
    PeriodParams,
    ProductAffinity,
    ProductAffinityPair,
    ProfitabilityMetrics,
    ReorderSuggestion,
    SalesTrendPoint,
    SeasonalTrendPoint,
    SeasonalTrends,
    StockOutPrediction,
    TopProductItem,
)


class AnalyticsService:
    """High-level service for dashboard analytics."""

    def __init__(self, session: AsyncSession, store_id: int):
        self.session = session
        self.store_id = store_id

    # ── Helpers ──────────────────────────────────────────────────────────────

    def _resolve_period(self, params: PeriodParams) -> tuple[date, date]:
        if params.start_date and params.end_date:
            return params.start_date, params.end_date
        today = date.today()
        if params.period == "today":
            return today, today
        if params.period == "7d":
            return today - timedelta(days=7), today
        if params.period == "30d":
            return today - timedelta(days=30), today
        if params.period == "yearly":
            return today.replace(month=1, day=1), today
        return today - timedelta(days=30), today

    @staticmethod
    def _dec(value: object) -> Decimal:
        if value is None:
            return Decimal("0.00")
        return Decimal(str(value))

    # ── Overview ─────────────────────────────────────────────────────────────

    async def get_overview(self, params: PeriodParams) -> OverviewMetrics:
        start, end = self._resolve_period(params)
        data = await repo.get_overview(self.session, self.store_id, start, end)
        return OverviewMetrics(**data)

    # ── Sales Trend ──────────────────────────────────────────────────────────

    async def get_sales_trend(self, params: PeriodParams) -> list[SalesTrendPoint]:
        start, end = self._resolve_period(params)
        data = await repo.get_sales_trend(self.session, self.store_id, start, end)
        return [SalesTrendPoint(**d) for d in data]

    # ── Top Products ─────────────────────────────────────────────────────────

    async def get_top_products(
        self, params: PeriodParams, limit: int = 10
    ) -> list[TopProductItem]:
        start, end = self._resolve_period(params)
        data = await repo.get_top_products(self.session, self.store_id, start, end, limit=limit)
        return [TopProductItem(**d) for d in data]

    # ── Low Stock Alerts ─────────────────────────────────────────────────────

    async def get_low_stock_alerts(self) -> list[LowStockAlert]:
        data = await repo.get_low_stock_alerts(self.session, self.store_id)
        return [LowStockAlert(**d) for d in data]

    # ── Profitability ────────────────────────────────────────────────────────

    async def get_profitability(self, params: PeriodParams) -> ProfitabilityMetrics:
        start, end = self._resolve_period(params)
        data = await repo.get_profitability(self.session, self.store_id, start, end)
        return ProfitabilityMetrics(**data)

    # ── Category Breakdown ───────────────────────────────────────────────────

    async def get_category_breakdown(self, params: PeriodParams) -> list[CategoryBreakdown]:
        start, end = self._resolve_period(params)
        data = await repo.get_category_breakdown(self.session, self.store_id, start, end)
        return [CategoryBreakdown(**d) for d in data]

    # ── Product Affinity ─────────────────────────────────────────────────────

    async def get_product_affinity(
        self, params: PeriodParams, min_occurrences: int = 1, limit: int = 20
    ) -> ProductAffinity:
        start, end = self._resolve_period(params)
        raw = await repo.get_product_affinity(
            self.session, self.store_id, start, end,
            min_occurrences=min_occurrences, limit=limit,
        )
        total_tx = 0
        pairs = []
        for d in raw:
            total_tx = d.get("tx_count", 0)
            pairs.append(ProductAffinityPair(**d))
        return ProductAffinity(pairs=pairs, total_transactions=total_tx)

    # ── Demand Forecast ─────────────────────────────────────────────────────

    async def get_demand_forecast(
        self, product_id: int | None = None, days: int = 30, forecast_horizon: int = 7
    ) -> list[DemandForecast]:
        raw = await pred.forecast_demand(
            self.session, self.store_id,
            product_id=product_id, days=days, forecast_horizon=forecast_horizon,
        )
        result = []
        for item in raw:
            forecasts = [DemandForecastPoint(**fp) for fp in item["forecast"]]
            result.append(DemandForecast(
                product_id=item["product_id"],
                product_name=item["product_name"],
                forecast=forecasts,
                avg_daily_demand=self._dec(item["avg_daily_demand"]),
                trend=item["trend"],
            ))
        return result

    # ── Stock-out Prediction ────────────────────────────────────────────────

    async def get_stockout_predictions(self, days: int = 30) -> list[StockOutPrediction]:
        raw = await pred.predict_stockouts(self.session, self.store_id, days=days)
        return [StockOutPrediction(**item) for item in raw]

    # ── Reorder Suggestions ──────────────────────────────────────────────────

    async def get_reorder_suggestions(
        self,
        days: int = 30,
        lead_time_days: int = 3,
        ordering_cost: Decimal = Decimal("50.00"),
        carrying_cost_pct: Decimal = Decimal("25.00"),
    ) -> list[ReorderSuggestion]:
        raw = await pred.suggest_reorders(
            self.session, self.store_id,
            days=days,
            lead_time_days=lead_time_days,
            ordering_cost=ordering_cost,
            carrying_cost_pct=carrying_cost_pct,
        )
        return [ReorderSuggestion(**item) for item in raw]

    # ── Seasonal Trends ─────────────────────────────────────────────────────

    async def get_seasonal_trends(self, params: PeriodParams) -> SeasonalTrends:
        start, end = self._resolve_period(params)
        raw = await pred.analyze_seasonal_trends(self.session, self.store_id, start, end)
        return SeasonalTrends(**raw)

    # ── Config ────────────────────────────────────────────────────────────────

    @staticmethod
    def get_config() -> AnalyticsConfig:
        return AnalyticsConfig()
