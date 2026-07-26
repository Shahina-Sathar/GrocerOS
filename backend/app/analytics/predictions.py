"""AI prediction algorithms for demand forecasting, stock-out, reorder, and seasonal trends.

All algorithms use configurable defaults that can be overridden via API.
"""

import math
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.analytics import repository as repo
from app.models.product import Product

# ─── Defaults (overridable via AnalyticsConfig) ──────────────────────────────

DEFAULT_LEAD_TIME_DAYS: int = 3
DEFAULT_ORDERING_COST: Decimal = Decimal("50.00")
DEFAULT_CARRYING_COST_PCT: Decimal = Decimal("25.00")  # 25 % annual
DEFAULT_MIN_AFFINITY: int = 1
FORECAST_DAYS: int = 7  # Forecast horizon


# ─── Demand Forecasting ──────────────────────────────────────────────────────

async def forecast_demand(
    session: AsyncSession,
    store_id: int,
    product_id: int | None = None,
    days: int = 30,
    forecast_horizon: int = 7,
) -> list[dict[str, Any]]:
    """Forecast daily demand using weighted moving average + linear trend.

    Returns forecast points with confidence bounds.
    """
    demand_data = await repo.get_daily_demand(
        session, store_id, product_id=product_id, days=days
    )

    # Group by product
    product_demand: dict[int, list[dict]] = defaultdict(list)
    product_names: dict[int, str] = {}
    for d in demand_data:
        pid = d["product_id"]
        product_demand[pid].append(d)
        product_names[pid] = d["product_name"]

    forecasts: list[dict[str, Any]] = []
    today = date.today()

    for pid, daily_data in product_demand.items():
        daily_data.sort(key=lambda x: x["sale_date"])
        quantities = [float(d["quantity"]) for d in daily_data]
        if not quantities:
            continue

        # Weighted moving average (more weight to recent)
        n = len(quantities)
        weights = list(range(1, n + 1))
        wma = sum(q * w for q, w in zip(quantities, weights)) / sum(weights)

        # Simple linear trend
        if n >= 3:
            x_avg = (n - 1) / 2
            y_avg = sum(quantities) / n
            num = sum((i - x_avg) * (q - y_avg) for i, q in enumerate(quantities))
            den = sum((i - x_avg) ** 2 for i in range(n))
            slope = num / den if den != 0 else 0
        else:
            slope = 0

        product_forecast = {
            "product_id": pid,
            "product_name": product_names[pid],
            "forecast": [],
            "avg_daily_demand": str(Decimal(str(wma)).quantize(Decimal("0.001"))),
            "trend": "rising" if slope > 0.01 else ("falling" if slope < -0.01 else "stable"),
        }

        # Generate forecast points
        # Use standard deviation of residuals for confidence bands
        residuals = []
        if n >= 2:
            for i, q in enumerate(quantities):
                expected = wma + slope * (i - (n - 1))
                residuals.append(q - expected)
            std = (sum(r ** 2 for r in residuals) / max(len(residuals), 1)) ** 0.5
        else:
            std = wma * 0.3  # fallback: 30% of mean

        for i in range(forecast_horizon):
            day = today + timedelta(days=i)
            predicted = wma + slope * (n + i)
            predicted_dec = Decimal(str(max(0, predicted))).quantize(Decimal("0.001"))
            lower = Decimal(str(max(0, predicted - 1.96 * std))).quantize(Decimal("0.001"))
            upper = Decimal(str(predicted + 1.96 * std)).quantize(Decimal("0.001"))

            # Confidence decays with horizon
            confidence = max(0, 1 - (i / forecast_horizon) * 0.5)
            confidence_dec = Decimal(str(round(confidence * 100, 1)))

            product_forecast["forecast"].append({
                "date": day.isoformat(),
                "predicted_quantity": str(predicted_dec),
                "lower_bound": str(lower),
                "upper_bound": str(upper),
                "confidence": str(confidence_dec),
            })

        forecasts.append(product_forecast)

    return forecasts


# ─── Stock-out Prediction ────────────────────────────────────────────────────

async def predict_stockouts(
    session: AsyncSession,
    store_id: int,
    days: int = 30,
) -> list[dict[str, Any]]:
    """Predict when current inventory will run out based on demand rate."""
    avg_demand = await repo.get_average_daily_demand(session, store_id, days=days)
    demand_map: dict[int, dict] = {d["product_id"]: d for d in avg_demand}

    # Get current inventory
    result = await session.execute(
        select(Product)
        .options(selectinload(Product.inventory))
        .where(Product.store_id == store_id, Product.is_active == True)
    )
    products = result.scalars().all()

    predictions: list[dict[str, Any]] = []
    today = date.today()

    for product in products:
        if not product.inventory:
            continue
        current_stock = float(product.inventory.current_stock)
        info = demand_map.get(product.id)
        avg_daily = float(info["avg_daily_demand"]) if info else 0

        if avg_daily <= 0:
            continue

        days_remaining = int(current_stock / avg_daily)

        suggested_reorder = math.ceil(avg_daily * DEFAULT_LEAD_TIME_DAYS * 1.5)
        suggested_by = today + timedelta(days=max(0, days_remaining - DEFAULT_LEAD_TIME_DAYS))

        if days_remaining <= 0:
            risk = "critical"
        elif days_remaining <= DEFAULT_LEAD_TIME_DAYS:
            risk = "high"
        elif days_remaining <= DEFAULT_LEAD_TIME_DAYS * 2:
            risk = "medium"
        else:
            risk = "low"

        predictions.append({
            "product_id": product.id,
            "product_name": product.name,
            "current_stock": str(product.inventory.current_stock),
            "avg_daily_demand": str(round(avg_daily, 3)),
            "days_remaining": days_remaining,
            "risk_level": risk,
            "suggested_reorder_quantity": str(suggested_reorder),
            "suggested_reorder_by": suggested_by.isoformat() if days_remaining <= DEFAULT_LEAD_TIME_DAYS * 2 else None,
        })

    predictions.sort(key=lambda p: p["days_remaining"])
    return predictions


# ─── Reorder Suggestions (EOQ) ────────────────────────────────────────────────

async def suggest_reorders(
    session: AsyncSession,
    store_id: int,
    days: int = 30,
    lead_time_days: int = DEFAULT_LEAD_TIME_DAYS,
    ordering_cost: Decimal = DEFAULT_ORDERING_COST,
    carrying_cost_pct: Decimal = DEFAULT_CARRYING_COST_PCT,
) -> list[dict[str, Any]]:
    """Suggest reorder quantities using Economic Order Quantity (EOQ) model.

    EOQ = sqrt((2 * annual_demand * ordering_cost) / carrying_cost_per_unit)
    """
    avg_demand = await repo.get_average_daily_demand(session, store_id, days=days)
    demand_map: dict[int, dict] = {d["product_id"]: d for d in avg_demand}

    result = await session.execute(
        select(Product)
        .options(selectinload(Product.inventory))
        .where(Product.store_id == store_id, Product.is_active == True)
    )
    products = result.scalars().all()

    suggestions: list[dict[str, Any]] = []
    today = date.today()
    ordering_cost_f = float(ordering_cost)
    carrying_pct = float(carrying_cost_pct) / 100.0

    for product in products:
        if not product.inventory:
            continue
        info = demand_map.get(product.id)
        if not info:
            continue

        avg_daily = float(info["avg_daily_demand"])
        if avg_daily <= 0:
            continue

        purchase_price = float(info["purchase_price"])
        current_stock = float(product.inventory.current_stock)

        annual_demand = avg_daily * 365
        carrying_cost_per_unit = purchase_price * carrying_pct

        # EOQ formula
        if carrying_cost_per_unit > 0:
            eoq = math.sqrt((2 * annual_demand * ordering_cost_f) / carrying_cost_per_unit)
        else:
            eoq = avg_daily * lead_time_days * 2

        eoq = max(1, round(eoq))

        reorder_point = avg_daily * lead_time_days
        days_until_stockout = int(current_stock / avg_daily) if avg_daily > 0 else 999

        suggested_qty = max(eoq, int(reorder_point - current_stock)) if current_stock < reorder_point else 0

        if current_stock <= 0:
            priority = "critical"
        elif days_until_stockout <= lead_time_days:
            priority = "high"
        elif days_until_stockout <= lead_time_days * 2:
            priority = "medium"
        else:
            priority = "low"

        suggestions.append({
            "product_id": product.id,
            "product_name": product.name,
            "current_stock": str(product.inventory.current_stock),
            "avg_daily_demand": str(round(avg_daily, 3)),
            "lead_time_days": lead_time_days,
            "reorder_point": str(round(reorder_point, 3)),
            "economic_order_qty": str(eoq),
            "suggested_order_qty": str(suggested_qty),
            "days_until_stockout": days_until_stockout,
            "priority": priority,
        })

    suggestions.sort(key=lambda s: s["days_until_stockout"])
    return suggestions


# ─── Seasonal Trends ─────────────────────────────────────────────────────────

async def analyze_seasonal_trends(
    session: AsyncSession,
    store_id: int,
    start: date,
    end: date,
) -> dict[str, Any]:
    """Analyze seasonal patterns by month across years."""
    rows = await session.execute(
        text("""
            SELECT
                EXTRACT(YEAR FROM s.sale_date)  AS year,
                EXTRACT(MONTH FROM s.sale_date) AS month_num,
                TO_CHAR(s.sale_date, 'Mon')      AS month_name,
                COALESCE(SUM(s.total_amount), 0) AS revenue,
                COUNT(DISTINCT s.id)             AS orders
            FROM sales s
            WHERE s.store_id = :sid
              AND s.sale_date BETWEEN :start AND :end
            GROUP BY year, month_num, month_name
            ORDER BY year, month_num
        """),
        {"sid": store_id, "start": start, "end": end},
    )
    data = [dict(r._mapping) for r in rows]

    if not data:
        return {"data": [], "peak_month": None, "low_month": None, "year_over_year_growth": None}

    # Find peak and low months (by revenue)
    month_revenue: dict[str, float] = defaultdict(float)
    for d in data:
        month_revenue[d["month_name"]] += float(d["revenue"])
    peak_month = max(month_revenue, key=month_revenue.get)
    low_month = min(month_revenue, key=month_revenue.get)

    # Year-over-year growth
    years = sorted(set(d["year"] for d in data))
    yoy_growth = None
    if len(years) >= 2:
        last_year_revenue = sum(float(d["revenue"]) for d in data if d["year"] == years[-1])
        prev_year_revenue = sum(float(d["revenue"]) for d in data if d["year"] == years[-2])
        if prev_year_revenue > 0:
            yoy_growth = round(((last_year_revenue - prev_year_revenue) / prev_year_revenue) * 100, 2)

    return {
        "data": [
            {
                "month": d["month_name"],
                "year": int(d["year"]),
                "revenue": str(round(float(d["revenue"]), 2)),
                "orders": int(d["orders"]),
                "avg_order_value": str(round(float(d["revenue"]) / max(int(d["orders"]), 1), 2)),
            }
            for d in data
        ],
        "peak_month": peak_month,
        "low_month": low_month,
        "year_over_year_growth": str(yoy_growth) if yoy_growth is not None else None,
    }
