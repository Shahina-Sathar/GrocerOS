import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import { TopProductItem } from "../../services/analyticsService";
import { Card } from "../ui/Card";

interface TopProductsBarProps {
  data: TopProductItem[];
  loading?: boolean;
}

export function TopProductsBar({ data, loading }: TopProductsBarProps) {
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
        <h3 className="mb-2 text-sm font-semibold text-slate-600">Top Products</h3>
        <p className="py-12 text-center text-sm text-slate-500">No sales data yet</p>
      </Card>
    );
  }

  return (
    <Card>
      <h3 className="mb-3 text-sm font-semibold text-slate-600">Top Products</h3>
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ left: 20 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis type="number" tick={{ fontSize: 11 }} tickLine={false} axisLine={false} />
            <YAxis
              type="category"
              dataKey="product_name"
              width={120}
              tick={{ fontSize: 11 }}
              tickLine={false}
              axisLine={false}
            />
            <Tooltip
              contentStyle={{ fontSize: 13, borderRadius: 8, border: "1px solid #e2e8f0" }}
              formatter={(value: unknown) => {
                const v = typeof value === "number" ? value : Number(value);
                return [`₹${v.toLocaleString("en-IN")}`, "Revenue"];
              }}
            />
            <Bar dataKey="revenue" fill="#0f766e" radius={[0, 4, 4, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </Card>
  );
}
