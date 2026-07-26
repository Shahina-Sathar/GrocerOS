"""Repository layer for analytics aggregation queries.

Uses raw SQL for complex aggregations where SQLAlchemy ORM is verbose.
"""

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _date_range(period: str) -> tuple[date, date]:
    """Return (start, end) for the given period string."""
    today = date.today()
    if period == "today":
        return today, today
    if period == "7d":
        return today - timedelta(days=7), today
    if period == "30d":
        return today - timedelta(days=30), today
    if period == "yearly":
        return today.replace(month=1, day=1), today
    return today - timedelta(days=30), today


async def _ensure_date_range(
    session: AsyncSession,
    store_id: int,
    start: date,
    end: date,
) -> tuple[date, date]:
    """Return actual data bounds if requested range has no data."""
    if start >= end:
        row = await session.execute(
            text("""
                SELECT MIN(sale_date) as min_d, MAX(sale_date) as max_d
                FROM sales WHERE store_id = :sid
            """),
            {"sid": store_id},
        )
        row_map = row.mappings().first()
        if row_map and row_map["min_d"]:
            start = row_map["min_d"]
            end = row_map["max_d"] or end
    return start, end


# ─── Overview ─────────────────────────────────────────────────────────────────

async def get_overview(
    session: AsyncSession,
    store_id: int,
    start: date,
    end: date,
) -> dict[str, Any]:
    """Return aggregate metrics for the given period."""
    row = await session.execute(
        text("""
            SELECT
                COALESCE(SUM(s.total_amount), 0)              AS total_revenue,
                COUNT(DISTINCT s.id)                           AS total_orders,
                COALESCE(AVG(s.total_amount), 0)              AS avg_order_value,
                COALESCE(SUM(s.delivery_fee), 0)               AS total_delivery_fees
            FROM sales s
            WHERE s.store_id = :sid
              AND s.sale_date BETWEEN :start AND :end
        """),
        {"sid": store_id, "start": start, "end": end},
    )
    metrics = row.mappings().first()

    # Count low-stock products
    low_stock = await session.execute(
        text("""
            SELECT COUNT(*) FROM products p
            JOIN inventory i ON i.product_id = p.id AND i.store_id = p.store_id
            WHERE p.store_id = :sid
              AND p.is_active = true
              AND i.current_stock <= p.low_stock_threshold
        """),
        {"sid": store_id},
    )

    # Count active products
    active = await session.execute(
        text("SELECT COUNT(*) FROM products WHERE store_id = :sid AND is_active = true"),
        {"sid": store_id},
    )

    # Total purchase cost for sold items in period
    cost_row = await session.execute(
        text("""
            SELECT COALESCE(SUM(si.quantity * p.purchase_price), 0) AS total_cost
            FROM sale_items si
            JOIN sales s ON s.id = si.sale_id
            JOIN products p ON p.id = si.product_id
            WHERE s.store_id = :sid
              AND s.sale_date BETWEEN :start AND :end
        """),
        {"sid": store_id, "start": start, "end": end},
    )

    # Pending deliveries
    pending_del = await session.execute(
        text("""
            SELECT COUNT(*) FROM sales
            WHERE store_id = :sid
              AND delivery_status = 'pending'
              AND sale_date BETWEEN :start AND :end
        """),
        {"sid": store_id, "start": start, "end": end},
    )

    total_revenue = _dec(metrics["total_revenue"])
    total_cost = _dec(cost_row.scalar() or 0)
    total_profit = total_revenue - total_cost
    total_orders = int(metrics["total_orders"])
    profit_margin = (total_profit / total_revenue * 100) if total_revenue > 0 else Decimal("0.00")

    return {
        "total_revenue": total_revenue,
        "total_orders": total_orders,
        "average_order_value": _dec(metrics["avg_order_value"]),
        "active_products": int(active.scalar() or 0),
        "low_stock_count": int(low_stock.scalar() or 0),
        "total_profit": total_profit,
        "profit_margin": profit_margin,
        "total_purchases_cost": total_cost,
        "pending_deliveries": int(pending_del.scalar() or 0),
    }


# ─── Sales Trend ──────────────────────────────────────────────────────────────

async def get_sales_trend(
    session: AsyncSession,
    store_id: int,
    start: date,
    end: date,
) -> list[dict[str, Any]]:
    """Daily sales data for the period."""
    rows = await session.execute(
        text("""
            SELECT
                s.sale_date AS date,
                COUNT(DISTINCT s.id)             AS orders,
                COALESCE(SUM(s.total_amount), 0) AS revenue,
                COALESCE(SUM(s.total_amount - COALESCE(s.delivery_fee, 0) -
                    (SELECT COALESCE(SUM(si2.quantity * p2.purchase_price), 0)
                     FROM sale_items si2
                     JOIN products p2 ON p2.id = si2.product_id
                     WHERE si2.sale_id = s.id)), 0) AS profit
            FROM sales s
            WHERE s.store_id = :sid
              AND s.sale_date BETWEEN :start AND :end
            GROUP BY s.sale_date
            ORDER BY s.sale_date
        """),
        {"sid": store_id, "start": start, "end": end},
    )
    return [dict(r._mapping) for r in rows]


# ─── Top Products ─────────────────────────────────────────────────────────────

async def get_top_products(
    session: AsyncSession,
    store_id: int,
    start: date,
    end: date,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Top-selling products by quantity in the period."""
    rows = await session.execute(
        text("""
            SELECT
                p.id           AS product_id,
                p.name         AS product_name,
                c.name         AS category_name,
                COALESCE(SUM(si.quantity), 0)        AS quantity_sold,
                COALESCE(SUM(si.line_total), 0)      AS revenue,
                COALESCE(SUM(si.line_total - si.quantity * p.purchase_price), 0) AS profit,
                CASE
                    WHEN SUM(si.line_total) > 0
                    THEN (SUM(si.line_total - si.quantity * p.purchase_price) / SUM(si.line_total)) * 100
                    ELSE 0
                END AS profit_margin
            FROM sale_items si
            JOIN sales s ON s.id = si.sale_id
            JOIN products p ON p.id = si.product_id
            LEFT JOIN categories c ON c.id = p.category_id
            WHERE s.store_id = :sid
              AND s.sale_date BETWEEN :start AND :end
            GROUP BY p.id, p.name, c.name
            ORDER BY quantity_sold DESC
            LIMIT :lim
        """),
        {"sid": store_id, "start": start, "end": end, "lim": limit},
    )
    return [dict(r._mapping) for r in rows]


# ─── Low Stock Alerts ─────────────────────────────────────────────────────────

async def get_low_stock_alerts(
    session: AsyncSession,
    store_id: int,
) -> list[dict[str, Any]]:
    """Products where current_stock <= low_stock_threshold."""
    rows = await session.execute(
        text("""
            SELECT
                p.id                 AS product_id,
                p.name               AS product_name,
                c.name               AS category_name,
                i.current_stock,
                p.low_stock_threshold,
                COALESCE(u.symbol, '') AS unit_symbol
            FROM products p
            JOIN inventory i ON i.product_id = p.id AND i.store_id = p.store_id
            LEFT JOIN categories c ON c.id = p.category_id
            LEFT JOIN units u ON u.id = p.unit_id
            WHERE p.store_id = :sid
              AND p.is_active = true
              AND i.current_stock <= p.low_stock_threshold
            ORDER BY (i.current_stock::decimal / NULLIF(p.low_stock_threshold, 0)) ASC
        """),
        {"sid": store_id},
    )
    return [dict(r._mapping) for r in rows]


# ─── Profitability ────────────────────────────────────────────────────────────

async def get_profitability(
    session: AsyncSession,
    store_id: int,
    start: date,
    end: date,
) -> dict[str, Any]:
    """Aggregate profitability for the period."""
    row = await session.execute(
        text("""
            SELECT
                COALESCE(SUM(s.total_amount), 0) AS total_revenue,
                COALESCE(SUM(
                    si.quantity * p.purchase_price
                ), 0) AS total_cost
            FROM sales s
            JOIN sale_items si ON si.sale_id = s.id
            JOIN products p ON p.id = si.product_id
            WHERE s.store_id = :sid
              AND s.sale_date BETWEEN :start AND :end
        """),
        {"sid": store_id, "start": start, "end": end},
    )
    metrics = row.mappings().first()
    revenue = _dec(metrics["total_revenue"])
    cost = _dec(metrics["total_cost"])
    profit = revenue - cost
    margin = (profit / revenue * 100) if revenue > 0 else Decimal("0.00")
    return {
        "total_revenue": revenue,
        "total_cost": cost,
        "total_profit": profit,
        "overall_margin": margin,
    }


# ─── Category Breakdown ───────────────────────────────────────────────────────

async def get_category_breakdown(
    session: AsyncSession,
    store_id: int,
    start: date,
    end: date,
) -> list[dict[str, Any]]:
    """Revenue and profit by category."""
    total_revenue_row = await session.execute(
        text("""
            SELECT COALESCE(SUM(si.line_total), 0)
            FROM sale_items si
            JOIN sales s ON s.id = si.sale_id
            WHERE s.store_id = :sid AND s.sale_date BETWEEN :start AND :end
        """),
        {"sid": store_id, "start": start, "end": end},
    )
    total_revenue = _dec(total_revenue_row.scalar() or 0)

    rows = await session.execute(
        text("""
            SELECT
                c.id                          AS category_id,
                c.name                        AS category_name,
                COUNT(DISTINCT p.id)           AS product_count,
                COALESCE(SUM(si.line_total), 0) AS revenue,
                COALESCE(SUM(si.line_total - si.quantity * p.purchase_price), 0) AS profit
            FROM sale_items si
            JOIN sales s ON s.id = si.sale_id
            JOIN products p ON p.id = si.product_id
            LEFT JOIN categories c ON c.id = p.category_id
            WHERE s.store_id = :sid
              AND s.sale_date BETWEEN :start AND :end
            GROUP BY c.id, c.name
            ORDER BY revenue DESC
        """),
        {"sid": store_id, "start": start, "end": end},
    )
    results = []
    for r in rows:
        d = dict(r._mapping)
        d["percentage_of_total"] = _dec((d["revenue"] / total_revenue * 100)) if total_revenue > 0 else Decimal("0.00")
        results.append(d)
    return results


# ─── Product Affinity (co-occurrence) ──────────────────────────────────────────

async def get_product_affinity(
    session: AsyncSession,
    store_id: int,
    start: date,
    end: date,
    min_occurrences: int = 1,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Find products frequently bought together using market basket analysis."""
    rows = await session.execute(
        text("""
            WITH sale_items_agg AS (
                SELECT sale_id, product_id
                FROM sale_items si
                JOIN sales s ON s.id = si.sale_id
                WHERE s.store_id = :sid AND s.sale_date BETWEEN :start AND :end
            ),
            pairs AS (
                SELECT
                    a.product_id AS product_a_id,
                    b.product_id AS product_b_id,
                    COUNT(*)     AS occurrences
                FROM sale_items_agg a
                JOIN sale_items_agg b
                    ON a.sale_id = b.sale_id
                    AND a.product_id < b.product_id
                GROUP BY a.product_id, b.product_id
                HAVING COUNT(*) >= :min_occ
            ),
            total_tx AS (
                SELECT COUNT(DISTINCT sale_id) AS tx_count
                FROM sale_items_agg
            ),
            product_counts AS (
                SELECT product_id, COUNT(DISTINCT sale_id) AS tx_with
                FROM sale_items_agg
                GROUP BY product_id
            )
            SELECT
                pairs.product_a_id,
                pa.name          AS product_a_name,
                pairs.product_b_id,
                pb.name          AS product_b_name,
                pairs.occurrences,
                total_tx.tx_count,
                ROUND((pairs.occurrences::decimal / NULLIF(pc_a.tx_with, 0)) * 100, 2) AS confidence,
                ROUND((pairs.occurrences::decimal / NULLIF(pc_a.tx_with, 0)) /
                      (pc_b.tx_with::decimal / NULLIF(total_tx.tx_count, 0)), 2) AS lift
            FROM pairs
            JOIN product_counts pc_a ON pc_a.product_id = pairs.product_a_id
            JOIN product_counts pc_b ON pc_b.product_id = pairs.product_b_id
            JOIN products pa ON pa.id = pairs.product_a_id
            JOIN products pb ON pb.id = pairs.product_b_id
            CROSS JOIN total_tx
            ORDER BY pairs.occurrences DESC
            LIMIT :lim
        """),
        {
            "sid": store_id,
            "start": start,
            "end": end,
            "min_occ": min_occurrences,
            "lim": limit,
        },
    )
    return [dict(r._mapping) for r in rows]


# ─── Historical demand (for predictions) ─────────────────────────────────────

async def get_daily_demand(
    session: AsyncSession,
    store_id: int,
    product_id: int | None = None,
    days: int = 90,
) -> list[dict[str, Any]]:
    """Daily quantity sold per product for the last N days."""
    query = """
        SELECT
            si.product_id,
            p.name AS product_name,
            s.sale_date,
            SUM(si.quantity) AS quantity
        FROM sale_items si
        JOIN sales s ON s.id = si.sale_id
        JOIN products p ON p.id = si.product_id
        WHERE s.store_id = :sid
          AND s.sale_date >= :start
    """
    params: dict[str, Any] = {"sid": store_id, "start": date.today() - timedelta(days=days)}
    if product_id is not None:
        query += " AND si.product_id = :pid"
        params["pid"] = product_id
    query += " GROUP BY si.product_id, p.name, s.sale_date ORDER BY s.sale_date"

    rows = await session.execute(text(query), params)
    return [dict(r._mapping) for r in rows]


async def get_average_daily_demand(
    session: AsyncSession,
    store_id: int,
    product_id: int | None = None,
    days: int = 30,
) -> list[dict[str, Any]]:
    """Average daily demand per product over the last N days."""
    query = """
        SELECT
            si.product_id,
            p.name AS product_name,
            p.purchase_price,
            p.selling_price,
            COALESCE(SUM(si.quantity), 0) / :days AS avg_daily_demand
        FROM sale_items si
        JOIN sales s ON s.id = si.sale_id
        JOIN products p ON p.id = si.product_id
        WHERE s.store_id = :sid
          AND s.sale_date >= :start
    """
    params: dict[str, Any] = {
        "sid": store_id,
        "start": date.today() - timedelta(days=days),
        "days": days,
    }
    if product_id is not None:
        query += " AND si.product_id = :pid"
        params["pid"] = product_id
    query += " GROUP BY si.product_id, p.name, p.purchase_price, p.selling_price"

    rows = await session.execute(text(query), params)
    return [dict(r._mapping) for r in rows]


# ─── Helper ───────────────────────────────────────────────────────────────────

def _dec(value: object) -> Decimal:
    """Safely convert a numeric value to Decimal."""
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value))
