import { useEffect, useState, useCallback } from "react";
import { useAuth } from "../contexts/AuthContext";
import { Card } from "../components/ui/Card";
import { Badge } from "../components/ui/Badge";
import { Modal } from "../components/ui/Modal";
import { formatMoney } from "../utils/formatters";
import { analyticsService } from "../services/analyticsService";
import { getApiError } from "../services/api";
import type {
  OverviewMetrics,
  SalesTrendPoint,
  TopProductItem,
  LowStockAlert,
  CategoryBreakdown,
  DemandForecast,
  StockOutPrediction,
  ReorderSuggestion,
  ProductAffinity,
} from "../services/analyticsService";
import { SalesTrendChart } from "../components/charts/SalesTrendChart";
import { TopProductsBar } from "../components/charts/TopProductsBar";
import { CategoryPieChart } from "../components/charts/CategoryPieChart";
import { DemandForecastChart } from "../components/charts/DemandForecastChart";

type Period = "today" | "7d" | "30d" | "yearly";

const PERIOD_LABELS: Record<Period, string> = {
  today: "Today",
  "7d": "Last 7 Days",
  "30d": "Last 30 Days",
  yearly: "This Year",
};

export function DashboardPage() {
  const { user } = useAuth();
  const [period, setPeriod] = useState<Period>("30d");
  const [error, setError] = useState("");

  // Data states
  const [overview, setOverview] = useState<OverviewMetrics | null>(null);
  const [trend, setTrend] = useState<SalesTrendPoint[]>([]);
  const [topProducts, setTopProducts] = useState<TopProductItem[]>([]);
  const [lowStock, setLowStock] = useState<LowStockAlert[]>([]);
  const [categories, setCategories] = useState<CategoryBreakdown[]>([]);
  const [forecast, setForecast] = useState<DemandForecast[]>([]);
  const [stockouts, setStockouts] = useState<StockOutPrediction[]>([]);
  const [reorders, setReorders] = useState<ReorderSuggestion[]>([]);
  const [affinity, setAffinity] = useState<ProductAffinity | null>(null);

  // Loading states
  const [loading, setLoading] = useState(true);
  const [loadingForecast, setLoadingForecast] = useState(false);

  // Modal state for AI predictions
  const [showPredictions, setShowPredictions] = useState(false);
  const [activeTab, setActiveTab] = useState<"overview" | "forecast" | "stockout" | "reorder" | "affinity">("forecast");

  const loadData = useCallback(async (p: Period) => {
    setLoading(true);
    setError("");
    try {
      const [ov, tr, tp, ls, cat] = await Promise.all([
        analyticsService.getOverview(p),
        analyticsService.getSalesTrend(p),
        analyticsService.getTopProducts(p),
        analyticsService.getLowStock(),
        analyticsService.getCategoryBreakdown(p),
      ]);
      setOverview(ov);
      setTrend(tr);
      setTopProducts(tp);
      setLowStock(ls);
      setCategories(cat);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  const loadPredictions = useCallback(async () => {
    setLoadingForecast(true);
    try {
      const [fc, so, ro, af] = await Promise.all([
        analyticsService.getDemandForecast(),
        analyticsService.getStockoutPredictions(),
        analyticsService.getReorderSuggestions(),
        analyticsService.getProductAffinity(),
      ]);
      setForecast(fc);
      setStockouts(so);
      setReorders(ro);
      setAffinity(af);
    } catch {
      // Non-critical: predictions are supplementary
    } finally {
      setLoadingForecast(false);
    }
  }, []);

  useEffect(() => {
    loadData(period);
  }, [period, loadData]);

  const handlePeriodChange = (p: Period) => {
    setPeriod(p);
  };

  const handleOpenPredictions = () => {
    setShowPredictions(true);
    if (forecast.length === 0) {
      loadPredictions();
    }
  };

  return (
    <>
      {error && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}

      {/* Period selector */}
      <div className="flex flex-wrap items-center gap-2">
        <h1 className="mr-auto text-lg font-semibold">Dashboard</h1>
        <div className="flex gap-1 rounded-md border border-slate-200 bg-white p-1 text-sm">
          {(["today", "7d", "30d", "yearly"] as Period[]).map((p) => (
            <button
              key={p}
              className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
                period === p
                  ? "bg-teal-700 text-white"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
              onClick={() => handlePeriodChange(p)}
              type="button"
            >
              {PERIOD_LABELS[p]}
            </button>
          ))}
        </div>
        <button
          onClick={handleOpenPredictions}
          className="inline-flex h-9 items-center gap-1.5 rounded-md bg-teal-700 px-3 text-sm font-medium text-white hover:bg-teal-800"
          type="button"
        >
          <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z" />
          </svg>
          AI Insights
        </button>
      </div>

      {/* Overview metrics */}
      <section className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Metric
          label="Revenue"
          value={overview ? `₹${formatMoney(overview.total_revenue)}` : "—"}
          loading={loading}
        />
        <Metric
          label="Orders"
          value={overview ? String(overview.total_orders) : "—"}
          loading={loading}
        />
        <Metric
          label="Profit"
          value={overview ? `₹${formatMoney(overview.total_profit)}` : "—"}
          loading={loading}
        />
        <Metric
          label="Low Stock"
          value={overview ? String(overview.low_stock_count) : "—"}
          tone={(overview?.low_stock_count ?? 0) > 0 ? "warn" : undefined}
          loading={loading}
        />
      </section>

      {/* Charts row */}
      <div className="grid gap-6 lg:grid-cols-2">
        <SalesTrendChart data={trend} loading={loading} />
        <TopProductsBar data={topProducts} loading={loading} />
      </div>

      {/* Third row: Category + Low Stock */}
      <div className="grid gap-6 lg:grid-cols-2">
        <CategoryPieChart data={categories} loading={loading} />

        <Card>
          <h3 className="mb-3 text-sm font-semibold text-slate-600">Low Stock Alerts</h3>
          {loading ? (
            <div className="h-48 animate-pulse rounded-md bg-slate-100" />
          ) : lowStock.length === 0 ? (
            <p className="py-8 text-center text-sm text-slate-500">
              All products have sufficient stock
            </p>
          ) : (
            <div className="divide-y divide-slate-100">
              {lowStock.slice(0, 8).map((item) => (
                <div key={item.product_id} className="flex items-center justify-between py-2.5">
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-medium">{item.product_name}</p>
                    <p className="text-xs text-slate-500">
                      {item.category_name && `${item.category_name} · `}
                      {Number(item.current_stock).toFixed(1)} {item.unit_symbol} / threshold: {Number(item.low_stock_threshold).toFixed(1)}
                    </p>
                  </div>
                  <Badge variant="danger">
                    {Number(item.current_stock).toFixed(1)}
                  </Badge>
                </div>
              ))}
              {lowStock.length > 8 && (
                <p className="py-2 text-center text-xs text-slate-500">
                  +{lowStock.length - 8} more
                </p>
              )}
            </div>
          )}
        </Card>
      </div>

      {/* AI Insights Modal */}
      <Modal isOpen={showPredictions} onClose={() => setShowPredictions(false)} title="AI Insights">
        {/* Tab bar */}
        <div className="mb-4 flex gap-1 overflow-x-auto rounded-md border border-slate-200 p-1 text-sm">
          {(["forecast", "stockout", "reorder", "affinity"] as const).map((tab) => (
            <button
              key={tab}
              className={`shrink-0 rounded-md px-3 py-1.5 font-medium ${
                activeTab === tab
                  ? "bg-teal-700 text-white"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
              onClick={() => setActiveTab(tab)}
              type="button"
            >
              {tab === "forecast" && "Demand Forecast"}
              {tab === "stockout" && "Stock-out Risk"}
              {tab === "reorder" && "Reorder"}
              {tab === "affinity" && "Product Affinity"}
            </button>
          ))}
        </div>

        {loadingForecast ? (
          <p className="py-8 text-center text-sm text-slate-500">Loading predictions...</p>
        ) : activeTab === "forecast" ? (
          <div className="max-h-96 overflow-y-auto">
            <DemandForecastChart forecast={forecast} />
          </div>
        ) : activeTab === "stockout" ? (
          <StockoutTable items={stockouts} />
        ) : activeTab === "reorder" ? (
          <ReorderTable items={reorders} />
        ) : (
          <AffinityTable affinity={affinity} />
        )}
      </Modal>
    </>
  );
}

// ─── Sub-components ──────────────────────────────────────────────────────────

function Metric({
  label,
  value,
  tone,
  loading,
}: {
  label: string;
  value: string;
  tone?: "ok" | "warn";
  loading?: boolean;
}) {
  return (
    <Card className="min-h-24">
      <p className="text-sm text-slate-600">{label}</p>
      {loading ? (
        <div className="mt-3 h-7 w-24 animate-pulse rounded bg-slate-100" />
      ) : (
        <p
          className={`mt-2 break-words text-xl font-semibold sm:text-2xl ${tone === "warn" ? "text-amber-700" : tone === "ok" ? "text-green-700" : ""}`}
        >
          {value}
        </p>
      )}
    </Card>
  );
}

function StockoutTable({ items }: { items: StockOutPrediction[] }) {
  if (items.length === 0) {
    return <p className="py-8 text-center text-sm text-slate-500">No stock-out risks detected</p>;
  }
  return (
    <div className="max-h-96 divide-y divide-slate-100 overflow-y-auto">
      {items.map((item) => (
        <div key={item.product_id} className="py-3">
          <div className="flex items-start justify-between gap-2">
            <p className="text-sm font-medium">{item.product_name}</p>
            <Badge
              variant={
                item.risk_level === "critical"
                  ? "danger"
                  : item.risk_level === "high"
                  ? "warn"
                  : "success"
              }
            >
              {item.risk_level}
            </Badge>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Stock: {Number(item.current_stock).toFixed(1)} · Demand: {Number(item.avg_daily_demand).toFixed(2)}/day
            {item.days_remaining !== null && ` · ~${item.days_remaining} days left`}
          </p>
          {item.suggested_reorder_by && (
            <p className="mt-1 text-xs text-amber-700">
              Order by {item.suggested_reorder_by} · Suggested qty: {item.suggested_reorder_quantity}
            </p>
          )}
        </div>
      ))}
    </div>
  );
}

function ReorderTable({ items }: { items: ReorderSuggestion[] }) {
  const priorityItems = items.filter((i) => i.priority !== "low");
  if (priorityItems.length === 0) {
    return <p className="py-8 text-center text-sm text-slate-500">No reorder suggestions right now</p>;
  }
  return (
    <div className="max-h-96 divide-y divide-slate-100 overflow-y-auto">
      {priorityItems.slice(0, 20).map((item) => (
        <div key={item.product_id} className="py-3">
          <div className="flex items-start justify-between gap-2">
            <p className="text-sm font-medium">{item.product_name}</p>
            <Badge
              variant={
                item.priority === "critical"
                  ? "danger"
                  : item.priority === "high"
                  ? "warn"
                  : "default"
              }
            >
              {item.priority}
            </Badge>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Stock: {Number(item.current_stock).toFixed(1)} · EOQ: {item.economic_order_qty} · Reorder at: {Number(item.reorder_point).toFixed(1)}
          </p>
          {item.suggested_order_qty > 0 && (
            <p className="mt-1 text-xs text-teal-700">
              Suggested order: {item.suggested_order_qty} units
            </p>
          )}
        </div>
      ))}
    </div>
  );
}

function AffinityTable({ affinity }: { affinity: ProductAffinity | null }) {
  if (!affinity || affinity.pairs.length === 0) {
    return (
      <p className="py-8 text-center text-sm text-slate-500">
        Not enough data for product affinity analysis
      </p>
    );
  }
  return (
    <div className="max-h-96 divide-y divide-slate-100 overflow-y-auto">
      <p className="mb-2 text-xs text-slate-500">
        Based on {affinity.total_transactions} transactions
      </p>
      {affinity.pairs.slice(0, 20).map((pair, idx) => (
        <div key={idx} className="py-2.5">
          <p className="text-sm">
            <span className="font-medium">{pair.product_a_name}</span>
            {" + "}
            <span className="font-medium">{pair.product_b_name}</span>
          </p>
          <p className="text-xs text-slate-500">
            {pair.occurrences}× together · Confidence: {Number(pair.confidence).toFixed(1)}% · Lift: {Number(pair.lift).toFixed(2)}
          </p>
        </div>
      ))}
    </div>
  );
}
