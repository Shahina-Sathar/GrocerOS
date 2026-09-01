import api from "./api";

// ─── Types ──────────────────────────────────────────────────────────────────

export interface OverviewMetrics {
  total_revenue: number;
  total_orders: number;
  average_order_value: number;
  active_products: number;
  low_stock_count: number;
  total_profit: number;
  profit_margin: number;
  total_purchases_cost: number;
  pending_deliveries: number;
}

export interface SalesTrendPoint {
  date: string;
  orders: number;
  revenue: number;
  profit: number;
}

export interface TopProductItem {
  product_id: number;
  product_name: string;
  category_name: string | null;
  quantity_sold: number;
  revenue: number;
  profit: number;
  profit_margin: number;
}

export interface ExpiryAlertItem {
  product_id: number;
  product_name: string;
  expiry_date: string;
  batch_number: string;
  days_remaining: number;
  current_stock: number;
  selling_price: number;
}

export interface LowStockAlert {
  product_id: number;
  product_name: string;
  category_name: string | null;
  current_stock: number;
  low_stock_threshold: number;
  unit_symbol: string;
  days_until_stockout: number | null;
}

export interface ProfitabilityMetrics {
  total_revenue: number;
  total_cost: number;
  total_profit: number;
  overall_margin: number;
}

export interface CategoryBreakdown {
  category_id: number;
  category_name: string;
  product_count: number;
  revenue: number;
  profit: number;
  percentage_of_total: number;
}

export interface DemandForecastPoint {
  date: string;
  predicted_quantity: number;
  lower_bound: number | null;
  upper_bound: number | null;
  confidence: number;
}

export interface DemandForecast {
  product_id: number;
  product_name: string;
  forecast: DemandForecastPoint[];
  avg_daily_demand: number;
  trend: string;
}

export interface StockOutPrediction {
  product_id: number;
  product_name: string;
  current_stock: number;
  avg_daily_demand: number;
  days_remaining: number | null;
  risk_level: string;
  suggested_reorder_quantity: number;
  suggested_reorder_by: string | null;
}

export interface ReorderSuggestion {
  product_id: number;
  product_name: string;
  current_stock: number;
  avg_daily_demand: number;
  lead_time_days: number;
  reorder_point: number;
  economic_order_qty: number;
  suggested_order_qty: number;
  days_until_stockout: number | null;
  priority: string;
}

export interface SeasonalTrendPoint {
  month: string;
  year: number | null;
  revenue: number;
  orders: number;
  avg_order_value: number;
}

export interface SeasonalTrends {
  data: SeasonalTrendPoint[];
  peak_month: string | null;
  low_month: string | null;
  year_over_year_growth: number | null;
}

export interface ProductAffinityPair {
  product_a_id: number;
  product_a_name: string;
  product_b_id: number;
  product_b_name: string;
  occurrences: number;
  confidence: number;
  lift: number;
}

export interface ProductAffinity {
  pairs: ProductAffinityPair[];
  total_transactions: number;
}

export interface AnalyticsConfig {
  free_delivery_min: number;
  delivery_fee: number;
  lead_time_days: number;
  ordering_cost: number;
  carrying_cost_pct: number;
  min_affinity_occurrences: number;
}

type Period = "today" | "7d" | "30d" | "yearly";

// ─── Service ────────────────────────────────────────────────────────────────

export const analyticsService = {
  getOverview: async (period: Period = "30d"): Promise<OverviewMetrics> => {
    const { data } = await api.get<OverviewMetrics>("/analytics/overview", { params: { period } });
    return data;
  },

  getSalesTrend: async (period: Period = "30d"): Promise<SalesTrendPoint[]> => {
    const { data } = await api.get<SalesTrendPoint[]>("/analytics/sales-trend", { params: { period } });
    return data;
  },

  getTopProducts: async (period: Period = "30d", limit: number = 10): Promise<TopProductItem[]> => {
    const { data } = await api.get<TopProductItem[]>("/analytics/top-products", {
      params: { period, limit },
    });
    return data;
  },

  getLowStock: async (): Promise<LowStockAlert[]> => {
    const { data } = await api.get<LowStockAlert[]>("/analytics/low-stock");
    return data;
  },

  getExpiringSoon: async (withinDays: number = 7): Promise<ExpiryAlertItem[]> => {
    const { data } = await api.get<ExpiryAlertItem[]>("/analytics/expiring-soon", {
      params: { within_days: withinDays },
    });
    return data;
  },

  getProfitability: async (period: Period = "30d"): Promise<ProfitabilityMetrics> => {
    const { data } = await api.get<ProfitabilityMetrics>("/analytics/profitability", {
      params: { period },
    });
    return data;
  },

  getCategoryBreakdown: async (period: Period = "30d"): Promise<CategoryBreakdown[]> => {
    const { data } = await api.get<CategoryBreakdown[]>("/analytics/categories", {
      params: { period },
    });
    return data;
  },

  getDemandForecast: async (
    productId?: number,
    days: number = 30,
    forecastHorizon: number = 7
  ): Promise<DemandForecast[]> => {
    const { data } = await api.get<DemandForecast[]>("/analytics/demand-forecast", {
      params: {
        product_id: productId,
        days,
        forecast_horizon: forecastHorizon,
      },
    });
    return data;
  },

  getStockoutPredictions: async (days: number = 30): Promise<StockOutPrediction[]> => {
    const { data } = await api.get<StockOutPrediction[]>("/analytics/stockout-predictions", {
      params: { days },
    });
    return data;
  },

  getReorderSuggestions: async (
    days: number = 30,
    leadTimeDays: number = 3,
    orderingCost: number = 50,
    carryingCostPct: number = 25
  ): Promise<ReorderSuggestion[]> => {
    const { data } = await api.get<ReorderSuggestion[]>("/analytics/reorder-suggestions", {
      params: {
        days,
        lead_time_days: leadTimeDays,
        ordering_cost: orderingCost,
        carrying_cost_pct: carryingCostPct,
      },
    });
    return data;
  },

  getSeasonalTrends: async (period: Period = "yearly"): Promise<SeasonalTrends> => {
    const { data } = await api.get<SeasonalTrends>("/analytics/seasonal-trends", {
      params: { period },
    });
    return data;
  },

  getProductAffinity: async (
    period: Period = "30d",
    minOccurrences: number = 1,
    limit: number = 20
  ): Promise<ProductAffinity> => {
    const { data } = await api.get<ProductAffinity>("/analytics/product-affinity", {
      params: {
        period,
        min_occurrences: minOccurrences,
        limit,
      },
    });
    return data;
  },

  getConfig: async (): Promise<AnalyticsConfig> => {
    const { data } = await api.get<AnalyticsConfig>("/analytics/config");
    return data;
  },
};
