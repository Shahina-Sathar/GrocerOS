import {
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Area,
  AreaChart,
} from "recharts";
import { DemandForecast } from "../../services/analyticsService";
import { Card } from "../ui/Card";

interface DemandForecastChartProps {
  forecast: DemandForecast[];
  loading?: boolean;
}

export function DemandForecastChart({ forecast, loading }: DemandForecastChartProps) {
  if (loading) {
    return (
      <Card>
        <div className="h-64 animate-pulse rounded-md bg-slate-100" />
      </Card>
    );
  }

  if (forecast.length === 0) {
    return (
      <Card>
        <h3 className="mb-2 text-sm font-semibold text-slate-600">Demand Forecast</h3>
        <p className="py-12 text-center text-sm text-slate-500">
          Not enough data for forecasting
        </p>
      </Card>
    );
  }

  return (
    <Card>
      <h3 className="mb-3 text-sm font-semibold text-slate-600">Demand Forecast</h3>

      <div className="space-y-6">
        {forecast.slice(0, 5).map((product) => (
          <div key={product.product_id}>
            <div className="mb-1 flex items-center justify-between text-sm">
              <span className="font-medium truncate">{product.product_name}</span>
              <span className="text-slate-500">
                Trend: <span className={
                  product.trend === "rising" ? "text-green-600" :
                  product.trend === "falling" ? "text-red-600" :
                  "text-slate-600"
                }>{product.trend}</span>
                {" · "}Avg: {Number(product.avg_daily_demand).toFixed(1)}/day
              </span>
            </div>
            <div className="h-32">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={product.forecast}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis
                    dataKey="date"
                    tick={{ fontSize: 10 }}
                    tickLine={false}
                    axisLine={false}
                    tickFormatter={(val) => {
                      const d = new Date(val);
                      return `${d.getDate()}/${d.getMonth() + 1}`;
                    }}
                  />
                  <YAxis hide />
                  <Tooltip
                    contentStyle={{ fontSize: 12, borderRadius: 8, border: "1px solid #e2e8f0" }}
                    labelFormatter={(val: unknown) => {
                      if (typeof val === "string" || typeof val === "number") return new Date(val).toLocaleDateString();
                      return String(val);
                    }}
                  />
                  <defs>
                    <linearGradient id={`grad-${product.product_id}`} x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#0f766e" stopOpacity={0.15} />
                      <stop offset="95%" stopColor="#0f766e" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <Area
                    type="monotone"
                    dataKey="predicted_quantity"
                    stroke="#0f766e"
                    strokeWidth={2}
                    fill={`url(#grad-${product.product_id})`}
                    dot={false}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        ))}
      </div>
    </Card>
  );
}
