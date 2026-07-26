import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import { SalesTrendPoint } from "../../services/analyticsService";
import { Card } from "../ui/Card";

interface SalesTrendChartProps {
  data: SalesTrendPoint[];
  loading?: boolean;
}

export function SalesTrendChart({ data, loading }: SalesTrendChartProps) {
  if (loading) {
    return (
      <Card>
        <div className="h-64 animate-pulse rounded-md bg-slate-100" />
      </Card>
    );
  }

  if (data.length === 0) {
    return (
      <Card>
        <h3 className="mb-2 text-sm font-semibold text-slate-600">Sales Trend</h3>
        <p className="py-12 text-center text-sm text-slate-500">No sales data yet</p>
      </Card>
    );
  }

  return (
    <Card>
      <h3 className="mb-3 text-sm font-semibold text-slate-600">Sales Trend</h3>
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data}>
            <defs>
              <linearGradient id="revenueGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#0f766e" stopOpacity={0.2} />
                <stop offset="95%" stopColor="#0f766e" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis
              dataKey="date"
              tick={{ fontSize: 11 }}
              tickLine={false}
              axisLine={false}
              tickFormatter={(val) => {
                const d = new Date(val);
                return `${d.getDate()}/${d.getMonth() + 1}`;
              }}
            />
            <YAxis
              tick={{ fontSize: 11 }}
              tickLine={false}
              axisLine={false}
              tickFormatter={(val) => `₹${(val / 1000).toFixed(0)}k`}
            />
            <Tooltip
              contentStyle={{ fontSize: 13, borderRadius: 8, border: "1px solid #e2e8f0" }}
              labelFormatter={(val: unknown) => {
                if (typeof val === "string" || typeof val === "number") return new Date(val).toLocaleDateString();
                return String(val);
              }}
              formatter={(value: unknown) => {
                const v = typeof value === "number" ? value : Number(value);
                return [`₹${v.toLocaleString("en-IN")}`, undefined];
              }}
            />
            <Area
              type="monotone"
              dataKey="revenue"
              stroke="#0f766e"
              strokeWidth={2}
              fill="url(#revenueGrad)"
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}
