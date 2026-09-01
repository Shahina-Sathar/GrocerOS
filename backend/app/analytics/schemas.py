"""Pydantic schemas for analytics and dashboard responses."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import Field

from app.schemas.common import BaseSchema


# ─── Period filter ───────────────────────────────────────────────────────────

class PeriodParams(BaseSchema):
    period: str = Field(default="30d", pattern=r"^(today|7d|30d|yearly)$")
    start_date: date | None = None
    end_date: date | None = None


# ─── Overview ─────────────────────────────────────────────────────────────────

class OverviewMetrics(BaseSchema):
    total_revenue: Decimal = Decimal("0.00")
    total_orders: int = 0
    average_order_value: Decimal = Decimal("0.00")
    active_products: int = 0
    low_stock_count: int = 0
    total_profit: Decimal = Decimal("0.00")
    profit_margin: Decimal = Decimal("0.00")
    total_purchases_cost: Decimal = Decimal("0.00")
    pending_deliveries: int = 0


# ─── Sales Trend ──────────────────────────────────────────────────────────────

class SalesTrendPoint(BaseSchema):
    date: date | str
    orders: int = 0
    revenue: Decimal = Decimal("0.00")
    profit: Decimal = Decimal("0.00")


# ─── Top Products ─────────────────────────────────────────────────────────────

class TopProductItem(BaseSchema):
    product_id: int
    product_name: str
    category_name: str | None = None
    quantity_sold: Decimal = Decimal("0")
    revenue: Decimal = Decimal("0.00")
    profit: Decimal = Decimal("0.00")
    profit_margin: Decimal = Decimal("0.00")


# ─── Low Stock Alerts ─────────────────────────────────────────────────────────

class LowStockAlert(BaseSchema):
    product_id: int
    product_name: str
    category_name: str | None = None
    current_stock: Decimal = Decimal("0")
    low_stock_threshold: Decimal = Decimal("0")
    unit_symbol: str = ""
    days_until_stockout: int | None = None


# ─── Profitability ────────────────────────────────────────────────────────────

class ProfitabilityMetrics(BaseSchema):
    total_revenue: Decimal = Decimal("0.00")
    total_cost: Decimal = Decimal("0.00")
    total_profit: Decimal = Decimal("0.00")
    overall_margin: Decimal = Decimal("0.00")
    period_label: str = ""


# ─── Category Breakdown ───────────────────────────────────────────────────────

class CategoryBreakdown(BaseSchema):
    category_id: int
    category_name: str
    product_count: int = 0
    revenue: Decimal = Decimal("0.00")
    profit: Decimal = Decimal("0.00")
    percentage_of_total: Decimal = Decimal("0.00")


# ─── Demand Forecast ──────────────────────────────────────────────────────────

class DemandForecastPoint(BaseSchema):
    date: str
    predicted_quantity: Decimal = Decimal("0")
    lower_bound: Decimal | None = None
    upper_bound: Decimal | None = None
    confidence: Decimal = Decimal("0")


class DemandForecast(BaseSchema):
    product_id: int
    product_name: str
    forecast: list[DemandForecastPoint] = []
    avg_daily_demand: Decimal = Decimal("0")
    trend: str = "stable"  # rising, falling, stable


# ─── Stock-out Prediction ──────────────────────────────────────────────────────

class StockOutPrediction(BaseSchema):
    product_id: int
    product_name: str
    current_stock: Decimal = Decimal("0")
    avg_daily_demand: Decimal = Decimal("0")
    days_remaining: int | None = None
    risk_level: str = "unknown"  # critical, high, medium, low
    suggested_reorder_quantity: Decimal = Decimal("0")
    suggested_reorder_by: date | None = None


# ─── Reorder Suggestion (EOQ) ─────────────────────────────────────────────────

class ReorderSuggestion(BaseSchema):
    product_id: int
    product_name: str
    current_stock: Decimal = Decimal("0")
    avg_daily_demand: Decimal = Decimal("0")
    lead_time_days: int = 3
    reorder_point: Decimal = Decimal("0")
    economic_order_qty: Decimal = Decimal("0")
    suggested_order_qty: Decimal = Decimal("0")
    days_until_stockout: int | None = None
    priority: str = "low"  # critical, high, medium, low


# ─── Expiry Alerts ─────────────────────────────────────────────────────────────

class ExpiryAlertItem(BaseSchema):
    product_id: int
    product_name: str
    expiry_date: str
    batch_number: str = ""
    days_remaining: int = 0
    current_stock: float = 0.0
    selling_price: Decimal = Decimal("0.00")


# ─── Seasonal Trends ──────────────────────────────────────────────────────────

class SeasonalTrendPoint(BaseSchema):
    month: str  # e.g. "Jan", "Feb"
    year: int | None = None
    revenue: Decimal = Decimal("0.00")
    orders: int = 0
    avg_order_value: Decimal = Decimal("0.00")


class SeasonalTrends(BaseSchema):
    data: list[SeasonalTrendPoint] = []
    peak_month: str | None = None
    low_month: str | None = None
    year_over_year_growth: Decimal | None = None


# ─── Product Affinity (Market Basket) ─────────────────────────────────────────

class ProductAffinityPair(BaseSchema):
    product_a_id: int
    product_a_name: str
    product_b_id: int
    product_b_name: str
    occurrences: int = 0
    confidence: Decimal = Decimal("0.00")
    lift: Decimal = Decimal("0.00")


class ProductAffinity(BaseSchema):
    pairs: list[ProductAffinityPair] = []
    total_transactions: int = 0


# ─── Analytics Configuration (exposed via API) ────────────────────────────────

class AnalyticsConfig(BaseSchema):
    free_delivery_min: Decimal = Decimal("89.00")
    delivery_fee: Decimal = Decimal("20.00")
    lead_time_days: int = 3
    ordering_cost: Decimal = Decimal("50.00")
    carrying_cost_pct: Decimal = Decimal("25.00")
    min_affinity_occurrences: int = 1
